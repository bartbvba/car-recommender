#!/usr/bin/env bash
# Eenmalige opzet van de Azure-omgeving voor de Car Recommender.
#
# Vereist: Azure CLI, ingelogd met `az login`, en de images al gepubliceerd op
# GitHub Container Registry (gebeurt automatisch bij een push naar main).
#
# Gebruik (Git Bash):
#   ALERT_EMAIL=jij@voorbeeld.be bash infra/azure-setup.sh
#
# Daarna gebeurt elke deploy automatisch via GitHub Actions.
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash op Windows: paden als /subscriptions/... niet omzetten

# ---------- Instellingen ----------
GITHUB_REPO="${GITHUB_REPO:-bartbvba/car-recommender}"
OWNER="${GITHUB_REPO%%/*}"
LOCATION="${LOCATION:-belgiumcentral}" # Azure for Students (Thomas More) laat enkel enkele regio's toe
RG="rg-car-recommender"
ENVIRONMENT="cae-car-recommender"
API_APP="car-recommender-api"
WEB_APP="car-recommender-web"
SP_NAME="github-car-recommender"
BUDGET_EUR="${BUDGET_EUR:-5}"
OPENAI_NAME="${OPENAI_NAME:-oai-car-recommender-rb}" # moet wereldwijd uniek zijn
OPENAI_LOCATION="polandcentral"                     # dichtstbijzijnde toegelaten regio met gpt-4.1-mini
ALERT_EMAIL="${ALERT_EMAIL:-}"

SUB_ID="$(az account show --query id -o tsv)"
TENANT_ID="$(az account show --query tenantId -o tsv)"
echo "==> Abonnement: $(az account show --query name -o tsv) ($SUB_ID)"

# ---------- 1. Voorbereiding ----------
echo "==> Container Apps-extensie en resource provider"
az extension add --name containerapp --upgrade --only-show-errors
az provider register --namespace Microsoft.App --wait

echo "==> Resource group $RG ($LOCATION)"
az group create -n "$RG" -l "$LOCATION" -o none

# ---------- 2. Container Apps-omgeving ----------
# logs-destination none: geen Log Analytics -> geen kosten voor log-opslag
echo "==> Container Apps-omgeving $ENVIRONMENT"
az containerapp env create -n "$ENVIRONMENT" -g "$RG" -l "$LOCATION" \
  --logs-destination none -o none

# ---------- 3. De twee apps ----------
# min-replicas 0: schaalt naar nul als niemand de site gebruikt -> (bijna) gratis
echo "==> API-app $API_APP"
az containerapp create -n "$API_APP" -g "$RG" --environment "$ENVIRONMENT" \
  --image "ghcr.io/$OWNER/car-recommender-api:latest" \
  --target-port 8000 --ingress external \
  --cpu 0.5 --memory 1.0Gi --min-replicas 0 --max-replicas 1 -o none

API_FQDN="$(az containerapp show -n "$API_APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)"

echo "==> Frontend-app $WEB_APP"
az containerapp create -n "$WEB_APP" -g "$RG" --environment "$ENVIRONMENT" \
  --image "ghcr.io/$OWNER/car-recommender-frontend:latest" \
  --target-port 80 --ingress external \
  --cpu 0.25 --memory 0.5Gi --min-replicas 0 --max-replicas 1 \
  --env-vars "API_UPSTREAM=https://$API_FQDN" "API_DOCS_URL=https://$API_FQDN/docs" -o none

WEB_FQDN="$(az containerapp show -n "$WEB_APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)"

# ---------- 3b. AI-agent: Azure OpenAI (milestone 4) ----------
# Pay-per-use: enkel kosten per vraag, geen vaste kost.
echo "==> Azure OpenAI $OPENAI_NAME ($OPENAI_LOCATION) met gpt-4.1-mini"
az provider register --namespace Microsoft.CognitiveServices --wait
az cognitiveservices account create -n "$OPENAI_NAME" -g "$RG" -l "$OPENAI_LOCATION" \
  --kind OpenAI --sku S0 --custom-domain "$OPENAI_NAME" --yes -o none
az cognitiveservices account deployment create -n "$OPENAI_NAME" -g "$RG" \
  --deployment-name gpt-4.1-mini --model-name gpt-4.1-mini --model-version 2025-04-14 \
  --model-format OpenAI --sku-name GlobalStandard --sku-capacity 20 -o none

# De sleutel gaat als secret naar de API-app: nooit in de code of in GitHub.
OPENAI_KEY="$(az cognitiveservices account keys list -n "$OPENAI_NAME" -g "$RG" --query key1 -o tsv)"
az containerapp secret set -n "$API_APP" -g "$RG" --secrets "azure-openai-key=$OPENAI_KEY" -o none
az containerapp update -n "$API_APP" -g "$RG" -o none --set-env-vars \
  "AZURE_OPENAI_ENDPOINT=https://$OPENAI_NAME.openai.azure.com/" \
  "AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini" \
  "AZURE_OPENAI_API_KEY=secretref:azure-openai-key"

# ---------- 4. Koppeling met GitHub Actions (OIDC, zonder wachtwoord) ----------
echo "==> App-registratie $SP_NAME voor GitHub Actions"
CLIENT_ID="$(az ad app list --display-name "$SP_NAME" --query '[0].appId' -o tsv)"
if [ -z "$CLIENT_ID" ]; then
  CLIENT_ID="$(az ad app create --display-name "$SP_NAME" --query appId -o tsv)"
fi
az ad sp show --id "$CLIENT_ID" -o none 2>/dev/null || az ad sp create --id "$CLIENT_ID" -o none

# GitHub mag enkel inloggen vanuit de main-branch van deze repository.
# GitHub stuurt het subject soms met ID's erbij (repo:eigenaar@ID/repo@ID:...), dus we
# registreren beide vormen.
IDS="$(curl -s "https://api.github.com/repos/$GITHUB_REPO" | python -c "import sys,json;d=json.load(sys.stdin);print(d['owner']['id'], d['id'])")"
OWNER_ID="${IDS% *}"; REPO_ID="${IDS#* }"
SUBJECTS=(
  "github-main|repo:$GITHUB_REPO:ref:refs/heads/main"
  "github-main-ids|repo:$OWNER@$OWNER_ID/${GITHUB_REPO#*/}@$REPO_ID:ref:refs/heads/main"
)
for entry in "${SUBJECTS[@]}"; do
  az ad app federated-credential create --id "$CLIENT_ID" --parameters "{
    \"name\": \"${entry%%|*}\",
    \"issuer\": \"https://token.actions.githubusercontent.com\",
    \"subject\": \"${entry#*|}\",
    \"audiences\": [\"api://AzureADTokenExchange\"]
  }" -o none 2>/dev/null || echo "    (federated credential ${entry%%|*} bestond al)"
done

# Minimale rechten: enkel Contributor op deze ene resource group
az role assignment create --assignee "$CLIENT_ID" --role Contributor \
  --scope "/subscriptions/$SUB_ID/resourceGroups/$RG" -o none

# ---------- 5. Budget-alert ----------
if [ -n "$ALERT_EMAIL" ]; then
  echo "==> Budget van €$BUDGET_EUR per maand met alerts op 50%, 80% en 100%"
  START="$(date +%Y-%m-01)"
  az rest --method put \
    --url "https://management.azure.com/subscriptions/$SUB_ID/resourceGroups/$RG/providers/Microsoft.Consumption/budgets/budget-car-recommender?api-version=2023-05-01" \
    --body "{
      \"properties\": {
        \"category\": \"Cost\",
        \"amount\": $BUDGET_EUR,
        \"timeGrain\": \"Monthly\",
        \"timePeriod\": { \"startDate\": \"${START}T00:00:00Z\", \"endDate\": \"2027-12-31T00:00:00Z\" },
        \"notifications\": {
          \"actual50\":  { \"enabled\": true, \"operator\": \"GreaterThan\", \"threshold\": 50,  \"contactEmails\": [\"$ALERT_EMAIL\"] },
          \"actual80\":  { \"enabled\": true, \"operator\": \"GreaterThan\", \"threshold\": 80,  \"contactEmails\": [\"$ALERT_EMAIL\"] },
          \"forecast100\": { \"enabled\": true, \"operator\": \"GreaterThan\", \"threshold\": 100, \"thresholdType\": \"Forecasted\", \"contactEmails\": [\"$ALERT_EMAIL\"] }
        }
      }
    }" -o none || echo "    ⚠ Budget kon niet aangemaakt worden (stel het in via de portal: Cost Management → Budgets)"
else
  echo "==> Geen ALERT_EMAIL opgegeven: budget-alert overgeslagen"
fi

# ---------- Klaar ----------
cat <<EOF

==================================================================
 Klaar!

 Website:   https://$WEB_FQDN
 API-docs:  https://$API_FQDN/docs

 Zet nu in GitHub (Settings → Secrets and variables → Actions →
 tabblad Variables) deze drie repository variables:

   AZURE_CLIENT_ID        $CLIENT_ID
   AZURE_TENANT_ID        $TENANT_ID
   AZURE_SUBSCRIPTION_ID  $SUB_ID

 Vanaf dan deployt elke push naar main automatisch.
==================================================================
EOF

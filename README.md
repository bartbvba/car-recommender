# Car Recommender

![CI](../../actions/workflows/ci.yml/badge.svg)

Aanbevelingssysteem voor auto's, als basis voor een AI-auto-assistent op Microsoft Azure.

| Milestone | Inhoud | Status |
|---|---|---|
| 1 | Lokale baseline: API met aanbevelingen zonder machine learning | ✅ |
| 2 | Docker, docker-compose en CI via GitHub Actions | ✅ |
| 3 | Deployment op Azure + CI/CD | ✅ |
| 4 | Personalisatie + AI-agent (Azure OpenAI) | ✅ |

## 🌍 Live

| Wat | URL |
|---|---|
| **Website (AutoMatch)** | https://car-recommender-web.yellowground-e7fe8f68.belgiumcentral.azurecontainerapps.io |
| **API-docs** | https://car-recommender-api.yellowground-e7fe8f68.belgiumcentral.azurecontainerapps.io/docs |

> De apps schalen naar nul als niemand ze gebruikt (kostenbesparing). Het eerste bezoek na een
> tijdje kan daardoor 10–20 seconden duren (*cold start*).

---

## 🚀 Snel starten (Docker – aanbevolen)

**Vereist:** [Git](https://git-scm.com/downloads) en [Docker Desktop](https://www.docker.com/products/docker-desktop/)
(Docker Desktop moet **draaien** – wacht tot het walvis-icoontje stilstaat).

```bash
git clone <url-van-deze-repository>
cd car-recommender
docker compose up --build
```

Dat is alles. Daarna draaien er twee adressen:

| Adres | Wat |
|---|---|
| **http://localhost:8090** | **AutoMatch** – de webinterface: filters kiezen, aanbevelingen als kaartjes, "Vergelijkbare" auto's |
| **http://localhost:8000/docs** | De API-documentatie (Swagger): klik op een endpoint → **Try it out** → **Execute** |

| Wat | Commando |
|---|---|
| Starten op de achtergrond | `docker compose up -d --build` |
| Logs bekijken | `docker compose logs -f` |
| Stoppen | `Ctrl + C`, of `docker compose down` als het op de achtergrond draait |
| Status (incl. healthcheck) | `docker compose ps` |

### Instellingen (`.env`)

Het project werkt zonder extra configuratie. Wil je iets aanpassen (bv. de poort omdat 8000 al bezet is):

```bash
copy .env.example .env      # macOS/Linux: cp .env.example .env
```

Pas daarna de waarden in `.env` aan. **`.env` staat in `.gitignore` en komt nooit in de repository**:
secrets (zoals API-keys voor Azure in latere milestones) horen enkel daar, of in GitHub Secrets.
In `.env.example` staan alle variabelen, zonder echte waarden.

| Variabele | Standaard | Betekenis |
|---|---|---|
| `API_PORT` | `8000` | Poort van de API op je eigen computer |
| `FRONTEND_PORT` | `8090` | Poort van de webinterface op je eigen computer |
| `CARS_DATA_PATH` | `/app/data/processed/cars_clean.csv.gz` | Pad naar de dataset in de container |

---

## Architectuur

```
                       docker compose
 ┌────────────────────────────────────────────────────────┐
 │  frontend  (nginx, poort 8090)                         │  ← http://localhost:8090
 │  HTML/CSS/JS  ──  /api/*  ──┐                          │
 │                             ▼                          │
 │  api  (FastAPI + uvicorn, poort 8000)                  │  ← http://localhost:8000/docs
 │  data → recommender (baseline + persoonlijk) → endpoints│
 │  AI-agent ──tools──► recommender      ──► Azure OpenAI  │
 ├────────────────────────────────────────────────────────┤
 │  prepare  (eenmalige job, op aanvraag)                 │
 │  ruwe CSV (222 MB) → cars_clean.csv.gz (5 MB)          │
 └────────────────────────────────────────────────────────┘
```

De browser praat enkel met de frontend; nginx stuurt alles onder `/api/` door naar de API-container
(daardoor is geen CORS-configuratie nodig). De frontend start pas als de API *healthy* is.

De engine is opgesplitst in logische componenten:

| Component | Code | Verantwoordelijkheid |
|---|---|---|
| **Webinterface** | `frontend/` | Statische site (nginx) + doorsturen van `/api/` naar de API |
| **Data-voorbereiding** | `scripts/prepare_data.py` | Ruwe dataset opkuisen en verkleinen (eenmalig) |
| **Data-laag** | `app/data/loader.py` | Dataset inladen; enige plek die weet waar de data staat |
| **Recommender** | `app/recommender/baseline.py`, `personalized.py` | Aanbevelingslogica (baseline en persoonlijk), los van HTTP |
| **AI-agent** | `app/agent/assistant.py`, `tools.py` | Autoassistent met Azure OpenAI en function calling |
| **API** | `app/main.py`, `app/schemas.py` | Endpoints en response-formaat |
| **Configuratie** | `app/config.py`, `.env` | Instellingen via omgevingsvariabelen |

Doordat de recommender niets van de API weet, kon in milestone 4 een gepersonaliseerde recommender
naast de baseline gezet worden, zonder de bestaande endpoints te wijzigen.

### Projectstructuur

```
car-recommender/
├── .github/workflows/ci.yml    # CI/CD-pipeline (GitHub Actions)
├── infra/azure-setup.sh        # eenmalige opzet van de Azure-omgeving
├── app/
│   ├── main.py                 # FastAPI-app en endpoints
│   ├── config.py               # instellingen (via omgevingsvariabelen)
│   ├── schemas.py              # response-modellen (Pydantic)
│   ├── data/loader.py          # data inladen
│   ├── recommender/
│   │   ├── baseline.py         # populariteit (milestone 1)
│   │   └── personalized.py     # persoonlijke aanbevelingen (milestone 4)
│   └── agent/
│       ├── assistant.py        # AI-agent: gesprek + tool-loop met Azure OpenAI
│       └── tools.py            # tools die de agent mag gebruiken
├── frontend/                   # webinterface (eigen container)
│   ├── Dockerfile              # nginx-image
│   ├── default.conf.template   # nginx: statische files + /api/ → API (URL via env-variabele)
│   └── index.html, style.css, app.js
├── scripts/prepare_data.py     # ruwe dataset -> compacte dataset
├── data/
│   ├── raw/                    # ruwe CSV (niet in git, te groot)
│   └── processed/              # cars_clean.csv.gz (wel in git, ~5 MB)
├── tests/                      # pytest-tests
├── Dockerfile                  # image van de API
├── docker-compose.yml          # volledige stack
├── .env.example                # sjabloon voor instellingen/secrets
├── requirements.txt            # dependencies om te draaien
└── requirements-dev.txt        # + dependencies om te testen
```

---

## CI/CD-pipeline (GitHub Actions)

`.github/workflows/ci.yml` draait automatisch:

| Job | Wanneer | Wat |
|---|---|---|
| 1. **Tests** | elke push + pull request | Python 3.12, dependencies, `pytest` |
| 2. **Docker build + smoke test** | als 1 slaagt | stack starten met `docker compose up --wait` en controleren of API en frontend antwoorden |
| 3. **Images publiceren** | als 2 slaagt, **enkel op `main`** | beide images naar GitHub Container Registry (`ghcr.io`), getagd met de commit-SHA en `latest` |
| 4. **Deployen naar Azure** | als 3 slaagt | inloggen bij Azure via OIDC, beide Container Apps updaten naar de image van deze commit, en controleren of de publieke URL werkt |

**CI** (1–2) controleert elke wijziging; **CD** (3–4) zet elke push naar `main` automatisch online.
Het resultaat staat in het tabblad **Actions** (groen vinkje = geslaagd).

---

## ☁️ Deployment op Azure

```
 GitHub (push naar main)
   │  GitHub Actions: test → build → publish → deploy
   │
   ├──► GitHub Container Registry (ghcr.io)          gratis, publieke images
   │      car-recommender-api:<sha>
   │      car-recommender-frontend:<sha>
   │
   └──► Azure (abonnement: Azure for Students, regio Belgium Central)
        └─ Resource group rg-car-recommender
           └─ Container Apps-omgeving cae-car-recommender
              ├─ car-recommender-web  (nginx)   ← publieke HTTPS-URL voor gebruikers
              │      └── /api/*  ──────────┐
              └─ car-recommender-api (FastAPI) ◄┘   ← publieke HTTPS-URL voor /docs
```

**Waarom Azure Container Apps?** Het draait gewoon onze Docker-images (dezelfde als lokaal),
regelt HTTPS en een publieke URL automatisch, en kan **naar nul schalen**.

**Waarom GitHub Container Registry?** Gratis voor publieke images; Azure Container Registry zou
± €5/maand kosten.

**Inloggen zonder wachtwoord (OIDC).** GitHub Actions krijgt een kortlevend token van GitHub, en
Azure vertrouwt dat token enkel als het van de `main`-branch van deze repository komt. Er staat dus
**geen enkel wachtwoord of secret** in GitHub; enkel drie ID's als repository variables
(`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`). De app-registratie heeft enkel
de rol *Contributor* op deze ene resource group (least privilege).

**Configuratie per omgeving.** De frontend-image is overal dezelfde; enkel de omgevingsvariabelen
verschillen:

| Variabele | Lokaal (compose) | Azure |
|---|---|---|
| `API_UPSTREAM` | `http://api:8000` | `https://car-recommender-api.<…>.azurecontainerapps.io` |
| `API_DOCS_URL` | `http://localhost:8000/docs` | `https://car-recommender-api.<…>/docs` |

### Kostenbeheer

| Maatregel | Effect |
|---|---|
| **Azure for Students** ($100 tegoed, geen kredietkaart) | Als het tegoed op is, stopt alles: nooit een onverwachte factuur |
| **Scale to zero** (`min-replicas 0`) | Geen gebruikers = geen draaiende containers = geen kosten |
| **Gratis maandelijks tegoed Container Apps** (180.000 vCPU-seconden, 360.000 GiB-seconden, 2 miljoen requests) | Een studentenproject blijft daar ruim onder |
| **Kleine containers** (API 0,5 vCPU / 1 GiB, web 0,25 vCPU / 0,5 GiB) en `max-replicas 1` | Kosten kunnen niet ontploffen bij veel verkeer |
| **Geen Log Analytics** (`--logs-destination none`) | Geen kosten voor log-opslag |
| **GitHub Container Registry** i.p.v. Azure Container Registry | ± €5/maand bespaard |
| **Budget van €5/maand** met e-mailalerts op 50 %, 80 % en verwachte 100 % | Waarschuwing voordat er iets misloopt |

| **Azure OpenAI** `gpt-4.1-mini` (pay-per-use, Poland Central) | ± €0,001 per vraag; geen vaste kost |

Verwachte kosten: **€0 per maand** voor de apps, plus enkele centen voor de AI-agent.

### Azure-omgeving opnieuw opzetten

Eenmalig, met de [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) (Git Bash):

```bash
az login
ALERT_EMAIL=jij@student.thomasmore.be bash infra/azure-setup.sh
```

Het script maakt de resource group, de Container Apps-omgeving, beide apps, de OIDC-koppeling met
GitHub en het budget aan, en toont op het einde de drie waarden om als repository variables in
GitHub te zetten (Settings → Secrets and variables → Actions → Variables).

Alles verwijderen (stopt alle kosten):

```bash
az group delete -n rg-car-recommender
```

---

## Endpoints

| Methode | Endpoint | Beschrijving |
|---|---|---|
| GET | `/health` | Status en aantal ingeladen auto's |
| GET | `/filters` | Mogelijke filterwaarden (merk, carrosserie, brandstof, ...) |
| GET | `/cars/{vehicle_id}` | Details van één auto |
| GET | `/recommendations/popular` | Populairste auto's, optioneel gefilterd |
| GET | `/recommendations/similar/{vehicle_id}` | Populaire auto's uit dezelfde categorie als een gekozen auto |
| POST | `/recommendations/personalized` | Aanbevelingen op maat (favorieten + voorkeuren) |
| POST | `/agent/chat` | Chat met de AI-autoassistent |

Voorbeelden:

```
GET /recommendations/popular?limit=5&body_type=SUV&fuel_type=Hybrid&max_price=20000
GET /recommendations/similar/V00000001?limit=5
```

Parameters van `/recommendations/popular`: `limit` (1–50), `body_type`, `fuel_type`, `price_segment`,
`make`, `country`, `max_price`, `only_available` (standaard `true`), `diverse` (standaard `true`).

## Personalisatie (milestone 4)

Op de website duid je met ♡ auto's aan die je leuk vindt. Die favorieten worden in je browser bewaard
(localStorage), dus elke bezoeker heeft een eigen profiel zonder account.

**Profiel:** uit je favorieten halen we je favoriete carrosserie, brandstof en merk, en je typische
prijs en vermogen (mediaan). Expliciete voorkeuren (filters of wat je aan de agent vraagt) wegen zwaarder.

**Match-score (0–1)** voor elke beschikbare auto:
carrosserie 30 % · brandstof 25 % · prijs 25 % · vermogen 10 % · merk 10 %.
Prijs en vermogen tellen vol bij dezelfde waarde en ± 25 % bij dubbel of half zoveel.

**Eindscore** = 75 % match + 25 % populariteit. Je favorieten (en hetzelfde model) worden niet opnieuw
aangeraden. Zonder favorieten of voorkeuren is het resultaat exact de baseline.

```
POST /recommendations/personalized
{ "liked": ["V00000001"], "preferences": { "max_price": 30000 }, "limit": 5 }
```

**Baseline vs. persoonlijk:** het blok *Baseline vs. voor jou* op de website toont beide lijsten naast
elkaar, met dezelfde filters. Het enige verschil zijn je favorieten.

## AI-autoassistent (milestone 4)

Een agent op **Azure OpenAI** (`gpt-4.1-mini`) met *function calling*:

1. je vraag gaat samen met een lijst tools naar het taalmodel;
2. het model kiest zelf welke tool het nodig heeft;
3. de API voert de tool uit op de eigen dataset en geeft het resultaat terug;
4. dat herhaalt zich (max. 5 keer) tot het model antwoordt.

| Tool | Wat |
|---|---|
| `personal_recommendations` | Persoonlijke aanbevelingen; de agent verfijnt ze met wat je in het gesprek vraagt (budget, brandstof...) |
| `search_cars` | Populairste auto's met filters |
| `compare_cars` | 2 tot 4 auto's naast elkaar |
| `yearly_costs` | Brandstof- of laadkosten + onderhoud per jaar |

Omdat alle auto's en cijfers uit de tools komen, verzint het model geen auto's of prijzen.
De sleutel staat lokaal in `.env` en in Azure als *secret* van de Container App, nooit in de code.
Zonder sleutel werkt de rest van de app gewoon; de chatknop verdwijnt dan.

## Foto's

De dataset bevat geen foto's. `scripts/fetch_car_images.py` zoekt daarom per model (129 modellen) de
hoofdfoto van het Wikipedia-artikel op en bewaart de links in `frontend/car-images.json`. De foto's
komen van **Wikimedia Commons** (vrije licenties); op elke kaart staat een link naar de bron. Het is een
foto van het model, niet van de exacte auto uit de advertentie.

## Hoe werkt de baseline?

**Populariteitsscore (0–1):** het gemiddelde van vier genormaliseerde signalen uit de dataset:
`market_popularity_score`, `listing_views`, `listing_favorites` en `inquiry_count`. Ontbrekende
waarden worden overgeslagen.

**Popular:** filter op de gevraagde criteria en sorteer op populariteitsscore.

**Similar:** zoek auto's met dezelfde carrosserie (`body_type`) en hetzelfde prijssegment
(`price_segment`) als de gekozen auto. Auto's met hetzelfde brandstoftype komen eerst, daarna wordt
gesorteerd op populariteit.

Standaard worden enkel auto's met status `Available` aanbevolen, en maximaal één auto per model
(`diverse=true`), zodat de top niet uit tien keer hetzelfde model bestaat.

---

## Dataset opnieuw genereren (optioneel)

De voorbereide dataset `data/processed/cars_clean.csv.gz` zit al in de repository; dit is enkel nodig
als je de ruwe dataset (100.000 advertenties, 470 kolommen, ~222 MB) opnieuw wil verwerken.

1. Zet `cars_dataset.csv` in `data/raw/`.
2. Draai de prepare-job:

```bash
docker compose --profile prepare run --rm prepare
```

---

## Lokaal ontwikkelen zonder Docker

Vereist: Python 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload       # http://localhost:8000/docs
pytest                              # tests
```

De tests gebruiken een kleine fictieve dataset en hebben de echte data niet nodig.

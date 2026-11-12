# Car Recommender

![CI](../../actions/workflows/ci.yml/badge.svg)

Aanbevelingssysteem voor auto's, als basis voor een AI-auto-assistent op Microsoft Azure.

| Milestone | Inhoud | Status |
|---|---|---|
| 1 | Lokale baseline: API met aanbevelingen zonder machine learning | ✅ |
| 2 | Docker, docker-compose en CI via GitHub Actions | ✅ |
| 3 | Deployment op Azure + CI/CD | ⏳ |
| 4 | Personalisatie + AI-agent | ⏳ |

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
 │  data → recommender → endpoints                        │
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
| **Recommender** | `app/recommender/baseline.py` | Aanbevelingslogica, los van HTTP |
| **API** | `app/main.py`, `app/schemas.py` | Endpoints en response-formaat |
| **Configuratie** | `app/config.py`, `.env` | Instellingen via omgevingsvariabelen |

Doordat de recommender niets van de API weet, kan de baseline in milestone 4 vervangen worden door een
gepersonaliseerd model zonder de endpoints te wijzigen. De AI-agent komt er dan bij als extra service in
`docker-compose.yml`.

### Projectstructuur

```
car-recommender/
├── .github/workflows/ci.yml    # CI-pipeline (GitHub Actions)
├── app/
│   ├── main.py                 # FastAPI-app en endpoints
│   ├── config.py               # instellingen (via omgevingsvariabelen)
│   ├── schemas.py              # response-modellen (Pydantic)
│   ├── data/loader.py          # data inladen
│   └── recommender/baseline.py # aanbevelingslogica
├── frontend/                   # webinterface (eigen container)
│   ├── Dockerfile              # nginx-image
│   ├── nginx.conf              # statische files + /api/ → api-container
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

## CI-pipeline (GitHub Actions)

Bij **elke push** en elke pull request draait `.github/workflows/ci.yml` automatisch:

1. **Tests** – Python 3.12 installeren, dependencies installeren, `pytest` draaien.
2. **Docker build + smoke test** – enkel als de tests slagen: image bouwen, de stack starten met
   `docker compose up --wait` (wacht op de healthchecks) en controleren of de API (`/health`,
   `/recommendations/popular`) en de frontend (ook via `/api/health`) antwoorden.

Het resultaat staat in het tabblad **Actions** van de repository (groen vinkje = geslaagd).

---

## Endpoints

| Methode | Endpoint | Beschrijving |
|---|---|---|
| GET | `/health` | Status en aantal ingeladen auto's |
| GET | `/filters` | Mogelijke filterwaarden (merk, carrosserie, brandstof, ...) |
| GET | `/cars/{vehicle_id}` | Details van één auto |
| GET | `/recommendations/popular` | Populairste auto's, optioneel gefilterd |
| GET | `/recommendations/similar/{vehicle_id}` | Populaire auto's uit dezelfde categorie als een gekozen auto |

Voorbeelden:

```
GET /recommendations/popular?limit=5&body_type=SUV&fuel_type=Hybrid&max_price=20000
GET /recommendations/similar/V00000001?limit=5
```

Parameters van `/recommendations/popular`: `limit` (1–50), `body_type`, `fuel_type`, `price_segment`,
`make`, `country`, `max_price`, `only_available` (standaard `true`), `diverse` (standaard `true`).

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

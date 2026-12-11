from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from app import config
from app.agent.assistant import run_agent
from app.data.loader import load_cars
from app.recommender.baseline import BaselineRecommender
from app.recommender.personalized import PersonalizedRecommender, Preferences
from app.schemas import (
    Car,
    ChatRequest,
    ChatResponse,
    PersonalizedCar,
    PersonalizedRequest,
    PersonalizedResponse,
    RecommendationResponse,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Data één keer inladen bij het opstarten, niet bij elke request.
    app.state.recommender = BaselineRecommender(load_cars(config.DATA_PATH))
    yield


app = FastAPI(
    title="Car Recommender API",
    description="Baseline- en gepersonaliseerde aanbevelingen voor auto's, met een AI-autoassistent.",
    version="0.4.0",
    lifespan=lifespan,
)


def get_recommender(request: Request) -> BaselineRecommender:
    return request.app.state.recommender


def get_llm():
    """Azure OpenAI-client, of None als de agent niet geconfigureerd is."""
    if not (config.AZURE_OPENAI_ENDPOINT and config.AZURE_OPENAI_API_KEY):
        return None
    from openai import AzureOpenAI

    return AzureOpenAI(
        azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
        api_key=config.AZURE_OPENAI_API_KEY,
        api_version=config.AZURE_OPENAI_API_VERSION,
        timeout=30,
        max_retries=1,
    )


Limit = Query(config.DEFAULT_LIMIT, ge=1, le=config.MAX_LIMIT, description="Aantal aanbevelingen")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["info"])
def health(rec: BaselineRecommender = Depends(get_recommender)):
    agent = bool(config.AZURE_OPENAI_ENDPOINT and config.AZURE_OPENAI_API_KEY)
    return {"status": "ok", "cars_loaded": len(rec.cars), "agent_enabled": agent}


@app.get("/filters", tags=["info"])
def filters(rec: BaselineRecommender = Depends(get_recommender)):
    """Mogelijke waarden voor de filters van /recommendations/popular."""
    return rec.filter_options()


@app.get("/cars/{vehicle_id}", response_model=Car, tags=["cars"])
def get_car(vehicle_id: str, rec: BaselineRecommender = Depends(get_recommender)):
    try:
        return Car.from_row(rec.get_car(vehicle_id))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Auto {vehicle_id} niet gevonden")


@app.get("/recommendations/popular", response_model=RecommendationResponse, tags=["recommendations"])
def recommend_popular(
    limit: int = Limit,
    body_type: str | None = Query(None, examples=["SUV"]),
    fuel_type: str | None = Query(None, examples=["Electric"]),
    price_segment: str | None = Query(None, examples=["Mid Range"]),
    make: str | None = Query(None, examples=["Toyota"]),
    country: str | None = Query(None, examples=["Germany"]),
    max_price: float | None = Query(None, gt=0, description="Maximale vraagprijs"),
    only_available: bool = Query(True, description="Enkel auto's die nog te koop staan"),
    diverse: bool = Query(True, description="Max. één auto per model"),
    rec: BaselineRecommender = Depends(get_recommender),
):
    """De populairste auto's, optioneel gefilterd."""
    df = rec.popular(limit, body_type, fuel_type, price_segment, make, country, max_price, only_available, diverse)
    return RecommendationResponse.from_frame("popular", df)


@app.get(
    "/recommendations/similar/{vehicle_id}",
    response_model=RecommendationResponse,
    tags=["recommendations"],
)
def recommend_similar(
    vehicle_id: str,
    limit: int = Limit,
    only_available: bool = Query(True),
    diverse: bool = Query(True),
    rec: BaselineRecommender = Depends(get_recommender),
):
    """Populaire auto's uit dezelfde categorie (carrosserie + prijssegment) als de gekozen auto."""
    try:
        df = rec.similar(vehicle_id, limit, only_available, diverse)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Auto {vehicle_id} niet gevonden")
    return RecommendationResponse.from_frame("similar", df)


# ---------- Milestone 4 ----------

@app.post("/recommendations/personalized", response_model=PersonalizedResponse, tags=["recommendations"])
def recommend_personalized(body: PersonalizedRequest, rec: BaselineRecommender = Depends(get_recommender)):
    """Aanbevelingen op maat: op basis van je favorieten (`liked`) en voorkeuren.

    Zonder favorieten en voorkeuren is het resultaat gelijk aan de baseline (populariteit)."""
    prefs = Preferences(**body.preferences.model_dump())
    df, profile = PersonalizedRecommender(rec).recommend(body.liked, prefs, body.limit)
    items = [PersonalizedCar.from_row(row) for _, row in df.iterrows()]
    return PersonalizedResponse(profile=profile.summary(), count=len(items), items=items)


@app.post("/agent/chat", response_model=ChatResponse, tags=["agent"])
def agent_chat(body: ChatRequest, rec: BaselineRecommender = Depends(get_recommender), llm=Depends(get_llm)):
    """Chat met de AI-autoassistent. Hij zoekt, verfijnt, vergelijkt en berekent kosten met tools."""
    if llm is None:
        raise HTTPException(status_code=503, detail="AI-agent is niet geconfigureerd (Azure OpenAI ontbreekt)")
    try:
        result = run_agent(llm, config.AZURE_OPENAI_DEPLOYMENT, rec,
                           [m.model_dump() for m in body.messages], body.liked)
    except Exception as exc:  # fout bij Azure OpenAI: netjes melden in plaats van een 500
        raise HTTPException(status_code=502, detail=f"AI-agent gaf een fout: {type(exc).__name__}")
    return ChatResponse(
        reply=result["reply"],
        cars=[Car.from_row(row) for row in result["cars"]],
        tools_used=result["tools_used"],
    )

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from app import config
from app.data.loader import load_cars
from app.recommender.baseline import BaselineRecommender
from app.schemas import Car, RecommendationResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Data één keer inladen bij het opstarten, niet bij elke request.
    app.state.recommender = BaselineRecommender(load_cars(config.DATA_PATH))
    yield


app = FastAPI(
    title="Car Recommender API",
    description="Baseline-aanbevelingen voor auto's (milestone 1).",
    version="0.1.0",
    lifespan=lifespan,
)


def get_recommender(request: Request) -> BaselineRecommender:
    return request.app.state.recommender


Limit = Query(config.DEFAULT_LIMIT, ge=1, le=config.MAX_LIMIT, description="Aantal aanbevelingen")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["info"])
def health(rec: BaselineRecommender = Depends(get_recommender)):
    return {"status": "ok", "cars_loaded": len(rec.cars)}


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

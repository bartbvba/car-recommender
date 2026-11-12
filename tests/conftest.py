import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app, get_recommender
from app.recommender.baseline import BaselineRecommender


def _car(vid, make, model, body, fuel, segment, price, status="Available", pop=50):
    return {
        "vehicle_id": vid, "make": make, "model": model, "model_variant": None, "model_year": 2020,
        "body_type": body, "vehicle_class": None, "fuel_type": fuel, "transmission_type": "Automatic",
        "engine_power_hp": 150.0, "fuel_consumption_combined_l_100km": 6.0, "electric_range_km": 0.0,
        "price_segment": segment, "listing_price": price, "odometer_km": 50000.0, "condition_grade": "A",
        "overall_safety_score": 70.0, "reliability_score": 70.0, "country": "Belgium", "city": "Gent",
        "listing_status": status, "market_popularity_score": pop, "listing_views": pop,
        "listing_favorites": pop, "inquiry_count": pop,
    }


@pytest.fixture
def cars() -> pd.DataFrame:
    return pd.DataFrame([
        _car("V1", "Toyota", "RAV4", "SUV", "Hybrid", "Mid Range", 25000, pop=90),
        _car("V2", "Toyota", "RAV4", "SUV", "Hybrid", "Mid Range", 24000, pop=85),
        _car("V3", "Kia", "Sportage", "SUV", "Petrol", "Mid Range", 22000, pop=70),
        _car("V4", "Hyundai", "Tucson", "SUV", "Hybrid", "Mid Range", 23000, pop=60),
        _car("V5", "BMW", "X5", "SUV", "Diesel", "Luxury", 60000, pop=95),
        _car("V6", "Honda", "Civic", "Sedan", "Petrol", "Budget", 12000, pop=80),
        _car("V7", "Ford", "Kuga", "SUV", "Petrol", "Mid Range", 21000, status="Sold", pop=100),
    ])


@pytest.fixture
def recommender(cars) -> BaselineRecommender:
    return BaselineRecommender(cars)


@pytest.fixture
def client(recommender):
    # Lifespan (inladen van de echte dataset) overslaan: TestClient zonder `with`.
    app.dependency_overrides[get_recommender] = lambda: recommender
    yield TestClient(app)
    app.dependency_overrides.clear()

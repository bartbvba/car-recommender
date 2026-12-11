import math
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field


class Car(BaseModel):
    vehicle_id: str
    make: str
    model: str
    model_variant: str | None = None
    model_year: int | None = None
    body_type: str
    vehicle_class: str | None = None
    fuel_type: str
    transmission_type: str | None = None
    engine_power_hp: float | None = None
    fuel_consumption_combined_l_100km: float | None = None
    electric_range_km: float | None = None
    price_segment: str
    listing_price: float
    odometer_km: float | None = None
    condition_grade: str | None = None
    overall_safety_score: float | None = None
    reliability_score: float | None = None
    country: str | None = None
    city: str | None = None
    listing_status: str | None = None
    popularity_score: float

    @classmethod
    def from_row(cls, row: pd.Series) -> "Car":
        data = {
            field: (None if isinstance(value, float) and math.isnan(value) else value)
            for field in cls.model_fields
            if (value := row.get(field)) is not None
        }
        return cls(**data)


class RecommendationResponse(BaseModel):
    strategy: str
    count: int
    items: list[Car]

    @classmethod
    def from_frame(cls, strategy: str, df: pd.DataFrame) -> "RecommendationResponse":
        items = [Car.from_row(row) for _, row in df.iterrows()]
        return cls(strategy=strategy, count=len(items), items=items)


# ---------- Milestone 4: personalisatie en AI-agent ----------

class PersonalizedCar(Car):
    match_score: float
    personal_score: float


class PreferencesIn(BaseModel):
    body_type: str | None = None
    fuel_type: str | None = None
    make: str | None = None
    max_price: float | None = Field(None, gt=0)


class PersonalizedRequest(BaseModel):
    liked: list[str] = Field(default_factory=list, max_length=100, description="vehicle_id's van de favorieten")
    preferences: PreferencesIn = Field(default_factory=PreferencesIn)
    limit: int = Field(10, ge=1, le=50)


class PersonalizedResponse(BaseModel):
    strategy: str = "personalized"
    profile: dict
    count: int
    items: list[PersonalizedCar]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)
    liked: list[str] = Field(default_factory=list, max_length=100)


class ChatResponse(BaseModel):
    reply: str
    cars: list[Car]
    tools_used: list[str]

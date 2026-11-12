import math

import pandas as pd
from pydantic import BaseModel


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

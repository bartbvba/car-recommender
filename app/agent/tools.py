"""Tools die de AI-agent mag gebruiken.

Het taalmodel kiest zelf welke tool het nodig heeft; wij voeren die uit op onze eigen
dataset. Zo verzint het model geen auto's of prijzen: alles komt uit de data.
"""
import math

import pandas as pd

from app.recommender.baseline import BaselineRecommender
from app.recommender.personalized import PersonalizedRecommender, Preferences

MAX_RESULTS = 6

# Gemiddelde prijzen in België (ongeveer, eind 2026)
FUEL_PRICE_EUR_L = {"Petrol": 1.75, "Diesel": 1.70, "Hybrid": 1.75, "Plug-in Hybrid": 1.75}
ELECTRICITY_EUR_KWH = 0.30
DEFAULT_KWH_100KM = 18.0

_FILTERS = {
    "body_type": {"type": "string", "enum": ["SUV", "Sedan", "Hatchback", "Coupe", "Pickup", "Crossover", "Minivan", "Van", "Convertible"]},
    "fuel_type": {"type": "string", "enum": ["Petrol", "Diesel", "Hybrid", "Electric", "Plug-in Hybrid"]},
    "make": {"type": "string", "description": "Automerk, bv. Toyota"},
    "max_price": {"type": "number", "description": "Maximumprijs in euro"},
}

TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "personal_recommendations",
        "description": "Gepersonaliseerde aanbevelingen op basis van de favorieten van de gebruiker "
                       "en de voorkeuren uit het gesprek. Gebruik dit om aanbevelingen te verfijnen.",
        "parameters": {"type": "object", "properties": {
            **_FILTERS, "limit": {"type": "integer", "minimum": 1, "maximum": MAX_RESULTS},
        }},
    }},
    {"type": "function", "function": {
        "name": "search_cars",
        "description": "De populairste beschikbare auto's met filters (zonder personalisatie).",
        "parameters": {"type": "object", "properties": {
            **_FILTERS,
            "price_segment": {"type": "string", "enum": ["Budget", "Mid Range", "Premium", "Luxury"]},
            "limit": {"type": "integer", "minimum": 1, "maximum": MAX_RESULTS},
        }},
    }},
    {"type": "function", "function": {
        "name": "compare_cars",
        "description": "Details van 2 tot 4 auto's naast elkaar, om ze te vergelijken.",
        "parameters": {"type": "object", "required": ["vehicle_ids"], "properties": {
            "vehicle_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 4},
        }},
    }},
    {"type": "function", "function": {
        "name": "yearly_costs",
        "description": "Schat de jaarlijkse kosten van een auto: brandstof of laden + onderhoud.",
        "parameters": {"type": "object", "required": ["vehicle_id"], "properties": {
            "vehicle_id": {"type": "string"},
            "km_per_year": {"type": "integer", "description": "Standaard 15000"},
        }},
    }},
]


def _clean(value):
    if isinstance(value, float) and math.isnan(value):
        return None
    if hasattr(value, "item"):  # numpy-getal -> gewoon Python-getal
        return value.item()
    return value


def car_summary(row: pd.Series) -> dict:
    """Compacte versie van een auto voor het taalmodel (minder tokens)."""
    fields = ["vehicle_id", "make", "model", "model_year", "body_type", "fuel_type", "listing_price",
              "engine_power_hp", "odometer_km", "fuel_consumption_combined_l_100km", "electric_range_km",
              "seat_count", "overall_safety_score", "reliability_score", "average_annual_maintenance_cost",
              "match_score"]
    return {f: _clean(row[f]) for f in fields if f in row.index and _clean(row[f]) is not None}


class CarTools:
    def __init__(self, recommender: BaselineRecommender, liked_ids: list[str]):
        self.rec = recommender
        self.personal = PersonalizedRecommender(recommender)
        self.liked_ids = liked_ids
        self.seen: dict[str, pd.Series] = {}  # alle auto's die de agent te zien kreeg

    def run(self, name: str, args: dict) -> dict:
        try:
            handler = getattr(self, f"tool_{name}")
        except AttributeError:
            return {"error": f"Onbekende tool {name}"}
        try:
            return handler(**args)
        except (KeyError, TypeError, ValueError) as exc:
            return {"error": str(exc)}

    def _rows(self, df: pd.DataFrame) -> list[dict]:
        for vid, row in df.iterrows():
            self.seen[vid] = row
        return [car_summary(row) for _, row in df.iterrows()]

    def tool_personal_recommendations(self, limit=MAX_RESULTS, **prefs) -> dict:
        df, profile = self.personal.recommend(self.liked_ids, Preferences(**prefs), min(limit, MAX_RESULTS))
        return {"profile": profile.summary(), "cars": self._rows(df)}

    def tool_search_cars(self, limit=MAX_RESULTS, **filters) -> dict:
        df = self.rec.popular(limit=min(limit, MAX_RESULTS), **filters)
        return {"cars": self._rows(df)}

    def tool_compare_cars(self, vehicle_ids: list[str]) -> dict:
        found = [v for v in vehicle_ids[:4] if v in self.rec.cars.index]
        missing = [v for v in vehicle_ids if v not in found]
        return {"cars": self._rows(self.rec.cars.loc[found]), "not_found": missing}

    def tool_yearly_costs(self, vehicle_id: str, km_per_year: int = 15000) -> dict:
        car = self.rec.get_car(vehicle_id)
        self.seen[vehicle_id] = car
        km = max(1000, min(int(km_per_year), 100000))
        if car["fuel_type"] == "Electric":
            kwh = _clean(car.get("energy_consumption_kwh_100km")) or DEFAULT_KWH_100KM
            energy = km / 100 * kwh * ELECTRICITY_EUR_KWH
            basis = f"{kwh} kWh/100km aan €{ELECTRICITY_EUR_KWH}/kWh"
        else:
            liters = _clean(car["fuel_consumption_combined_l_100km"]) or 0
            price = FUEL_PRICE_EUR_L.get(car["fuel_type"], 1.75)
            energy = km / 100 * liters * price
            basis = f"{liters} l/100km aan €{price}/l"
        maintenance = _clean(car.get("average_annual_maintenance_cost")) or 0
        return {
            "vehicle_id": vehicle_id, "km_per_year": km, "energy_cost_eur": round(energy),
            "maintenance_cost_eur": round(maintenance), "total_eur": round(energy + maintenance),
            "basis": basis,
        }

"""Baseline-recommender zonder machine learning.

Twee strategieën:
- popular: de populairste auto's, eventueel gefilterd (carrosserie, brandstof, budget...).
- similar: auto's uit dezelfde categorie (carrosserie + prijssegment) als een gekozen auto.

Populariteit = gemiddelde van vier genormaliseerde signalen (0-1):
marktpopulariteit, aantal views, favorieten en aanvragen.
"""
import pandas as pd

POPULARITY_SIGNALS = ["market_popularity_score", "listing_views", "listing_favorites", "inquiry_count"]
AVAILABLE_STATUSES = {"Available"}


class BaselineRecommender:
    def __init__(self, cars: pd.DataFrame):
        self.cars = cars.copy()
        self.cars["popularity_score"] = self._popularity(self.cars)
        self.cars = self.cars.set_index("vehicle_id", drop=False)

    @staticmethod
    def _popularity(df: pd.DataFrame) -> pd.Series:
        normalized = pd.DataFrame(index=df.index)
        for col in POPULARITY_SIGNALS:
            values = df[col]
            span = values.max() - values.min()
            normalized[col] = (values - values.min()) / span if span else 0.0
        # Ontbrekende signalen worden genegeerd: gemiddelde over wat er wel is.
        return normalized.mean(axis=1, skipna=True).fillna(0).round(4)

    def get_car(self, vehicle_id: str) -> pd.Series:
        if vehicle_id not in self.cars.index:
            raise KeyError(vehicle_id)
        return self.cars.loc[vehicle_id]

    def popular(
        self,
        limit: int = 10,
        body_type: str | None = None,
        fuel_type: str | None = None,
        price_segment: str | None = None,
        make: str | None = None,
        country: str | None = None,
        max_price: float | None = None,
        only_available: bool = True,
        diverse: bool = True,
    ) -> pd.DataFrame:
        df = self._candidates(only_available)
        for col, value in {
            "body_type": body_type,
            "fuel_type": fuel_type,
            "price_segment": price_segment,
            "make": make,
            "country": country,
        }.items():
            if value:
                df = df[df[col].str.lower() == value.lower()]
        if max_price is not None:
            df = df[df["listing_price"] <= max_price]
        return self._top(df, limit, diverse)

    def similar(
        self,
        vehicle_id: str,
        limit: int = 10,
        only_available: bool = True,
        diverse: bool = True,
    ) -> pd.DataFrame:
        seed = self.get_car(vehicle_id)
        df = self._candidates(only_available)
        df = df[
            (df["body_type"] == seed["body_type"])
            & (df["price_segment"] == seed["price_segment"])
            & (df["vehicle_id"] != vehicle_id)
        ]
        # Zelfde brandstoftype eerst, daarna op populariteit.
        df = df.assign(same_fuel=df["fuel_type"] == seed["fuel_type"])
        df = df.sort_values(["same_fuel", "popularity_score"], ascending=False)
        if diverse:
            df = df.drop_duplicates(subset=["make", "model"])
        return df.head(limit).drop(columns="same_fuel")

    def filter_options(self) -> dict[str, list[str]]:
        cols = ["make", "body_type", "fuel_type", "price_segment", "country"]
        return {col: sorted(self.cars[col].dropna().unique().tolist()) for col in cols}

    def _candidates(self, only_available: bool) -> pd.DataFrame:
        if only_available:
            return self.cars[self.cars["listing_status"].isin(AVAILABLE_STATUSES)]
        return self.cars

    @staticmethod
    def _top(df: pd.DataFrame, limit: int, diverse: bool) -> pd.DataFrame:
        df = df.sort_values("popularity_score", ascending=False)
        if diverse:
            # Max. één auto per model, zodat de top niet uit tien keer dezelfde wagen bestaat.
            df = df.drop_duplicates(subset=["make", "model"])
        return df.head(limit)

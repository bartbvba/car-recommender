"""Gepersonaliseerde recommender (content-based, milestone 4).

Het profiel van de gebruiker komt uit:
- de auto's die hij als favoriet aanduidde (hartje op de website);
- expliciete voorkeuren (carrosserie, brandstof, merk, budget), bv. van de AI-agent.

Elke beschikbare auto krijgt een match-score (0-1) met dat profiel:
    carrosserie 30% · brandstof 25% · prijs 25% · vermogen 10% · merk 10%
Eindscore = 75% match + 25% populariteit, zodat de lijst persoonlijk is maar toch
goede, gegeerde wagens bovenaan zet. Zonder profiel = gewoon de baseline.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.recommender.baseline import BaselineRecommender

WEIGHTS = {"body_type": 0.30, "fuel_type": 0.25, "price": 0.25, "power": 0.10, "make": 0.10}
MATCH_WEIGHT = 0.75


@dataclass
class Preferences:
    body_type: str | None = None
    fuel_type: str | None = None
    make: str | None = None
    max_price: float | None = None


@dataclass
class UserProfile:
    body_type: dict[str, float]
    fuel_type: dict[str, float]
    make: dict[str, float]
    target_price: float | None
    target_power: float | None
    liked_count: int

    def summary(self) -> dict:
        top = lambda d: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])][:3]
        return {
            "liked_count": self.liked_count,
            "body_types": top(self.body_type),
            "fuel_types": top(self.fuel_type),
            "makes": top(self.make),
            "target_price": round(self.target_price) if self.target_price else None,
            "target_power_hp": round(self.target_power) if self.target_power else None,
        }


def _shares(liked: pd.DataFrame, col: str) -> dict[str, float]:
    """Hoe vaak komt elke waarde voor in de favorieten? De vaakste krijgt 1.0."""
    if liked.empty:
        return {}
    counts = liked[col].str.lower().value_counts()
    return (counts / counts.max()).to_dict()


def build_profile(liked: pd.DataFrame, prefs: Preferences) -> UserProfile:
    profile = UserProfile(
        body_type=_shares(liked, "body_type"),
        fuel_type=_shares(liked, "fuel_type"),
        make=_shares(liked, "make"),
        target_price=float(liked["listing_price"].median()) if not liked.empty else None,
        target_power=float(liked["engine_power_hp"].median()) if not liked.empty else None,
        liked_count=len(liked),
    )
    # Een expliciete voorkeur weegt zwaarder dan wat we uit de favorieten afleiden.
    for col in ("body_type", "fuel_type", "make"):
        if value := getattr(prefs, col):
            setattr(profile, col, {value.lower(): 1.0})
    if prefs.max_price and (profile.target_price is None or profile.target_price > prefs.max_price):
        profile.target_price = prefs.max_price * 0.8
    return profile


def match_scores(cars: pd.DataFrame, profile: UserProfile) -> pd.Series:
    score = pd.Series(0.0, index=cars.index)
    total = 0.0
    for col in ("body_type", "fuel_type", "make"):
        wanted = getattr(profile, col)
        if wanted:
            score += WEIGHTS[col] * cars[col].str.lower().map(wanted).fillna(0.0)
            total += WEIGHTS[col]
    # Prijs en vermogen: 1.0 bij exact dezelfde waarde, ~0.25 bij dubbel of half zoveel.
    for col, key, target in (("listing_price", "price", profile.target_price),
                             ("engine_power_hp", "power", profile.target_power)):
        if target:
            ratio = np.log(cars[col].clip(lower=1) / target).abs()
            score += WEIGHTS[key] * np.exp(-2 * ratio).fillna(0.0)
            total += WEIGHTS[key]
    return score / total if total else score


class PersonalizedRecommender:
    def __init__(self, baseline: BaselineRecommender):
        self.baseline = baseline

    def recommend(
        self,
        liked_ids: list[str],
        prefs: Preferences | None = None,
        limit: int = 10,
        diverse: bool = True,
    ) -> tuple[pd.DataFrame, UserProfile]:
        prefs = prefs or Preferences()
        cars = self.baseline.cars
        known = [v for v in dict.fromkeys(liked_ids) if v in cars.index]
        profile = build_profile(cars.loc[known], prefs)

        df = self.baseline.candidates(only_available=True)
        # Favorieten (en andere advertenties van hetzelfde model) niet opnieuw aanraden
        liked_models = set(zip(cars.loc[known, "make"], cars.loc[known, "model"]))
        df = df[[(mk, md) not in liked_models for mk, md in zip(df["make"], df["model"])]]
        if prefs.max_price:
            df = df[df["listing_price"] <= prefs.max_price]

        match = match_scores(df, profile)
        df = df.assign(
            match_score=match.round(4),
            personal_score=(MATCH_WEIGHT * match + (1 - MATCH_WEIGHT) * df["popularity_score"]).round(4),
        ).sort_values("personal_score", ascending=False)
        if diverse:
            df = df.drop_duplicates(subset=["make", "model"])
        return df.head(limit), profile

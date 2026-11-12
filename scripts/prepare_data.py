"""Zet de ruwe dataset (470 kolommen, ~220 MB) om naar een compacte, propere versie.

Gebruik:
    python scripts/prepare_data.py --input data/raw/cars_dataset.csv
"""
import argparse
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "cars_dataset.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "cars_clean.csv.gz"

# Enkel de kolommen die de recommender (en later de agent) nodig heeft.
COLUMNS = [
    # identificatie
    "vehicle_id", "make", "model", "model_variant", "model_year", "vehicle_age",
    # categorie
    "body_type", "vehicle_class", "fuel_type", "transmission_type", "drivetrain",
    "price_segment", "market_segment", "seat_count",
    # specs
    "engine_power_hp", "fuel_consumption_combined_l_100km", "energy_consumption_kwh_100km",
    "electric_range_km", "co2_emissions_g_km",
    # staat & kwaliteit
    "odometer_km", "condition_grade", "overall_condition_score",
    "overall_safety_score", "reliability_score", "average_annual_maintenance_cost",
    # advertentie
    "listing_price", "listing_status", "country", "city",
    # populariteitssignalen
    "market_popularity_score", "listing_views", "listing_favorites", "inquiry_count",
]

# Zonder deze velden is een auto niet bruikbaar als aanbeveling.
REQUIRED = ["vehicle_id", "make", "model", "body_type", "fuel_type", "price_segment", "listing_price"]


def prepare(input_path: Path, output_path: Path) -> pd.DataFrame:
    df = pd.read_csv(input_path, usecols=COLUMNS)
    n_raw = len(df)

    df = df.dropna(subset=REQUIRED)
    df = df.drop_duplicates(subset="vehicle_id")
    df = df[df["listing_price"] > 0]
    df["model_variant"] = df["model_variant"].fillna(df["model"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, compression="gzip")
    print(f"{n_raw} -> {len(df)} rijen, {len(df.columns)} kolommen, opgeslagen in {output_path}")
    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    prepare(args.input, args.output)

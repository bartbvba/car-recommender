from pathlib import Path

import pandas as pd


def load_cars(path: Path) -> pd.DataFrame:
    """Laadt de voorbereide dataset (output van scripts/prepare_data.py)."""
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset niet gevonden op {path}. Draai eerst: python scripts/prepare_data.py"
        )
    return pd.read_csv(path)

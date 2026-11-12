import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Via een omgevingsvariabele aanpasbaar (handig voor Docker/cloud in latere milestones).
DATA_PATH = Path(os.getenv("CARS_DATA_PATH", PROJECT_ROOT / "data" / "processed" / "cars_clean.csv.gz"))

DEFAULT_LIMIT = 10
MAX_LIMIT = 50

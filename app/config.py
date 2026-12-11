import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Via een omgevingsvariabele aanpasbaar (handig voor Docker/cloud in latere milestones).
DATA_PATH = Path(os.getenv("CARS_DATA_PATH", PROJECT_ROOT / "data" / "processed" / "cars_clean.csv.gz"))

DEFAULT_LIMIT = 10
MAX_LIMIT = 50

# AI-agent (milestone 4): Azure OpenAI. De sleutel komt uit een omgevingsvariabele
# (lokaal uit .env, in Azure als secret) en staat dus nooit in de code.
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")

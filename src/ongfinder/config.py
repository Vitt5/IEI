import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
EJEMPLOS_DIR = DATA_DIR / "ejemplos"  # ficheros pequeños para probar la importación

load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")
AI_PROVIDER = os.getenv("AI_PROVIDER", "anthropic")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# URL base de cada wrapper (en la VM se cambia en el .env por la IP/host donde corran)
WRAPPER_CV_URL = os.getenv("WRAPPER_CV_URL", "http://localhost:8001")
WRAPPER_CAT_URL = os.getenv("WRAPPER_CAT_URL", "http://localhost:8002")

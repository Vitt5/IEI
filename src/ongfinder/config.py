import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"

load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")

# URL base de cada wrapper (en la VM se cambia en el .env por la IP/host donde corran)
WRAPPER_CV_URL = os.getenv("WRAPPER_CV_URL", "http://localhost:8001")
WRAPPER_CAT_URL = os.getenv("WRAPPER_CAT_URL", "http://localhost:8002")
WRAPPER_CAN_URL = os.getenv("WRAPPER_CAN_URL", "http://localhost:8003")

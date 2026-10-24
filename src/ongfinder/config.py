import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
EJEMPLOS_DIR = DATA_DIR / "ejemplos"  # ficheros pequeños para probar la importación
MUESTRAS_DIR = DATA_DIR / "muestras"  # subconjunto representativo de 5 registros reales por fuente

load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")
AI_PROVIDER = os.getenv("AI_PROVIDER", "anthropic")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

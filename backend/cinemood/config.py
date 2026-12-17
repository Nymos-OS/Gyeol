"""환경 변수와 경로 설정."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
MOVIES_PATH = DATA_DIR / "movies.jsonl"
CHROMA_DIR = DATA_DIR / "chroma"
COLLECTION = "movies"

TMDB_TOKEN = os.getenv("TMDB_TOKEN", "")
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
COLLECT_PAGES = int(os.getenv("COLLECT_PAGES", "50"))

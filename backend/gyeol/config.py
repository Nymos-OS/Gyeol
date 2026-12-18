"""환경 변수와 경로 설정."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
MOVIES_PATH = DATA_DIR / "movies.jsonl"
COLLECTION = "movies"

TMDB_TOKEN = os.getenv("TMDB_TOKEN", "")
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")

# 모델마다 색인을 따로 둔다. 그래야 bge-m3 와 e5-small 을 번갈아 평가할 수 있다.
# (bge-m3 는 예전 경로 data/chroma 를 그대로 쓴다)
_slug = EMBED_MODEL.split("/")[-1].lower()
CHROMA_DIR = DATA_DIR / ("chroma" if _slug == "bge-m3" else f"chroma-{_slug}")

# 브라우저 검색용 정적 색인 (scripts.export_static)
STATIC_DIR = ROOT / "frontend" / "public" / "index"
BROWSER_MODEL = "Xenova/multilingual-e5-small"  # intfloat/multilingual-e5-small 의 ONNX 변환본
COLLECT_PAGES = int(os.getenv("COLLECT_PAGES", "200"))

# 검색 재정렬 가중치 (scripts.evaluate --sweep 으로 고른 값을 넣으면 된다)
RATING_W = float(os.getenv("RATING_W", "0.02"))  # 평점 1점당 가산점 (6.5점 기준)
POP_W = float(os.getenv("POP_W", "0.12"))        # 가장 유명한 영화가 받는 최대 가산점

# LLM 분위기 설명 (scripts.describe_moods)
MOODS_PATH = DATA_DIR / "moods.jsonl"
LLM_MODEL = os.getenv("LLM_MODEL", "claude-opus-5-5")

"""문장 임베딩. e5 계열은 query:/passage: 접두어가 필요하다."""
from functools import lru_cache

from sentence_transformers import SentenceTransformer

from .config import EMBED_MODEL


@lru_cache
def _model() -> SentenceTransformer:
    return SentenceTransformer(EMBED_MODEL)


def _prefix(kind: str) -> str:
    return f"{kind}: " if "e5" in EMBED_MODEL.lower() else ""


def embed_passages(texts: list[str]) -> list[list[float]]:
    p = _prefix("passage")
    return _model().encode([p + t for t in texts], normalize_embeddings=True,
                           batch_size=32, show_progress_bar=True).tolist()


def embed_query(text: str) -> list[float]:
    return _model().encode(_prefix("query") + text, normalize_embeddings=True).tolist()

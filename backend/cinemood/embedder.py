"""문장 임베딩. e5 계열은 query:/passage: 접두어가 필요하다."""
from functools import lru_cache

from .config import EMBED_MODEL


@lru_cache
def _model():
    from sentence_transformers import SentenceTransformer  # 무거워서 필요할 때만 불러온다

    model = SentenceTransformer(EMBED_MODEL)
    model.max_seq_length = 512  # 리뷰가 길어도 속도가 너무 느려지지 않게
    return model


def _prefix(kind: str) -> str:
    return f"{kind}: " if "e5" in EMBED_MODEL.lower() else ""


def embed_passages(texts: list[str]) -> list[list[float]]:
    p = _prefix("passage")
    return _model().encode([p + t for t in texts], normalize_embeddings=True,
                           batch_size=16, show_progress_bar=True).tolist()


def embed_query(text: str) -> list[float]:
    return _model().encode(_prefix("query") + text, normalize_embeddings=True).tolist()

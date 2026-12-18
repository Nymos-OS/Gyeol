"""검색 파이프라인: 검색어 해석 → 임베딩 → 후보 넉넉히 → 장르·평점으로 재정렬.

mode 로 단계를 끄고 켤 수 있어서 평가(scripts/evaluate.py)에서 각 단계의 효과를 비교한다.
  - "baseline": 문장을 그대로 임베딩해서 검색
  - "expand":   분위기 표현을 덧붙여 임베딩 (재정렬 없음)
  - "mood":     expand + 장르 재정렬
  - "rated":    mood + 평점·인지도 가산점 (기본값)
"""
from .config import POP_W, RATING_W
from .embedder import embed_query
from .mood import POOL_SIZE, Interpretation, interpret, rerank
from .prior import prior
from .store import search

MODES = ("baseline", "expand", "mood", "rated")
POOL = POOL_SIZE


def candidates(col, q: str, mode: str, k: int, where: dict | None = None):
    """임베딩 검색까지만. 평가에서 가중치를 바꿔 가며 재정렬만 반복할 때 쓴다."""
    it = interpret(q) if mode != "baseline" else Interpretation()
    n = k if mode in ("baseline", "expand") else min(max(k, POOL), col.count())
    return it, search(col, embed_query(it.query_text(q)), k=n, where=where)


def finalize(cands: list[dict], it: Interpretation, mode: str, k: int,
             rating_w: float = RATING_W, pop_w: float = POP_W) -> list[dict]:
    movies = [dict(m) for m in cands]  # 원본을 건드리지 않게 복사
    if mode in ("baseline", "expand"):
        for m in movies:
            m["similarity"] = m["score"]
        return movies[:k]
    movies = rerank(movies, it)
    if mode == "rated":
        for m in movies:
            m["score"] = round(m["score"] + prior(m, rating_w, pop_w), 4)
        movies.sort(key=lambda m: m["score"], reverse=True)
    return movies[:k]


def mood_search(col, q: str, k: int = 12, where: dict | None = None, mode: str = "rated") -> dict:
    if mode not in MODES:
        raise ValueError(f"mode 는 {MODES} 중 하나여야 해요")
    it, cands = candidates(col, q, mode, k, where)
    return {
        "query": q,
        "mode": mode,
        "interpreted": {"matched": it.matched, "prefer": sorted(it.prefer), "avoid": sorted(it.avoid)},
        "results": finalize(cands, it, mode, k),
    }

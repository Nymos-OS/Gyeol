"""검색 파이프라인: 검색어 해석 → 임베딩 → 후보 넉넉히 → 장르로 재정렬.

mode 로 단계를 끄고 켤 수 있어서 평가(scripts/evaluate.py)에서 각 단계의 효과를 비교한다.
  - "baseline": 문장을 그대로 임베딩해서 검색
  - "expand":   분위기 표현을 덧붙여 임베딩 (재정렬 없음)
  - "mood":     expand + 장르 재정렬 (기본값)
"""
from .embedder import embed_query
from .mood import Interpretation, interpret, rerank
from .store import search

MODES = ("baseline", "expand", "mood")


def mood_search(col, q: str, k: int = 12, where: dict | None = None, mode: str = "mood") -> dict:
    if mode not in MODES:
        raise ValueError(f"mode 는 {MODES} 중 하나여야 해요")
    it = interpret(q) if mode != "baseline" else Interpretation()
    vector = embed_query(it.query_text(q))
    if mode == "mood":
        results = rerank(search(col, vector, k=max(k * 8, 100), where=where), it)[:k]
    else:
        results = search(col, vector, k=k, where=where)
        for m in results:
            m["similarity"] = m["score"]
    return {
        "query": q,
        "mode": mode,
        "interpreted": {"matched": it.matched, "prefer": sorted(it.prefer), "avoid": sorted(it.avoid)},
        "results": results,
    }

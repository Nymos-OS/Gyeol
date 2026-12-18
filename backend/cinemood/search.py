"""검색 파이프라인: 검색어 해석 → 임베딩 → 후보 넉넉히 → 장르로 재정렬."""
from .embedder import embed_query
from .mood import interpret, rerank
from .store import search


def mood_search(col, q: str, k: int = 12, where: dict | None = None) -> dict:
    it = interpret(q)
    candidates = search(col, embed_query(it.query_text(q)), k=min(k * 8, 100), where=where)
    return {
        "query": q,
        "interpreted": {"matched": it.matched, "prefer": sorted(it.prefer), "avoid": sorted(it.avoid)},
        "results": rerank(candidates, it)[:k],
    }

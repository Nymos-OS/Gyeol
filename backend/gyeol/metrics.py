"""검색 품질 지표. 모두 상위 k개 결과 기준."""
import re


def norm(title: str) -> str:
    return re.sub(r"[\W_]+", "", title).lower()


def is_relevant(movie: dict, relevant: set[str]) -> bool:
    return norm(movie.get("original_title", "")) in relevant or norm(movie.get("title", "")) in relevant


def score_query(results: list[dict], relevant: set[str], genres: set[str], forbid: set[str], k: int = 10) -> dict:
    top = results[:k]
    hits = [i for i, m in enumerate(top) if is_relevant(m, relevant)]
    return {
        "hit": 1.0 if hits else 0.0,                                   # 정답이 하나라도 있나
        "recall": len(hits) / len(relevant) if relevant else 0.0,      # 정답 중 몇 개를 찾았나
        "mrr": 1 / (hits[0] + 1) if hits else 0.0,                     # 첫 정답이 얼마나 위에 있나
        "genre_prec": sum(bool(set(m["genres"]) & genres) for m in top) / len(top) if top and genres else 0.0,
        "violation": sum(bool(set(m["genres"]) & forbid) for m in top) / len(top) if top else 0.0,
    }


def mean(rows: list[dict]) -> dict:
    return {key: sum(r[key] for r in rows) / len(rows) for key in rows[0]} if rows else {}

"""평점과 인지도로 주는 가산점 (사전 확률, prior).

유사도가 비슷하면 많이 알려지고 평이 좋은 영화가 '그 분위기의 대표작'일 가능성이 높다.
인지도는 movies.jsonl 의 순서로 계산한다. 수집할 때 투표 수 많은 순으로 받았기 때문에
색인을 다시 만들지 않아도 된다.
"""
import json
from functools import lru_cache

from .config import MOVIES_PATH


@lru_cache
def popularity() -> dict[int, float]:
    """영화 id → 0~1 (1이 가장 유명)."""
    if not MOVIES_PATH.exists():
        return {}
    ids = [json.loads(line)["id"] for line in MOVIES_PATH.open(encoding="utf-8")]
    n = max(len(ids) - 1, 1)
    return {mid: 1 - i / n for i, mid in enumerate(ids)}


def prior(movie: dict, rating_w: float, pop_w: float) -> float:
    rating = movie.get("vote_average") or 6.5
    return rating_w * (rating - 6.5) + pop_w * popularity().get(movie["id"], 0.0)

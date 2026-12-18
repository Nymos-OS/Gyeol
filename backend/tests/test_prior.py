import json

import cinemood.prior as P
from cinemood.mood import interpret
from cinemood.search import finalize


def test_prior_prefers_famous_well_rated(tmp_path, monkeypatch):
    path = tmp_path / "movies.jsonl"
    path.write_text("\n".join(json.dumps({"id": i}) for i in (1, 2, 3)), encoding="utf-8")
    monkeypatch.setattr(P, "MOVIES_PATH", path)
    P.popularity.cache_clear()
    assert P.popularity() == {1: 1.0, 2: 0.5, 3: 0.0}
    famous = {"id": 1, "vote_average": 8.0}
    obscure = {"id": 3, "vote_average": 6.0}
    assert P.prior(famous, 0.02, 0.04) > P.prior(obscure, 0.02, 0.04)

    cands = [
        {"id": 3, "title": "B", "genres": ["드라마"], "score": 0.53, "vote_average": 6.0},
        {"id": 1, "title": "A", "genres": ["드라마"], "score": 0.52, "vote_average": 8.0},
    ]
    it = interpret("잔잔한 영화")
    assert [m["title"] for m in finalize(cands, it, "mood", 2)] == ["B", "A"]
    assert [m["title"] for m in finalize(cands, it, "rated", 2, 0.02, 0.04)] == ["A", "B"]
    assert cands[0]["score"] == 0.53  # 원본은 그대로
    P.popularity.cache_clear()

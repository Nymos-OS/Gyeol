from cinemood.mood import interpret, rerank


def test_calm_rainy_query_avoids_horror():
    it = interpret("비 오는 날 혼자 보기 좋은 잔잔한 영화")
    assert {"비 오는", "혼자", "잔잔"} <= set(it.matched)
    assert "공포" in it.avoid and "드라마" in it.prefer
    assert "calm" in it.query_text("q")


def test_prefer_wins_over_avoid():
    it = interpret("무섭지만 잔잔한 영화")
    assert "공포" not in it.avoid


def test_rerank_pushes_horror_down():
    it = interpret("잔잔한 영화")
    movies = [
        {"title": "노크 노크", "genres": ["공포"], "score": 0.55},
        {"title": "패터슨", "genres": ["드라마"], "score": 0.50},
    ]
    assert [m["title"] for m in rerank(movies, it)] == ["패터슨", "노크 노크"]

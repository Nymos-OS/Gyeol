from gyeol.mood import interpret, rerank


def test_calm_rainy_query_avoids_horror():
    it = interpret("비 오는 날 혼자 보기 좋은 잔잔한 영화")
    assert {"비 오는 날", "혼자", "잔잔함"} <= set(it.matched)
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


def test_moving_query_pushes_down_dark_films():
    it = interpret("펑펑 울고 싶을 때 보는 감동 영화")
    movies = [
        {"title": "파이트 클럽", "genres": ["드라마", "스릴러"], "score": 0.56,
         "mood": "분위기: 어둡고 날 선 영화다.\n태그: 어두운, 불안한, 냉소적인, 충격적인"},
        {"title": "그린 마일", "genres": ["드라마", "범죄"], "score": 0.50,
         "mood": "분위기: 먹먹하고 따뜻한 여운이 남는다.\n태그: 먹먹한, 따뜻한, 뭉클한"},
        {"title": "반딧불이의 묘", "genres": ["애니메이션", "드라마", "전쟁"], "score": 0.49,
         "mood_tags": ["가슴 아픈", "먹먹한"], "mood": "눈물이 멈추지 않는다."},
    ]
    order = [m["title"] for m in rerank(movies, it)]
    assert order[-1] == "파이트 클럽"
    assert order[0] == "반딧불이의 묘"  # 범죄 장르 감점을 받은 그린 마일보다 위


def test_hint_wins_over_conflict_when_both_asked():
    it = interpret("무섭지만 따뜻한 영화")
    assert "공포" not in it.conflicts or "공포" not in it.hints
    assert not (it.hints & it.conflicts)


def test_crying_query_prefers_sad_over_merely_warm():
    it = interpret("펑펑 울고 싶을 때 보는 감동 영화")
    sad = {"title": "sad", "genres": ["드라마"], "score": 0.85, "mood_tags": ["먹먹한", "눈물나는"]}
    warm = {"title": "warm", "genres": ["애니메이션"], "score": 0.86, "mood_tags": ["밝은", "경쾌한", "따뜻한"]}
    assert [m["title"] for m in rerank([warm, sad], it)] == ["sad", "warm"]


def test_labels_are_nouns():
    assert interpret("외롭고 무서운 영화").matched == ["외로움", "공포"]


def test_longer_trigger_wins_and_idioms():
    assert interpret("시간 여행 이야기").matched == ["시간 여행"]
    assert "인생" not in interpret("내 인생 영화가 될 만한 명작").matched
    assert "이별" in interpret("헤어진 연인이 생각날 때 보는 영화").matched

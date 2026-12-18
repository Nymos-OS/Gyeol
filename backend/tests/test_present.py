from cinemood.present import parse_mood, present


def test_parse_mood():
    desc, tags = parse_mood("분위기: 느긋하고 따뜻하다.\n두 번째 줄이다.\n\n태그: 잔잔한, 따뜻한 , 비 오는 날")
    assert desc == "느긋하고 따뜻하다.\n두 번째 줄이다."
    assert tags == ["잔잔한", "따뜻한", "비 오는 날"]


def test_parse_mood_handles_missing_and_free_text():
    assert parse_mood("") == ("", [])
    assert parse_mood("그냥 문장") == ("그냥 문장", [])


def test_present_drops_heavy_fields():
    out = present({"id": 1, "title": "A", "reviews": ["long"], "keywords": ["x"], "score": 0.5})
    assert "reviews" not in out and "keywords" not in out
    assert out["mood"] == "" and out["mood_tags"] == []

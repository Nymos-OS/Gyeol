from cinemood.document import to_document


def test_to_document_includes_core_fields():
    doc = to_document({
        "title": "리틀 포레스트", "year": "2018", "genres": ["드라마"],
        "tagline": "", "overview": "고향으로 돌아온 혜원의 사계절.",
        "keywords": ["countryside", "cooking"],
    })
    assert "리틀 포레스트 (2018)" in doc
    assert "장르: 드라마" in doc
    assert "사계절" in doc
    assert "cooking" in doc


def test_to_document_includes_reviews():
    doc = to_document({"title": "패터슨", "year": "2016", "reviews": ["quiet, gentle and poetic"]})
    assert "Reviews: quiet, gentle and poetic" in doc


def test_mood_comes_before_reviews():
    doc = to_document({"title": "패터슨", "year": "2016", "mood": "분위기: 잔잔한", "reviews": ["long review"]})
    assert doc.index("분위기: 잔잔한") < doc.index("Reviews:")

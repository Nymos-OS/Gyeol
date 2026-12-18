from cinemood.metrics import norm, score_query


def _m(title, genres, original=""):
    return {"title": title, "original_title": original or title, "genres": genres}


def test_score_query():
    results = [_m("노크 노크", ["공포"], "Knock Knock"), _m("패터슨", ["드라마"], "Paterson")]
    s = score_query(results, {norm("Paterson"), norm("Her")}, {"드라마"}, {"공포"}, k=10)
    assert s["hit"] == 1.0
    assert s["recall"] == 0.5
    assert s["mrr"] == 0.5
    assert s["genre_prec"] == 0.5
    assert s["violation"] == 0.5


def test_norm_ignores_punctuation_and_case():
    assert norm("When Harry Met Sally...") == norm("when harry met sally")
    assert norm("장화, 홍련") == norm("장화 홍련")

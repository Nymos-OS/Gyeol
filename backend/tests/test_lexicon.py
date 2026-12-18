import json

from gyeol.mood import interpret, lexicon


def test_lexicon_is_json_and_matches_python_rules():
    lex = json.loads(json.dumps(lexicon(), ensure_ascii=False))
    calm = next(m for m in lex["moods"] if "잔잔" in m["triggers"])
    assert "공포" in calm["avoid"] and "calm" in calm["expand"]
    # 브라우저 쪽은 이 JSON 만 보고 interpret() 와 같은 결과를 내야 한다
    hits = [(m, next(t for t in m["triggers"] if t in "잔잔한 영화")) for m in lex["moods"]
            if any(t in "잔잔한 영화" for t in m["triggers"])]
    assert [m["labels"][t] for m, t in hits] == interpret("잔잔한 영화").matched == ["잔잔함"]

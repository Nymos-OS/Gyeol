"""영화 한 편을 임베딩할 문장으로 만든다. 무엇을 넣느냐가 검색 품질을 크게 좌우한다.

줄거리는 "무슨 일이 일어나는지"만 말하고 "어떤 느낌인지"는 잘 말하지 않는다.
그래서 분위기 검색에는 키워드와 관객 리뷰가 중요하다.
"""


def to_document(m: dict) -> str:
    parts = [f"{m['title']} ({m.get('year', '')})"]
    if m.get("genres"):
        parts.append("장르: " + ", ".join(m["genres"]))
    if m.get("tagline"):
        parts.append(m["tagline"])
    if m.get("overview"):
        parts.append(m["overview"])
    if m.get("keywords"):
        parts.append("Keywords: " + ", ".join(m["keywords"][:20]))
    if m.get("reviews"):
        parts.append("Reviews: " + " / ".join(m["reviews"]))
    return "\n".join(parts)

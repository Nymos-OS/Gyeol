"""영화 한 편을 임베딩할 문장으로 만든다. 무엇을 넣느냐가 검색 품질을 크게 좌우한다."""


def to_document(m: dict) -> str:
    parts = [f"{m['title']} ({m.get('year', '')})"]
    if m.get("genres"):
        parts.append("장르: " + ", ".join(m["genres"]))
    if m.get("tagline"):
        parts.append(m["tagline"])
    if m.get("overview"):
        parts.append(m["overview"])
    if m.get("keywords"):
        parts.append("키워드: " + ", ".join(m["keywords"][:20]))
    return "\n".join(parts)

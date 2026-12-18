"""API 응답용으로 영화 정보를 정리한다. 리뷰 원문처럼 화면에 필요 없는 큰 필드는 뺀다."""
import re

FIELDS = ("id", "title", "original_title", "year", "runtime", "genres", "overview",
          "poster_path", "vote_average", "score", "similarity")


def parse_mood(text: str) -> tuple[str, list[str]]:
    """LLM 이 쓴 '분위기: ...\n태그: a, b' 를 (설명, 태그 목록)으로 나눈다."""
    if not text:
        return "", []
    desc = re.search(r"분위기\s*:\s*(.+?)(?:\n\s*태그\s*:|$)", text, re.S)
    tags = re.search(r"태그\s*:\s*(.+)", text)
    description = (desc.group(1) if desc else text).strip()
    tag_list = [t.strip() for t in tags.group(1).split(",") if t.strip()] if tags else []
    return description, tag_list


def present(movie: dict) -> dict:
    out = {k: movie.get(k) for k in FIELDS if k in movie}
    out["mood"], out["mood_tags"] = parse_mood(movie.get("mood", ""))
    return out

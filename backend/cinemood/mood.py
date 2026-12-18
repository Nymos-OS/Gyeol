"""분위기 단어 사전. 검색어를 해석해서 (1) 임베딩에 넣을 영어 분위기 표현과
(2) 장르 가산점/감점을 만든다.

왜 필요한가: 문장 하나를 통째로 임베딩하면 "혼자", "비" 같은 구체적인 단어가
"잔잔한" 같은 분위기 단어보다 강하게 작용해서, '혼자 집에 있다가 습격당하는'
공포 영화가 위로 올라온다. 분위기 단어를 따로 해석해 보강하면 이 문제가 줄어든다.
색인을 다시 만들 필요 없이 검색할 때만 적용된다.
"""
from dataclasses import dataclass, field


@dataclass
class Mood:
    triggers: tuple[str, ...]
    expand: str = ""
    prefer: tuple[str, ...] = ()
    avoid: tuple[str, ...] = ()


CALM_AVOID = ("공포", "스릴러", "액션", "전쟁", "범죄")

MOODS = [
    Mood(("잔잔", "차분", "조용", "힐링", "편안", "포근", "따뜻"),
         "calm, quiet, gentle, slow-paced, heartwarming, contemplative, slice of life",
         ("드라마", "로맨스", "가족", "음악"), CALM_AVOID),
    Mood(("비 오는", "비오는", "우울", "쓸쓸", "외로", "센치", "울적"),
         "melancholic, rainy day, lonely, bittersweet, nostalgic, wistful",
         ("드라마", "로맨스"), ("공포",)),
    Mood(("혼자",), "introspective, personal, solitude, self-reflection"),
    Mood(("감동", "눈물", "울고", "뭉클", "여운"),
         "moving, emotional, touching, tearjerker, lingering",
         ("드라마", "가족"), ("공포",)),
    Mood(("웃긴", "웃으", "가벼운", "유쾌", "재밌", "코믹"),
         "funny, lighthearted, feel-good, comedy",
         ("코미디", "애니메이션", "가족"), ("공포", "전쟁")),
    Mood(("설레", "로맨틱", "사랑", "연애", "데이트"),
         "romantic, love story, sweet, charming", ("로맨스",), ("공포", "전쟁")),
    Mood(("여행", "떠나고", "풍경"),
         "travel, road trip, journey, scenic, wanderlust", ("모험", "드라마")),
    Mood(("몽환", "새벽", "신비", "꿈같"),
         "dreamy, surreal, atmospheric, ethereal, night", ("판타지", "드라마", "로맨스")),
    Mood(("무서", "무섭", "공포", "소름", "오싹"),
         "scary, horror, creepy, terrifying", ("공포", "스릴러")),
    Mood(("긴장", "스릴", "반전", "추리"),
         "suspenseful, tense, twist ending, mystery", ("스릴러", "미스터리", "범죄")),
    Mood(("신나", "통쾌", "화끈", "액션"),
         "exciting, thrilling, action-packed, adrenaline", ("액션", "모험")),
]


@dataclass
class Interpretation:
    matched: list[str] = field(default_factory=list)
    expand: list[str] = field(default_factory=list)
    prefer: set[str] = field(default_factory=set)
    avoid: set[str] = field(default_factory=set)

    def query_text(self, q: str) -> str:
        return q if not self.expand else f"{q}\nMood: {', '.join(self.expand)}"


def interpret(q: str) -> Interpretation:
    it = Interpretation()
    for mood in MOODS:
        hit = next((t for t in mood.triggers if t in q), None)
        if hit:
            it.matched.append(hit)
            if mood.expand:
                it.expand.append(mood.expand)
            it.prefer.update(mood.prefer)
            it.avoid.update(mood.avoid)
    it.avoid -= it.prefer  # "무서운데 잔잔한" 처럼 겹치면 원하는 쪽을 살린다
    return it


POOL_SIZE = 100  # 재정렬 전에 벡터 검색으로 뽑는 후보 수
PREFER_BONUS = 0.05
AVOID_PENALTY = 0.15


def rerank(movies: list[dict], it: Interpretation) -> list[dict]:
    for m in movies:
        genres = set(m.get("genres", []))
        adj = 0.0
        if genres & it.prefer:
            adj += PREFER_BONUS
        if genres & it.avoid:
            adj -= AVOID_PENALTY
        m["similarity"] = m["score"]
        m["score"] = round(m["score"] + adj, 4)
    return sorted(movies, key=lambda m: m["score"], reverse=True)


def lexicon() -> dict:
    """브라우저 검색이 같은 규칙을 쓰도록 JSON 으로 내보낸다."""
    return {
        "moods": [{"triggers": list(m.triggers), "expand": m.expand,
                   "prefer": list(m.prefer), "avoid": list(m.avoid)} for m in MOODS],
        "prefer_bonus": PREFER_BONUS,
        "avoid_penalty": AVOID_PENALTY,
    }

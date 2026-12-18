"""분위기 단어 사전. 검색어를 해석해서 (1) 임베딩에 넣을 영어 분위기 표현과
(2) 장르 가산점/감점, (3) LLM 분위기 설명·태그에 대한 가산점/감점을 만든다.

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
    hints: tuple[str, ...] = ()      # 영화 분위기 설명에 있으면 가산점 (어울리는 느낌)
    conflicts: tuple[str, ...] = ()  # 있으면 감점 (정반대 느낌)


CALM_AVOID = ("공포", "스릴러", "액션", "전쟁", "범죄")
DARK = ("섬뜩", "잔혹", "폭력", "공포", "냉소", "불안", "충격")

MOODS = [
    Mood(("잔잔", "차분", "조용", "힐링", "편안", "포근", "따뜻"),
         "calm, quiet, gentle, slow-paced, heartwarming, contemplative, slice of life",
         ("드라마", "로맨스", "가족", "음악"), CALM_AVOID,
         ("잔잔", "차분", "느긋", "고요", "따뜻", "포근", "서정", "평온"),
         DARK + ("긴장", "강렬", "숨 가쁜", "박진감")),
    Mood(("비 오는", "비오는", "우울", "쓸쓸", "외로", "외롭", "센치", "울적"),
         "melancholic, rainy day, lonely, bittersweet, nostalgic, wistful",
         ("드라마", "로맨스"), ("공포",),
         ("쓸쓸", "촉촉", "먹먹", "우울", "외로", "서정", "아련", "비 오는"),
         ("섬뜩", "잔혹", "폭력", "공포")),
    Mood(("혼자",), "introspective, personal, solitude, self-reflection"),
    Mood(("감동", "뭉클", "여운"),
         "moving, emotional, touching, lingering",
         ("드라마", "가족"), ("공포", "스릴러", "범죄", "액션"),
         ("감동", "뭉클", "먹먹", "애틋", "울컥", "여운"),
         DARK + ("소름",)),
    # '울고 싶을 때'는 따뜻한 영화가 아니라 슬픈 영화를 찾는 것: 밝고 경쾌한 쪽은 감점
    Mood(("눈물", "울고", "울컥", "슬픈", "펑펑", "오열"),
         "sad, heartbreaking, tearjerker, grief, loss, bittersweet ending",
         ("드라마", "로맨스"), ("공포", "스릴러", "범죄", "액션", "코미디"),
         ("슬픔", "슬픈", "먹먹", "눈물", "애잔", "애틋", "비극", "가슴 아픈", "울컥", "절절", "상실", "애절", "비통"),
         DARK + ("소름", "밝은", "경쾌", "유쾌", "코믹", "발랄", "흥겨", "장난")),
    Mood(("웃긴", "웃으", "가벼운", "유쾌", "재밌", "코믹"),
         "funny, lighthearted, feel-good, comedy",
         ("코미디", "애니메이션", "가족"), ("공포", "전쟁"),
         ("유쾌", "경쾌", "웃음", "코믹", "가벼운", "발랄", "유머"),
         ("어두운", "무거운", "잔혹", "섬뜩", "비극")),
    Mood(("설레", "로맨틱", "사랑", "연애", "데이트"),
         "romantic, love story, sweet, charming", ("로맨스",), ("공포", "전쟁"),
         ("설레", "로맨틱", "달콤", "사랑스러", "풋풋"), ("잔혹", "섬뜩", "폭력")),
    Mood(("여행", "떠나고", "풍경"),
         "travel, road trip, journey, scenic, wanderlust", ("모험", "드라마"), (),
         ("여행", "풍경", "자유", "모험", "탁 트인", "이국")),
    Mood(("몽환", "새벽", "신비", "꿈같"),
         "dreamy, surreal, atmospheric, ethereal, night", ("판타지", "드라마", "로맨스"), (),
         ("몽환", "신비", "환상", "꿈", "몽롱")),
    Mood(("무서", "무섭", "공포", "소름", "오싹", "지리", "지릴", "지렸"),
         "scary, horror, creepy, terrifying", ("공포", "스릴러"), (),
         ("섬뜩", "공포", "오싹", "소름", "긴장"), ("유쾌", "귀여운", "포근")),
    Mood(("긴장", "스릴", "반전", "추리", "쫄깃", "쫄리", "조마조마"),
         "suspenseful, tense, twist ending, mystery", ("스릴러", "미스터리", "범죄"), (),
         ("긴장", "반전", "서스펜스", "소름", "미스터리", "치밀"), ("느긋", "잔잔")),
    Mood(("신나", "통쾌", "화끈", "액션"),
         "exciting, thrilling, action-packed, adrenaline", ("액션", "모험"), (),
         ("신나", "통쾌", "화끈", "짜릿", "박진감", "속도감"), ("잔잔", "느릿")),
]


# 화면에 "이렇게 이해했어요"로 보여줄 이름. 트리거는 어간("외로", "무서")이라 그대로 보이면 어색하다.
LABELS = {
    "잔잔": "잔잔함", "차분": "차분함", "조용": "고요함", "힐링": "힐링", "편안": "편안함", "포근": "포근함", "따뜻": "따뜻함",
    "비 오는": "비 오는 날", "비오는": "비 오는 날", "우울": "우울함", "쓸쓸": "쓸쓸함", "외로": "외로움", "외롭": "외로움", "센치": "센치함", "울적": "울적함",
    "혼자": "혼자", "감동": "감동", "뭉클": "뭉클함", "여운": "여운",
    "눈물": "눈물", "울고": "눈물", "울컥": "눈물", "슬픈": "슬픔", "펑펑": "눈물", "오열": "눈물",
    "웃긴": "웃음", "웃으": "웃음", "가벼운": "가벼움", "유쾌": "유쾌함", "재밌": "재미", "코믹": "코미디",
    "설레": "설렘", "로맨틱": "로맨스", "사랑": "사랑", "연애": "연애", "데이트": "데이트",
    "여행": "여행", "떠나고": "여행", "풍경": "풍경",
    "몽환": "몽환", "새벽": "새벽", "신비": "신비로움", "꿈같": "꿈",
    "무서": "공포", "무섭": "공포", "공포": "공포", "소름": "소름", "오싹": "오싹함", "지리": "공포", "지릴": "공포", "지렸": "공포",
    "긴장": "긴장감", "스릴": "스릴", "반전": "반전", "추리": "추리", "쫄깃": "긴장감", "쫄리": "긴장감", "조마조마": "긴장감",
    "신나": "신남", "통쾌": "통쾌함", "화끈": "화끈함", "액션": "액션",
}


@dataclass
class Interpretation:
    matched: list[str] = field(default_factory=list)
    expand: list[str] = field(default_factory=list)
    prefer: set[str] = field(default_factory=set)
    avoid: set[str] = field(default_factory=set)
    hints: set[str] = field(default_factory=set)
    conflicts: set[str] = field(default_factory=set)

    def query_text(self, q: str) -> str:
        return q if not self.expand else f"{q}\nMood: {', '.join(self.expand)}"


def interpret(q: str) -> Interpretation:
    it = Interpretation()
    for mood in MOODS:
        hit = next((t for t in mood.triggers if t in q), None)
        if hit:
            label = LABELS.get(hit, hit)
            if label not in it.matched:
                it.matched.append(label)
            if mood.expand:
                it.expand.append(mood.expand)
            it.prefer.update(mood.prefer)
            it.avoid.update(mood.avoid)
            it.hints.update(mood.hints)
            it.conflicts.update(mood.conflicts)
    it.avoid -= it.prefer  # "무서운데 잔잔한" 처럼 겹치면 원하는 쪽을 살린다
    it.conflicts -= it.hints
    return it


# 재정렬할 후보 수. 처음엔 유사도 상위 100편만 봤는데, 작은 임베딩 모델(e5-small)은
# 유사도 차이가 아주 작아서(1위 0.91 ~ 100위 0.89) 진짜 정답이 1000위 밖에 있곤 했다.
# 영화가 4,000편뿐이라 전부 재정렬해도 빠르다 (배포 색인 평가 Hit@10 0.64 -> 0.80).
POOL_SIZE = 5000
PREFER_BONUS = 0.05
AVOID_PENALTY = 0.15
TAG_BONUS = 0.03    # LLM 분위기 설명·태그에 검색어 분위기 단어가 하나 들어 있을 때마다
TAG_MAX_HITS = 2    # 최대 몇 개까지 더할지 ('먹먹한, 눈물나는' 처럼 여러 개 맞으면 더 위로)
TAG_PENALTY = 0.10  # 정반대 느낌일 때 (예: 감동을 찾는데 '냉소적인, 불안한')


def mood_text(movie: dict) -> str:
    """영화의 LLM 분위기 설명과 태그를 한 문자열로 (파이썬 색인과 브라우저 색인 모양이 달라서 둘 다 처리)."""
    return movie.get("mood", "") + " " + " ".join(movie.get("mood_tags", []))


def rerank(movies: list[dict], it: Interpretation) -> list[dict]:
    for m in movies:
        genres = set(m.get("genres", []))
        adj = 0.0
        if genres & it.prefer:
            adj += PREFER_BONUS
        if genres & it.avoid:
            adj -= AVOID_PENALTY
        text = mood_text(m)
        adj += TAG_BONUS * min(sum(h in text for h in it.hints), TAG_MAX_HITS)
        if any(c in text for c in it.conflicts):
            adj -= TAG_PENALTY
        m["similarity"] = m["score"]
        m["score"] = m["score"] + adj  # 반올림하지 않음: 브라우저(rank.ts)와 순위가 똑같아야 해서
    return sorted(movies, key=lambda m: m["score"], reverse=True)


def lexicon() -> dict:
    """브라우저 검색이 같은 규칙을 쓰도록 JSON 으로 내보낸다."""
    return {
        "moods": [{"triggers": list(m.triggers), "expand": m.expand,
                   "prefer": list(m.prefer), "avoid": list(m.avoid),
                   "hints": list(m.hints), "conflicts": list(m.conflicts),
                   "labels": {t: LABELS[t] for t in m.triggers if t in LABELS}} for m in MOODS],
        "prefer_bonus": PREFER_BONUS,
        "avoid_penalty": AVOID_PENALTY,
        "tag_bonus": TAG_BONUS,
        "tag_max_hits": TAG_MAX_HITS,
        "tag_penalty": TAG_PENALTY,
    }

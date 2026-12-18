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
    Mood(("웃긴", "웃으", "가벼운", "유쾌", "재밌", "코믹", "아무 생각 없이"),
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
    # 소재: 분위기가 아니라 '무슨 이야기인지'. 영어 표현을 덧붙여 임베딩이 소재를 잡게 한다
    Mood(("시간 여행", "시간여행", "타임머신", "과거로"), "time travel, time loop, past and future", (), (),
         ("시간 여행", "시간여행", "타임머신", "과거로", "미래로", "시간을 되돌", "같은 날", "타임 루프")),
    Mood(("좀비",), "zombie apocalypse, undead outbreak", ("공포",), (), ("좀비", "감염", "바이러스")),
    Mood(("재난", "쓰나미", "지진", "대피"), "disaster movie, catastrophe, survival", ("액션", "스릴러"), (),
         ("재난", "지진", "쓰나미", "해일", "폭풍", "화산", "대피", "침몰", "빙하", "종말")),
    Mood(("우주", "행성", "우주선"), "outer space, astronaut, spaceship, galaxy", ("SF",), (),
         ("우주", "행성", "우주선", "은하", "우주비행사")),
    Mood(("인공지능", "로봇", "AI"), "artificial intelligence, robot, android", (), (),
         ("인공지능", "로봇", "AI", "안드로이드", "기계")),
    Mood(("법정", "재판", "변호사"), "courtroom drama, trial, lawyer", (), (), ("법정", "재판", "변호사", "배심원", "검사")),
    Mood(("실화", "실제 이야기", "실존"), "based on a true story, biopic", (), (), ("실화", "실제", "실존")),
    Mood(("복수",), "revenge, vengeance", (), (), ("복수", "응징", "원수")),
    Mood(("사기", "사기꾼", "도둑", "털이", "강탈"), "con artist, heist, swindle, robbery", (), (),
         ("사기", "도둑", "강도", "털", "작전", "속이")),
    Mood(("생존", "고립", "조난", "무인도"), "survival, stranded, isolation", (), (),
         ("생존", "고립", "조난", "무인도", "살아남", "홀로 남")),
    Mood(("스포츠", "운동선수", "야구", "축구", "복싱", "농구"), "sports, athlete, competition, team", (), (),
         ("스포츠", "선수", "경기", "야구", "축구", "복싱", "농구", "레이싱", "코치", "시합")),
    Mood(("우정", "친구"), "friendship, buddies", (), (), ("우정", "친구")),
    Mood(("성장", "청춘", "사춘기"), "coming of age, youth, growing up", ("드라마",), (),
         ("성장", "청춘", "사춘기", "고등학생", "소년", "소녀", "십대")),
    Mood(("가족", "부모님", "엄마", "아빠", "부모"), "family, parents and children", ("가족", "드라마"), (),
         ("가족", "엄마", "아빠", "부모", "어머니", "아버지")),
    # 분위기 사전 2차: 개발셋에서 아무 단어도 못 알아들은 질문들의 표현
    Mood(("인생에 대해", "인생을", "삶에 대해", "생각하게", "생각해", "생각이 많", "철학", "사색"),
         "thought-provoking, philosophical, meaning of life, contemplative", ("드라마",), (),
         ("사색", "성찰", "생각", "인생", "철학", "여운")),
    Mood(("머리 쓰", "복잡", "두뇌", "퍼즐", "난해"),
         "mind-bending, complex plot, puzzle, nonlinear storytelling", ("SF", "미스터리", "스릴러"), (),
         ("복잡", "난해", "퍼즐", "두뇌", "치밀", "반전", "혼란")),
    Mood(("디스토피아", "미래 사회", "암울한 미래"),
         "dystopian future, totalitarian society, bleak future", ("SF",), (),
         ("디스토피아", "통제", "감시", "미래", "체제")),
    Mood(("헤어진", "이별", "전 연인", "옛사랑", "실연", "헤어지"),
         "breakup, lost love, heartbreak, bittersweet romance", ("로맨스", "드라마"), ("공포", "액션"),
         ("이별", "헤어", "아련", "그리움", "애틋", "씁쓸", "먹먹")),
    Mood(("지칠", "지친", "지쳤", "피곤", "소소", "일상"),
         "slice of life, everyday moments, gentle, comforting", ("드라마", "코미디"), CALM_AVOID,
         ("일상", "소소", "잔잔", "따뜻", "위로", "담백", "평온"), DARK),
    Mood(("웅장", "스케일", "대서사", "블록버스터"),
         "epic, grand scale, spectacular", (), (),
         ("웅장", "장엄", "스케일", "압도", "거대")),
    Mood(("참혹", "처절", "비참"),
         "brutal, harrowing, grim, devastating", ("전쟁", "드라마"), ("코미디", "가족"),
         ("참혹", "처절", "잔혹", "묵직", "무거", "비극")),
    Mood(("크리스마스", "연말", "산타"), "christmas, holiday season, winter", (), (), ("크리스마스", "산타", "성탄")),
]

# 장르 이름을 직접 말하면("뮤지컬", "애니메이션") 분위기에서 나온 장르 추측보다 그걸 우선한다.
# 예: "신나는 뮤지컬"의 '신나'는 액션을 떠올리게 하지만, 사용자가 원하는 건 뮤지컬이다.
GENRE_WORDS = {
    "애니": "애니메이션", "애니메이션": "애니메이션", "만화": "애니메이션",
    "코미디": "코미디", "웃기": "코미디", "개그": "코미디",
    "뮤지컬": "음악", "음악": "음악",
    "공포": "공포", "호러": "공포",
    "SF": "SF", "공상과학": "SF",
    "로맨스": "로맨스", "멜로": "로맨스", "연애": "로맨스",
    "액션": "액션", "범죄": "범죄", "스릴러": "스릴러", "전쟁": "전쟁", "판타지": "판타지",
    "미스터리": "미스터리", "추리": "미스터리", "다큐": "다큐멘터리", "서부": "서부", "사극": "역사", "역사": "역사",
}
GENRE_BONUS = 0.08
LEXICAL_W = 0.02  # 줄거리 키워드 매칭 점수(0~1)에 곱하는 값 (gyeol/lexical.py)

# "일본 영화", "한국 영화": 원제의 글자로 나라를 짐작한다 (가나 → 일본, 한글 → 한국)
COUNTRY_WORDS = {"일본": "ja", "한국": "ko"}
COUNTRY_BONUS = 0.10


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
    "시간 여행": "시간 여행", "시간여행": "시간 여행", "타임머신": "시간 여행", "과거로": "시간 여행",
    "좀비": "좀비", "재난": "재난", "쓰나미": "재난", "지진": "재난", "대피": "재난",
    "우주": "우주", "행성": "우주", "우주선": "우주", "인공지능": "인공지능", "로봇": "로봇", "AI": "인공지능",
    "법정": "법정", "재판": "법정", "변호사": "법정", "실화": "실화", "실제 이야기": "실화", "실존": "실화",
    "복수": "복수", "사기": "사기", "사기꾼": "사기", "도둑": "범죄 작전", "털이": "범죄 작전", "강탈": "범죄 작전",
    "생존": "생존", "고립": "생존", "조난": "생존", "무인도": "생존",
    "스포츠": "스포츠", "운동선수": "스포츠", "야구": "스포츠", "축구": "스포츠", "복싱": "스포츠", "농구": "스포츠",
    "우정": "우정", "친구": "우정", "성장": "성장", "청춘": "청춘", "사춘기": "성장", "가족": "가족",
    "크리스마스": "크리스마스", "연말": "연말", "산타": "크리스마스",
    "아무 생각 없이": "가벼움", "부모님": "가족", "엄마": "가족", "아빠": "가족", "부모": "가족",
    "인생에 대해": "인생", "인생을": "인생", "삶에 대해": "인생", "생각하게": "사색", "생각해": "사색", "생각이 많": "사색", "철학": "철학", "사색": "사색",
    "머리 쓰": "두뇌 싸움", "복잡": "복잡한 구성", "두뇌": "두뇌 싸움", "퍼즐": "퍼즐", "난해": "난해함",
    "디스토피아": "디스토피아", "미래 사회": "디스토피아", "암울한 미래": "디스토피아",
    "헤어진": "이별", "이별": "이별", "전 연인": "이별", "옛사랑": "이별", "실연": "이별", "헤어지": "이별",
    "지칠": "지친 날", "지친": "지친 날", "지쳤": "지친 날", "피곤": "지친 날", "소소": "소소함", "일상": "일상",
    "웅장": "웅장함", "스케일": "웅장함", "대서사": "대서사", "블록버스터": "블록버스터",
    "참혹": "참혹함", "처절": "처절함", "비참": "참혹함",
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
    genres: set[str] = field(default_factory=set)  # 검색어에 직접 나온 장르
    country: str | None = None

    def query_text(self, q: str) -> str:
        return q if not self.expand else f"{q}\nMood: {', '.join(self.expand)}"


def interpret(q: str) -> Interpretation:
    it = Interpretation()
    # 더 긴 트리거 안에 들어 있는 짧은 트리거는 무시한다 ("시간 여행"의 "여행"이 여행 분위기로 잡히지 않게)
    all_triggers = [t for m in MOODS for t in m.triggers if t in q]
    covered = {t for t in all_triggers if any(t != o and t in o for o in all_triggers)}
    for mood in MOODS:
        hit = next((t for t in mood.triggers if t in q and t not in covered), None)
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
    for word, genre in GENRE_WORDS.items():
        if word in q:
            it.genres.add(genre)
    it.country = next((c for w, c in COUNTRY_WORDS.items() if w in q), None)
    if it.genres:
        # 직접 말한 장르가 있으면 분위기에서 추측한 장르 가산점은 접고, 그 장르는 절대 감점하지 않는다
        it.prefer = set()
        it.avoid -= it.genres
    it.avoid -= it.prefer  # "무서운데 잔잔한" 처럼 겹치면 원하는 쪽을 살린다
    it.conflicts -= it.hints
    return it


def movie_country(movie: dict) -> str | None:
    t = movie.get("original_title", "")
    if any("\u3040" <= ch <= "\u30ff" for ch in t):
        return "ja"
    if any("가" <= ch <= "힣" for ch in t):
        return "ko"
    return None


POOL_SIZE = 5000
PREFER_BONUS = 0.05
AVOID_PENALTY = 0.15
TAG_BONUS = 0.03    # LLM 분위기 설명·태그에 검색어 분위기 단어가 하나 들어 있을 때마다
TAG_MAX_HITS = 2    # 최대 몇 개까지 더할지 ('먹먹한, 눈물나는' 처럼 여러 개 맞으면 더 위로)
TAG_PENALTY = 0.10  # 정반대 느낌일 때 (예: 감동을 찾는데 '냉소적인, 불안한')


def mood_text(movie: dict) -> str:
    """분위기·소재 단어를 찾을 글: LLM 분위기 설명 + 태그 + 줄거리.
    줄거리까지 보는 이유: '재난', '좀비' 같은 소재는 분위기 설명보다 줄거리에 나온다."""
    return f"{movie.get('mood', '')} {' '.join(movie.get('mood_tags', []))} {movie.get('overview', '')}"


def rerank(movies: list[dict], it: Interpretation) -> list[dict]:
    for m in movies:
        genres = set(m.get("genres", []))
        adj = 0.0
        if genres & it.prefer:
            adj += PREFER_BONUS
        if genres & it.avoid:
            adj -= AVOID_PENALTY
        if genres & it.genres:
            adj += GENRE_BONUS
        if it.country and movie_country(m) == it.country:
            adj += COUNTRY_BONUS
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
        "genre_words": GENRE_WORDS,
        "genre_bonus": GENRE_BONUS,
        "lexical_w": LEXICAL_W,
        "country_words": COUNTRY_WORDS,
        "country_bonus": COUNTRY_BONUS,
        "tag_penalty": TAG_PENALTY,
    }

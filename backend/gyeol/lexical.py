"""줄거리 키워드 매칭 (하이브리드 검색의 '단어' 쪽).

작은 임베딩 모델은 "재난", "좀비" 같은 구체적인 소재 단어를 잘 못 잡는다. 그래서 검색어의 단어가
영화 제목·줄거리·분위기 설명에 실제로 나오는지 따로 점수를 매겨 유사도에 조금 더한다.
한국어는 띄어쓰기·조사 때문에 단어가 정확히 일치하지 않는 경우가 많아, 글자 두 개씩(바이그램)도 본다.
frontend/lib/lexical.ts 와 같은 규칙이다.
"""
import math
import re
from collections import Counter

STOP = {"영화", "보는", "보기", "좋은", "이야기", "대한", "관한", "있는", "하는", "같이", "만드는",
        "생각", "나오는", "바탕", "필요한", "어울리는", "싶을", "싶은", "느낄", "넘치는"}
JOSA = re.compile(r"(으로|에서|에게|이랑|하고|처럼|보다|부터|까지|한테|은|는|이|가|을|를|의|에|도|만|랑|와|과)$")


def words(q: str) -> list[str]:
    out = []
    for w in re.findall(r"[가-힣A-Za-z0-9]+", q):
        if len(w) > 2:
            w = JOSA.sub("", w)
        if len(w) >= 2 and w not in STOP:
            out.append(w)
    return out


def bigrams(text: str) -> set[str]:
    return {text[i:i + 2] for i in range(len(text) - 1)}


def doc_text(m: dict) -> str:
    return f"{m['title']} {m.get('overview', '')} {m.get('mood', '')} {' '.join(m.get('mood_tags', []))}"


class Lexical:
    def __init__(self, movies: list[dict]):
        self.docs = [doc_text(m) for m in movies]
        self.grams = [bigrams(d) for d in self.docs]
        df = Counter(g for gs in self.grams for g in gs)
        n = len(movies)
        self.idf = {g: math.log((n + 1) / (c + 1)) for g, c in df.items()}
        self.max_idf = math.log(n + 1)

    def scores(self, q: str) -> list[float]:
        ws = words(q)
        out = [0.0] * len(self.docs)
        if not ws:
            return out
        for w in ws:
            gs = sorted(bigrams(w))
            idfs = [self.idf.get(g, self.max_idf) for g in gs]
            total = sum(idfs) or 1.0
            rarity = min(1.0, (total / len(gs)) / 3)  # 흔한 단어("사람")는 덜 친다
            for i, d in enumerate(self.docs):
                if w in d:
                    hit = 1.0
                else:
                    have = self.grams[i]
                    hit = 0.5 * sum(f for g, f in zip(gs, idfs) if g in have) / total
                out[i] += rarity * hit
        return [s / len(ws) for s in out]

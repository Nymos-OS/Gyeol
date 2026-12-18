"""파이썬 순위 규칙과 브라우저(rank.ts) 순위 규칙이 같은 결과를 내는지 확인하기 위한 정답 만들기.

모델 없이 돌도록 '질문 벡터' 대신 영화 벡터를 쓴다 (규칙을 비교하는 게 목적이라 충분하다).
config.json 이 mood.py 보다 오래됐어도 여기서 걸린다.

실행: python -m scripts.parity_dump > parity.json
      (frontend 에서) npx tsx scripts/parity.ts parity.json
"""
import json
import sys

import numpy as np

from gyeol.static_search import load_index, rank_sims

CASES = [
    ("펑펑 울고 싶을 때 보는 감동 영화", None, None),
    ("펑펑 울고 싶을 때 보는 감동 영화", None, 1999),
    ("비 오는 날 혼자 보기 좋은 잔잔한 영화", None, None),
    ("혼자 보기 무서운 공포 영화", 2015, None),
    ("친구들이랑 웃으면서 볼 가벼운 영화", 2000, 2014),
    ("소름 돋는 반전이 있는 영화", None, None),
    ("설레는 첫사랑 로맨스", None, None),
    ("아무 생각 없이 보는 화끈한 액션", None, None),
    ("우주 영화", None, None),
    ("기분 전환이 필요한 날 신나는 뮤지컬", None, None),  # 장르를 직접 말함
    ("잔잔한 일본 영화", None, None),  # 나라
    ("긴장감 넘치는 재난 영화", None, None),  # 소재 + 줄거리 키워드
    ("외딴 곳에 고립된 생존 이야기", None, None),
    ("헤어진 연인이 생각날 때 보는 영화", None, None),  # 분위기 사전 2차
    ("시간 여행 이야기", None, None),  # 긴 트리거가 짧은 트리거("여행")를 덮음
    ("그냥 아무거나", None, None),  # 아무 단어도 안 걸림
]


def main():
    _, movies, vectors = load_index()
    out = []
    for n, (q, year_from, year_to) in enumerate(CASES):
        seed = (n * 397) % len(movies)
        query = vectors[seed] / np.linalg.norm(vectors[seed])
        sims = (vectors @ query).astype(np.float32)
        res = rank_sims(sims, q, 10, year_from, year_to)
        out.append({"q": q, "seed": seed, "yearFrom": year_from, "yearTo": year_to,
                    "ids": [m["id"] for m in res], "scores": [round(m["score"], 6) for m in res]})
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

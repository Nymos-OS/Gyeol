"""TMDB 에서 영화를 모아 data/movies.jsonl 로 저장한다.

실행: python -m scripts.collect  (backend 폴더에서)
"""
import json

from cinemood.config import COLLECT_PAGES, DATA_DIR, MOVIES_PATH, TMDB_TOKEN
from cinemood.tmdb import TMDB


def main():
    api = TMDB(TMDB_TOKEN)
    DATA_DIR.mkdir(exist_ok=True)
    seen = set()
    if MOVIES_PATH.exists():  # 이어서 수집
        seen = {json.loads(l)["id"] for l in MOVIES_PATH.open(encoding="utf-8")}
    with MOVIES_PATH.open("a", encoding="utf-8") as f:
        for page in range(1, COLLECT_PAGES + 1):
            for mid in api.popular_ids(page):
                if mid in seen:
                    continue
                m = api.movie(mid)
                if not m["overview"]:
                    continue
                f.write(json.dumps(m, ensure_ascii=False) + "\n")
                seen.add(mid)
            print(f"page {page}/{COLLECT_PAGES}: 누적 {len(seen)}편")


if __name__ == "__main__":
    main()

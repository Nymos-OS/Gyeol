"""터미널에서 바로 검색해 보기: python -m scripts.search_cli "비 오는 날 잔잔한 영화" """
import sys

from cinemood.search import mood_search
from cinemood.store import collection

q = " ".join(sys.argv[1:]) or "비 오는 날 혼자 보기 좋은 잔잔한 영화"
res = mood_search(collection(), q, k=10)
print("해석:", res["interpreted"])
for m in res["results"]:
    print(f"{m['score']:.3f} (유사도 {m['similarity']:.3f})  {m['title']} ({m['year']})  {', '.join(m['genres'])}")

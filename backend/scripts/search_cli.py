"""터미널에서 바로 검색해 보기: python -m scripts.search_cli "비 오는 날 잔잔한 영화" """
import sys

from cinemood.embedder import embed_query
from cinemood.store import collection, search

q = " ".join(sys.argv[1:]) or "비 오는 날 혼자 보기 좋은 잔잔한 영화"
for m in search(collection(), embed_query(q), k=10):
    print(f"{m['score']:.3f}  {m['title']} ({m['year']})  {', '.join(m['genres'])}")

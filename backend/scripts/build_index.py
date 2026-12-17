"""data/movies.jsonl 을 임베딩해서 Chroma 에 넣는다.

실행: python -m scripts.build_index  (backend 폴더에서)
"""
import json

from cinemood.config import MOVIES_PATH
from cinemood.document import to_document
from cinemood.embedder import embed_passages
from cinemood.store import add_movies, collection


def main():
    movies = [json.loads(l) for l in MOVIES_PATH.open(encoding="utf-8")]
    docs = [to_document(m) for m in movies]
    vectors = embed_passages(docs)
    col = collection(reset=True)
    for i in range(0, len(movies), 500):
        add_movies(col, movies[i:i + 500], docs[i:i + 500], vectors[i:i + 500])
    print(f"{col.count()}편 색인 완료")


if __name__ == "__main__":
    main()

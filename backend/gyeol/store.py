"""Chroma 벡터 DB 래퍼. 나중에 pgvector 로 바꿀 때 이 파일만 고치면 된다."""
import json

from .config import CHROMA_DIR, COLLECTION


def collection(reset: bool = False):
    import chromadb  # 테스트에서는 필요 없도록 지연 import

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    if reset:
        try:
            client.delete_collection(COLLECTION)
        except Exception:
            pass
    return client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def add_movies(col, movies: list[dict], docs: list[str], vectors: list[list[float]]):
    col.add(
        ids=[str(m["id"]) for m in movies],
        documents=docs,
        embeddings=vectors,
        metadatas=[{"json": json.dumps(m, ensure_ascii=False), "year": int(m["year"] or 0)}
                   for m in movies],
    )


def search(col, vector: list[float], k: int = 12, where: dict | None = None) -> list[dict]:
    res = col.query(query_embeddings=[vector], n_results=k, where=where or None)
    out = []
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
        movie = json.loads(meta["json"])
        movie["score"] = round(1 - dist, 4)
        out.append(movie)
    return out

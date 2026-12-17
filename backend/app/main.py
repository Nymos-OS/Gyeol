"""검색 API. 실행: uvicorn app.main:app --reload  (backend 폴더에서)"""
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from cinemood.embedder import embed_query
from cinemood.store import collection, search

app = FastAPI(title="cinemood")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])

_col = collection()


@app.get("/health")
def health():
    return {"ok": True, "movies": _col.count()}


@app.get("/search")
def search_movies(
    q: str = Query(..., min_length=1, description="분위기를 설명하는 문장"),
    k: int = Query(12, ge=1, le=50),
    year_from: int | None = None,
    year_to: int | None = None,
):
    conds = []
    if year_from:
        conds.append({"year": {"$gte": year_from}})
    if year_to:
        conds.append({"year": {"$lte": year_to}})
    where = None if not conds else conds[0] if len(conds) == 1 else {"$and": conds}
    return {"query": q, "results": search(_col, embed_query(q), k=k, where=where)}

"""검색 API. 실행: uvicorn app.main:app --reload  (backend 폴더에서)"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from cinemood.present import present
from cinemood.search import mood_search
from cinemood.store import collection

app = FastAPI(title="cinemood", description="분위기를 문장으로 적으면 어울리는 영화를 찾아주는 API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])

_col = collection()


@app.get("/health")
def health():
    return {"ok": True, "movies": _col.count()}


@app.get("/search")
def search_movies(
    q: str = Query(..., min_length=1, max_length=200, description="분위기를 설명하는 문장"),
    k: int = Query(12, ge=1, le=50),
    year_from: int | None = Query(None, ge=1900, le=2100),
    year_to: int | None = Query(None, ge=1900, le=2100),
):
    if _col.count() == 0:
        raise HTTPException(503, "색인이 비어 있어요. scripts.collect 와 scripts.build_index 를 먼저 실행해 주세요.")
    conds = []
    if year_from:
        conds.append({"year": {"$gte": year_from}})
    if year_to:
        conds.append({"year": {"$lte": year_to}})
    where = None if not conds else conds[0] if len(conds) == 1 else {"$and": conds}
    res = mood_search(_col, q.strip(), k=k, where=where)
    res["results"] = [present(m) for m in res["results"]]
    return res

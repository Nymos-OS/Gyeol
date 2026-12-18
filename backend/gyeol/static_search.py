"""배포 사이트와 똑같은 방식으로 파이썬에서 검색한다.

- 영화 벡터: frontend/public/index/ (export_static 결과, int8)
- 질문 임베딩: 브라우저와 같은 ONNX 모델 (Xenova/multilingual-e5-small, q8)
- 순위: 이 패키지의 mood.interpret / mood.rerank + 평점·인지도 (config.json 의 가중치)

torch 없이 onnxruntime 만으로 돌아서 가볍고, 색인을 다시 만들지 않고 규칙만 바꿔 가며 평가할 수 있다.
"""
import json
import urllib.request
from functools import lru_cache

import numpy as np

from .config import DATA_DIR, STATIC_DIR
from .lexical import Lexical
from .mood import LEXICAL_W, POOL_SIZE, interpret, rerank

MODEL_DIR = DATA_DIR / "browser-model"
MODEL_FILES = {
    "model_quantized.onnx": "onnx/model_quantized.onnx",
    "tokenizer.json": "tokenizer.json",
}


def _download_model():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name, remote in MODEL_FILES.items():
        path = MODEL_DIR / name
        if not path.exists():
            print(f"{name} 내려받는 중...")
            url = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/{remote}"
            urllib.request.urlretrieve(url, path)


@lru_cache
def _model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    _download_model()
    tok = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
    if hasattr(tok, "compile"):  # tokenizers 1.x
        tok = tok.compile()
    sess = ort.InferenceSession(str(MODEL_DIR / "model_quantized.onnx"))
    return tok, sess


def embed_query(text: str) -> np.ndarray:
    tok, sess = _model()
    enc = tok.encode("query: " + text)
    ids = np.array([enc.ids], dtype=np.int64)
    mask = np.array([enc.attention_mask], dtype=np.int64)
    out = sess.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
    v = (out[0] * mask[0][:, None]).sum(0) / mask.sum()  # mean pooling
    return v / np.linalg.norm(v)


@lru_cache
def load_index():
    cfg = json.loads((STATIC_DIR / "config.json").read_text(encoding="utf-8"))
    movies = json.loads((STATIC_DIR / "movies.json").read_text(encoding="utf-8"))
    vectors = np.frombuffer((STATIC_DIR / "vectors.bin").read_bytes(), dtype=np.int8).reshape(len(movies), cfg["dim"])
    return cfg, movies, vectors.astype(np.float32) / 127


@lru_cache
def lexical() -> Lexical:
    return Lexical(load_index()[1])


def static_search(q: str, k: int = 10, year_from: int | None = None, year_to: int | None = None,
                  rating_w: float | None = None, pop_w: float | None = None, use_rules: bool = True) -> list[dict]:
    _, _, vectors = load_index()
    it = interpret(q)
    sims = vectors @ embed_query(it.query_text(q) if use_rules else q)
    return rank_sims(sims, q, k, year_from, year_to, rating_w, pop_w, use_rules)


def rank_sims(sims: np.ndarray, q: str, k: int = 10, year_from: int | None = None, year_to: int | None = None,
              rating_w: float | None = None, pop_w: float | None = None, use_rules: bool = True) -> list[dict]:
    """유사도가 주어졌을 때의 순위 매기기. frontend/lib/rank.ts 의 rank() 와 같은 규칙 (parity 테스트로 확인)."""
    cfg, movies, _ = load_index()
    rating_w = cfg["rating_w"] if rating_w is None else rating_w
    pop_w = cfg["pop_w"] if pop_w is None else pop_w
    it = interpret(q)
    if use_rules and LEXICAL_W:
        sims = sims + LEXICAL_W * np.array(lexical().scores(q), dtype=np.float64)
    years = np.array([int(m["year"] or 0) for m in movies])
    ok = np.ones(len(movies), bool)
    if year_from:
        ok &= years >= year_from
    if year_to:
        ok &= years <= year_to
    idx = [i for i in np.argsort(-sims, kind="stable") if ok[i]][: max(k, POOL_SIZE)]
    cands = [dict(movies[i], score=float(sims[i])) for i in idx]
    if not use_rules:
        return cands[:k]
    ranked = rerank(cands, it)
    for m in ranked:
        m["score"] += rating_w * ((m.get("vote_average") or 6.5) - 6.5) + pop_w * m.get("popularity", 0)
    return sorted(ranked, key=lambda m: m["score"], reverse=True)[:k]

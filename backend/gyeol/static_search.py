"""배포 사이트와 똑같은 방식으로 파이썬에서 검색한다.

- 영화 벡터: frontend/public/index/ (export_static 결과, int8)
- 질문 임베딩: 브라우저와 같은 ONNX 모델 (Xenova/multilingual-e5-small, q8)
- 순위: 이 패키지의 mood.interpret / mood.rerank + 평점·인지도 (config.json 의 가중치)

torch 없이 onnxruntime 만으로 돌아서 가볍고, 색인을 다시 만들지 않고 규칙만 바꿔 가며 평가할 수 있다.
"""
import json
import os
import shutil
import urllib.request
from pathlib import Path
from functools import lru_cache

import numpy as np

from .config import DATA_DIR, STATIC_DIR
from .lexical import Lexical
from .mood import LEXICAL_W, POOL_SIZE, interpret, rerank

MODEL_FILES = {
    "model_quantized.onnx": "onnx/model_quantized.onnx",
    "tokenizer.json": "tokenizer.json",
}


def _model_dir() -> Path:
    """config.json 의 model (Hugging Face 저장소)을 data/browser-model/<이름> 에 받아 둔다.
    GYEOL_MODEL_DIR 를 주면 올리기 전 로컬 모델(예: data/e5-gyeol-onnx)로 평가할 수 있다."""
    if os.getenv("GYEOL_MODEL_DIR"):
        return Path(os.environ["GYEOL_MODEL_DIR"])
    cfg = json.loads((STATIC_DIR / "config.json").read_text(encoding="utf-8"))
    repo = cfg["model"]
    d = DATA_DIR / "browser-model" / repo.replace("/", "__")
    d.mkdir(parents=True, exist_ok=True)
    if cfg.get("model_parts"):  # 사이트에 조각으로 올린 자체 학습 모델 (frontend/public/models/<이름>)
        src = STATIC_DIR.parent / "models" / repo
        onnx = d / "model_quantized.onnx"
        if not onnx.exists():
            onnx.write_bytes(b"".join((src / "onnx" / f"model_quantized.onnx.part{i}").read_bytes()
                                      for i in range(cfg["model_parts"])))
        shutil.copy(src / "tokenizer.json", d / "tokenizer.json")
        return d
    for name, remote in MODEL_FILES.items():
        path = d / name
        if not path.exists():
            print(f"{repo} {name} 내려받는 중...")
            urllib.request.urlretrieve(f"https://huggingface.co/{repo}/resolve/main/{remote}", path)
    return d


@lru_cache
def _model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    d = _model_dir()
    tok = Tokenizer.from_file(str(d / "tokenizer.json"))
    if hasattr(tok, "compile"):  # tokenizers 1.x
        tok = tok.compile()
    onnx = d / "model_quantized.onnx"
    sess = ort.InferenceSession(str(onnx if onnx.exists() else d / "onnx" / "model_quantized.onnx"))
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
    cfg, _, vectors = load_index()
    it = interpret(q)
    expand = use_rules and cfg.get("expand_query", True)
    sims = vectors @ embed_query(it.query_text(q) if expand else q)
    return rank_sims(sims, q, k, year_from, year_to, rating_w, pop_w, use_rules)


def rank_sims(sims: np.ndarray, q: str, k: int = 10, year_from: int | None = None, year_to: int | None = None,
              rating_w: float | None = None, pop_w: float | None = None, use_rules: bool = True) -> list[dict]:
    """유사도가 주어졌을 때의 순위 매기기. frontend/lib/rank.ts 의 rank() 와 같은 규칙 (parity 테스트로 확인)."""
    cfg, movies, _ = load_index()
    rating_w = cfg["rating_w"] if rating_w is None else rating_w
    pop_w = cfg["pop_w"] if pop_w is None else pop_w
    it = interpret(q)
    if use_rules and cfg.get("sim_std"):
        # 파인튜닝한 모델은 유사도가 넓게 퍼져서(표준편차 ~0.09) 규칙 가산점이 묻힌다.
        # 질문마다 표준화해서 규칙을 맞춘 원래 모델의 분포 폭(sim_std)으로 맞춘다.
        sims = (sims - sims.mean()) / (sims.std() or 1.0) * cfg["sim_std"]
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

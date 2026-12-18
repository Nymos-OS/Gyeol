"""브라우저 검색용 정적 색인을 frontend/public/index/ 에 내보낸다.

서버 없이 방문자 브라우저에서 질문을 임베딩하고 검색하려면 세 가지가 필요하다.
  - movies.json : 화면에 보여줄 영화 정보 + 인지도
  - vectors.bin : 영화 벡터 (int8 로 양자화, 384차원 × 편수)
  - config.json : 분위기 사전, 재정렬 가중치, 브라우저 모델 이름

먼저 e5-small 로 색인을 만들어야 한다 (PowerShell, backend 폴더):
  $env:EMBED_MODEL="intfloat/multilingual-e5-small"
  python -m scripts.build_index
  python -m scripts.export_static
"""
import json

import numpy as np

from gyeol.config import BROWSER_MODEL, EMBED_MODEL, POP_W, RATING_W, STATIC_DIR
from gyeol.mood import POOL_SIZE, lexicon
from gyeol.present import present
from gyeol.prior import popularity
from gyeol.store import collection


def main():
    if "multilingual-e5-small" not in EMBED_MODEL:
        raise SystemExit(
            "브라우저에서는 e5-small 만 돌릴 수 있어요. 먼저 PowerShell 에서\n"
            '  $env:EMBED_MODEL="intfloat/multilingual-e5-small"\n'
            "를 실행하고, 같은 창에서 build_index 와 export_static 을 실행해 주세요."
        )
    col = collection()
    data = col.get(include=["embeddings", "metadatas"])
    if not data["ids"]:
        raise SystemExit("e5-small 색인이 비어 있어요. python -m scripts.build_index 를 먼저 실행해 주세요.")

    pop = popularity()
    movies, vectors = [], []
    for meta, vec in zip(data["metadatas"], data["embeddings"]):
        m = json.loads(meta["json"])
        item = present(m)
        item.pop("score", None)
        item.pop("similarity", None)
        item["popularity"] = round(pop.get(m["id"], 0.0), 4)
        movies.append(item)
        vectors.append(vec)

    v = np.asarray(vectors, dtype=np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True)  # 이미 정규화돼 있지만 확실히
    q = np.clip(np.round(v * 127), -127, 127).astype(np.int8)

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    (STATIC_DIR / "movies.json").write_text(json.dumps(movies, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (STATIC_DIR / "vectors.bin").write_bytes(q.tobytes())
    config = {
        "model": BROWSER_MODEL,
        "dim": int(v.shape[1]),
        "count": len(movies),
        "rating_w": RATING_W,
        "pop_w": POP_W,
        "pool": POOL_SIZE,
        **lexicon(),
    }
    (STATIC_DIR / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
    size = sum(f.stat().st_size for f in STATIC_DIR.iterdir()) / 1e6
    print(f"{len(movies)}편, {v.shape[1]}차원 → {STATIC_DIR} ({size:.1f}MB)")


def refresh_config():
    """분위기 규칙만 바꿨을 때: 영화·벡터는 그대로 두고 config.json 의 규칙만 갱신 (Chroma 필요 없음)."""
    path = STATIC_DIR / "config.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    keep = {k: old[k] for k in ("model", "dim", "count", "rating_w", "pop_w", "sim_std", "expand_query") if k in old}
    config = {**keep, "pool": POOL_SIZE, **lexicon()}
    path.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{path} 규칙 갱신 (가중치 rating_w={keep['rating_w']}, pop_w={keep['pop_w']} 유지)")


if __name__ == "__main__":
    import sys
    refresh_config() if "--rules-only" in sys.argv else main()

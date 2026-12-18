"""탐색 기능용 데이터를 만든다: 분위기 축(밝음·긴장감)과 영화 분위기 지도 좌표.

이미 내보낸 브라우저 색인(frontend/public/index 의 movies.json, vectors.bin)만 읽기 때문에
Chroma 나 TMDB 없이 돌아간다. export_static 을 다시 돌린 뒤에는 이것도 다시 돌린다.

실행: pip install umap-learn
      python -m scripts.export_extras   (backend 폴더에서)
결과: frontend/public/index/extras.json
"""
import json

import numpy as np

from gyeol.static_search import load_index
from gyeol.config import STATIC_DIR

# 분위기 태그로 양쪽 끝을 정하고, 그 차이 방향으로 모든 영화 벡터를 투영한다.
# 태그만 쓰면 5개뿐이라 거칠고, 벡터만 쓰면 해석이 어려워서 반반 섞는다.
AXES = {
    "bright": (("밝", "경쾌", "유쾌", "발랄", "흥겨", "화사", "희망", "신나", "코믹", "장난"),
               ("어두", "무거", "우울", "섬뜩", "잔혹", "씁쓸", "먹먹", "불안", "냉소", "절망", "비극", "음울")),
    "tense": (("긴장", "강렬", "박진", "숨 가", "속도", "짜릿", "스릴", "긴박", "폭발", "아찔"),
              ("잔잔", "차분", "느긋", "고요", "포근", "평온", "느린", "느릿", "서정", "나른")),
}


def z(a: np.ndarray) -> np.ndarray:
    return (a - a.mean()) / a.std()


def axis(movies: list[dict], vectors: np.ndarray, pos: tuple, neg: tuple) -> np.ndarray:
    def tag_score(m):
        tags = m.get("mood_tags", [])[:5]  # 앞 5개가 분위기, 뒤는 상황 태그
        return sum(any(p in t for p in pos) for t in tags) - sum(any(n in t for n in neg) for t in tags)

    ts = np.array([tag_score(m) for m in movies], dtype=float)
    direction = vectors[ts > 0].mean(0) - vectors[ts < 0].mean(0)
    return np.clip((0.5 * z(vectors @ direction) + 0.5 * z(ts)) / 2.5, -1, 1)  # 대부분 -1~1 안에


def main():
    import umap

    _, movies, vectors = load_index()
    vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    axes = {name: axis(movies, vectors, *rules) for name, rules in AXES.items()}

    xy = umap.UMAP(n_neighbors=30, min_dist=0.25, metric="cosine", random_state=42).fit_transform(vectors)
    xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0))  # 0~1

    out = {
        "axes": {k: [round(float(v), 3) for v in a] for k, a in axes.items()},
        "map": [[round(float(x), 4), round(float(y), 4)] for x, y in xy],
    }
    path = STATIC_DIR / "extras.json"
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"{len(movies)}편 → {path} ({path.stat().st_size / 1e3:.0f}KB)")


if __name__ == "__main__":
    main()

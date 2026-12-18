"""배포된 브라우저 검색(frontend/public/index)을 그대로 평가한다.

색인을 다시 만들지 않고 분위기 규칙(gyeol/mood.py)만 바꿔 가며 점수를 볼 수 있다.
질문 임베딩은 브라우저와 같은 ONNX 모델을 쓴다 (처음 한 번 약 120MB 내려받음).

실행: pip install onnxruntime tokenizers
      python -m scripts.evaluate_static            (backend 폴더에서)
      python -m scripts.evaluate_static --details  (질문별 상위 결과)
"""
import argparse
import json

from gyeol.config import ROOT
from gyeol.metrics import mean, norm, score_query
from gyeol.static_search import load_index, static_search

K = 10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--details", action="store_true")
    ap.add_argument("--raw", action="store_true", help="분위기 규칙 없이 벡터 유사도만")
    ap.add_argument("--set", choices=["dev", "test"], default="dev",
                    help="dev: 규칙을 고칠 때 보는 질문 / test: 고칠 때 보지 않는 처음 보는 질문 (과적합 확인용)")
    args = ap.parse_args()

    name = "queries.json" if args.set == "dev" else "queries_test.json"
    queries = json.loads((ROOT / "eval" / name).read_text(encoding="utf-8"))
    _, movies, _ = load_index()
    titles = {norm(t) for m in movies for t in (m["title"], m["original_title"])}
    rows, rel_rows = [], []
    for item in queries:
        relevant = {norm(t) for t in item["relevant"]} & titles
        res = static_search(item["q"], K, use_rules=not args.raw)
        s = score_query(res, relevant, set(item["genres"]), set(item["forbid"]), K)
        rows.append(s)
        if relevant:
            rel_rows.append(s)
        if args.details:
            mark = lambda m: "✓" if norm(m["title"]) in relevant or norm(m["original_title"]) in relevant else " "
            print(f"\n{item['q']}  (recall {s['recall']:.2f})")
            print("  " + ", ".join(mark(m) + m["title"] for m in res))
    rel, gen = mean(rel_rows), mean(rows)
    print(f"\nHit {rel['hit']:.3f}  Recall {rel['recall']:.3f}  MRR {rel['mrr']:.3f}  "
          f"장르 {gen['genre_prec']:.3f}  금지 {gen['violation']:.3f}")


if __name__ == "__main__":
    main()

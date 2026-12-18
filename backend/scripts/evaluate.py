"""평가셋으로 검색 방식별 점수를 매긴다. 색인을 다시 만들 필요 없음.

실행: python -m scripts.evaluate           (backend 폴더에서)
      python -m scripts.evaluate --details  (질문별 상위 결과까지 출력)
결과: eval/results.md 에 표로 저장
"""
import argparse
import json
from datetime import date

from cinemood.config import EMBED_MODEL, MOVIES_PATH, ROOT
from cinemood.metrics import mean, norm, score_query
from cinemood.search import MODES, mood_search
from cinemood.store import collection

K = 10
LABELS = {
    "hit": "Hit@10", "recall": "Recall@10", "mrr": "MRR@10",
    "genre_prec": "장르 일치율", "violation": "금지 장르 비율 (낮을수록 좋음)",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--details", action="store_true")
    args = ap.parse_args()

    queries = json.loads((ROOT / "eval" / "queries.json").read_text(encoding="utf-8"))
    titles = set()
    n_movies = 0
    for line in MOVIES_PATH.open(encoding="utf-8"):
        m = json.loads(line)
        titles.update({norm(m["title"]), norm(m["original_title"])})
        n_movies += 1

    # 데이터에 없는 정답은 찾을 수 없으니 분모에서 뺀다
    missing = []
    for item in queries:
        present = {norm(t) for t in item["relevant"]} & titles
        missing += [t for t in item["relevant"] if norm(t) not in titles]
        item["_relevant"] = present
    usable = [q for q in queries if q["_relevant"]]

    col = collection()
    summary = {}
    per_query = {}
    for mode in MODES:
        rows = []
        for item in queries:
            res = mood_search(col, item["q"], k=K, mode=mode)["results"]
            s = score_query(res, item["_relevant"], set(item["genres"]), set(item["forbid"]), K)
            rows.append(s)
            per_query.setdefault(item["q"], {})[mode] = (s, [m["title"] for m in res])
        # 정답 기반 지표는 정답이 데이터에 있는 질문만, 장르 지표는 전체 질문으로 평균
        rel = mean([r for r, it in zip(rows, queries) if it["_relevant"]])
        gen = mean(rows)
        summary[mode] = {**{k: rel[k] for k in ("hit", "recall", "mrr")},
                         **{k: gen[k] for k in ("genre_prec", "violation")}}
        print(f"{mode:9s} " + "  ".join(f"{LABELS[k].split(' ')[0]} {v:.3f}" for k, v in summary[mode].items()))

    lines = [
        f"# 평가 결과 ({date.today()})", "",
        f"- 모델: `{EMBED_MODEL}`, 영화 {n_movies}편, 질문 {len(queries)}개 "
        f"(정답이 데이터에 있는 질문 {len(usable)}개)", "",
        "| 지표 | " + " | ".join(MODES) + " |",
        "|---|" + "---|" * len(MODES),
    ]
    for key, label in LABELS.items():
        lines.append(f"| {label} | " + " | ".join(f"{summary[m][key]:.3f}" for m in MODES) + " |")
    lines += ["", "## 질문별 Recall@10", "", "| 질문 | " + " | ".join(MODES) + " |", "|---|" + "---|" * len(MODES)]
    for q, by_mode in per_query.items():
        lines.append(f"| {q} | " + " | ".join(f"{by_mode[m][0]['recall']:.2f}" for m in MODES) + " |")
    if missing:
        lines += ["", "## 데이터에 없어서 제외된 정답", "", ", ".join(sorted(set(missing)))]
    if args.details:
        lines += ["", "## 질문별 상위 결과 (mood)", ""]
        for q, by_mode in per_query.items():
            lines.append(f"- **{q}**: " + ", ".join(by_mode["mood"][1]))

    out = ROOT / "eval" / "results.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{out} 에 저장했어요. 데이터에 없는 정답 {len(set(missing))}개는 제외했어요.")


if __name__ == "__main__":
    main()

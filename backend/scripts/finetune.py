"""검색 모델(multilingual-e5-small)을 영화별로 만든 검색어(train/queries.jsonl)로 더 학습시킨다.

(검색어, 그 영화 설명) 쌍을 MultipleNegativesRankingLoss 로 (메모리를 아끼려고 Cached 버전) 학습한다. 한 배치 안의 다른 영화들이 오답 역할을 해서
"이 검색어는 이 영화에 가깝고 나머지와는 멀어야 한다"를 배운다. 학습 중에는 개발셋(eval/queries.json)만 보고,
시험셋은 마지막에 한 번만 잰다.

실행 (backend 폴더에서, torch 와 sentence-transformers 필요):
  python -m scripts.finetune --eval-only            # 학습 전 기준 점수
  python -m scripts.finetune --epochs 1             # 학습 → data/e5-gyeol 에 저장하고 개발셋 점수 출력
"""
import argparse
import json
import random

import numpy as np

from gyeol import mood
from gyeol.config import DATA_DIR, ROOT, STATIC_DIR
from gyeol.metrics import mean, norm, score_query
from gyeol.static_search import rank_sims

BASE = "intfloat/multilingual-e5-small"
OUT_DIR = DATA_DIR / "e5-gyeol"
MAX_LEN = 256
TRAIN_LEN = 128  # CPU 학습 시간을 줄이려고 학습 때는 앞부분(제목·장르·분위기 설명)만 본다


def passage(m: dict) -> str:
    """정적 색인에 있는 필드만으로 영화 설명을 만든다 (브라우저 색인을 이 문장으로 다시 만든다)."""
    parts = [f"{m['title']} ({m.get('year', '')})"]
    if m.get("genres"):
        parts.append("장르: " + ", ".join(m["genres"]))
    if m.get("mood"):
        parts.append(m["mood"])
    if m.get("mood_tags"):
        parts.append("태그: " + ", ".join(m["mood_tags"]))
    if m.get("overview"):
        parts.append(m["overview"])
    return "passage: " + "\n".join(parts)


def load_movies() -> list[dict]:
    return json.loads((STATIC_DIR / "movies.json").read_text(encoding="utf-8"))


def embed_movies(model, movies: list[dict]) -> np.ndarray:
    return model.encode([passage(m) for m in movies], normalize_embeddings=True, batch_size=32,
                        show_progress_bar=True, convert_to_numpy=True)


def evaluate(model, movies: list[dict], vectors: np.ndarray, which: str = "dev", expand: bool = True) -> dict:
    """evaluate_static 과 같은 지표. 규칙 재정렬(rank_sims)까지 거친 최종 순위로 잰다."""
    name = "queries.json" if which == "dev" else "queries_test.json"
    queries = json.loads((ROOT / "eval" / name).read_text(encoding="utf-8"))
    titles = {norm(t) for m in movies for t in (m["title"], m["original_title"])}
    texts = [mood.interpret(q["q"]).query_text(q["q"]) if expand else q["q"] for q in queries]
    qv = model.encode(["query: " + t for t in texts], normalize_embeddings=True, convert_to_numpy=True)
    rows, rel_rows = [], []
    for item, v in zip(queries, qv):
        res = rank_sims((vectors @ v).astype(np.float32), item["q"], 10)
        rel = {norm(t) for t in item["relevant"]} & titles
        s = score_query(res, rel, set(item["genres"]), set(item["forbid"]))
        rows.append(s)
        if rel:
            rel_rows.append(s)
    a, g = mean(rel_rows), mean(rows)
    return {"hit": round(a["hit"], 3), "recall": round(a["recall"], 3), "mrr": round(a["mrr"], 3),
            "forbid": round(g["violation"], 3)}


def train_pairs(movies: list[dict]) -> list[tuple[str, str]]:
    by_id = {m["id"]: m for m in movies}
    pairs = []
    for line in (ROOT / "train" / "queries.jsonl").open(encoding="utf-8"):
        row = json.loads(line)
        m = by_id.get(row["id"])
        if m:
            pairs += [("query: " + q, passage(m)) for q in row["queries"]]
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-only", action="store_true")
    ap.add_argument("--model", default=BASE, help="평가만 할 때 쓸 모델 경로")
    ap.add_argument("--epochs", type=float, default=1)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    from sentence_transformers import SentenceTransformer
    from sentence_transformers.sentence_transformer import losses
    from sentence_transformers.training_args import BatchSamplers, SentenceTransformerTrainingArguments
    from sentence_transformers.trainer import SentenceTransformerTrainer
    from datasets import Dataset

    random.seed(args.seed)
    movies = load_movies()
    model = SentenceTransformer(args.model if args.eval_only else BASE)
    model.max_seq_length = MAX_LEN

    if not args.eval_only:
        pairs = train_pairs(movies)
        random.shuffle(pairs)
        print(f"학습 쌍 {len(pairs):,}개")
        ds = Dataset.from_dict({"anchor": [a for a, _ in pairs], "positive": [p for _, p in pairs]})
        targs = SentenceTransformerTrainingArguments(
            output_dir=str(DATA_DIR / "e5-gyeol-ckpt"), num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch, learning_rate=args.lr, warmup_ratio=0.1,
            batch_sampler=BatchSamplers.NO_DUPLICATES,  # 같은 영화 설명이 한 배치에 두 번 들어가 오답 취급되지 않게
            save_strategy="no", logging_steps=20, report_to=[], seed=args.seed,
        )
        trainer = SentenceTransformerTrainer(model=model, args=targs, train_dataset=ds,
                                             loss=losses.CachedMultipleNegativesRankingLoss(model, mini_batch_size=16))
        model.max_seq_length = TRAIN_LEN
        trainer.train()
        model.max_seq_length = MAX_LEN
        model.save(str(OUT_DIR))
        print(f"저장: {OUT_DIR}")

    vectors = embed_movies(model, movies)
    for expand in (True, False):
        print("영어 분위기 확장" if expand else "검색어 그대로", evaluate(model, movies, vectors, "dev", expand))


if __name__ == "__main__":
    main()

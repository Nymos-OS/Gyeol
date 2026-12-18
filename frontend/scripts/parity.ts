/**
 * 파이썬(backend/gyeol)과 브라우저(lib/rank.ts)의 순위가 같은지 확인한다.
 * 정답: python -m scripts.parity_dump > parity.json  (backend 폴더)
 * 실행: npx tsx scripts/parity.ts ../backend/parity.json
 */
import { readFileSync } from "fs";

import { Lexical } from "../lib/lexical";
import { interpret, movieVector, rank, similarities, type IndexConfig } from "../lib/rank";

type Case = { q: string; seed: number; yearFrom: number | null; yearTo: number | null; ids: number[]; scores: number[] };

const cfg: IndexConfig = JSON.parse(readFileSync("public/index/config.json", "utf8"));
const movies = JSON.parse(readFileSync("public/index/movies.json", "utf8"));
const vectors = new Int8Array(readFileSync("public/index/vectors.bin").buffer.slice(0));
const cases: Case[] = JSON.parse(readFileSync(process.argv[2], "utf8"));

const lexical = new Lexical(movies);
let failed = 0;
for (const c of cases) {
  const sims = similarities(movieVector(vectors, cfg.dim, c.seed), vectors, cfg.dim);
  const it = interpret(c.q, cfg.moods, cfg);
  const res = rank(sims, movies, it, cfg, { k: 10, yearFrom: c.yearFrom ?? undefined, yearTo: c.yearTo ?? undefined }, null, lexical.scores(c.q));
  const ids = res.map((m) => m.id);
  // 점수 차이가 아주 작은(부동소수점 오차 수준) 자리바꿈은 허용
  const same = ids.every((id, i) => id === c.ids[i] || Math.abs(res[i].score - c.scores[i]) < 1e-4);
  console.log(`${same ? "OK  " : "FAIL"} ${c.q}${c.yearTo ? ` (~${c.yearTo})` : ""}${c.yearFrom ? ` (${c.yearFrom}~)` : ""}`);
  if (!same) {
    failed++;
    console.log("  python :", c.ids.join(", "));
    console.log("  browser:", ids.join(", "));
  }
}
if (failed) {
  console.error(`\n${failed}개 질문에서 순위가 달라요. mood.py 를 고쳤다면 python -m scripts.export_static --rules-only 를 돌렸는지 확인하세요.`);
  process.exit(1);
}
console.log(`\n${cases.length}개 질문 모두 파이썬과 브라우저 순위가 같아요.`);

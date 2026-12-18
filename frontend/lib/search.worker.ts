/// <reference lib="webworker" />
/**
 * 브라우저 안에서 질문을 임베딩하고 검색한다. 무거운 계산이라 화면이 멈추지 않게 Web Worker 에서 돈다.
 * 처음 한 번 모델(약 120MB)과 색인을 내려받고, 이후에는 브라우저 캐시를 쓴다.
 */
import { env, pipeline, type FeatureExtractionPipeline } from "@huggingface/transformers";

import { Lexical } from "./lexical";
import { interpret, queryText, rank, similar, similarities, type Extras, type IndexConfig } from "./rank";
import type { MapPoint, Movie, SearchOptions } from "./types";

env.allowLocalModels = false;

type Index = { cfg: IndexConfig; movies: Omit<Movie, "score">[]; vectors: Int8Array; extras: Extras | null; lexical: Lexical };

let ready: Promise<{ extractor: FeatureExtractionPipeline; index: Index }> | null = null;

function post(msg: unknown) {
  (self as unknown as DedicatedWorkerGlobalScope).postMessage(msg);
}

async function loadIndex(base: string): Promise<Index> {
  const [cfg, movies, buf, extras] = await Promise.all([
    fetch(`${base}/index/config.json`).then((r) => r.json()),
    fetch(`${base}/index/movies.json`).then((r) => r.json()),
    fetch(`${base}/index/vectors.bin`).then((r) => r.arrayBuffer()),
    // 슬라이더·지도용. 없으면 그 기능만 빠진다
    fetch(`${base}/index/extras.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null),
  ]);
  return { cfg, movies, vectors: new Int8Array(buf), extras, lexical: new Lexical(movies) };
}

function init(base: string) {
  ready ??= (async () => {
    const index = await loadIndex(base);
    const extractor = (await pipeline("feature-extraction", index.cfg.model, {
      dtype: "q8",
      progress_callback: (p: { status: string; progress?: number; file?: string }) => {
        if (p.status === "progress" && p.file?.endsWith(".onnx")) post({ type: "progress", progress: p.progress ?? 0 });
      },
    })) as FeatureExtractionPipeline;
    post({ type: "ready", count: index.cfg.count, extras: !!index.extras });
    return { extractor, index };
  })();
  return ready;
}

type Request = {
  type: "init" | "search" | "similar" | "lookup" | "map" | "movie";
  id: number;
  base: string;
  q?: string;
  ids?: number[];
  opts?: SearchOptions;
};

const norm = (t: string) => t.replace(/[\s:·,.!?'"-]/g, "").toLowerCase();

function handle(req: Request, extractor: FeatureExtractionPipeline, index: Index) {
  const { movies, vectors, cfg, extras } = index;
  const opts: SearchOptions = req.opts ?? { k: 12 };
  if (req.type === "similar") {
    // 영화 id → 색인 번호
    const seeds = (req.ids ?? []).map((id) => movies.findIndex((m) => m.id === id)).filter((i) => i >= 0);
    if (!seeds.length) throw new Error("영화를 찾지 못했어요");
    const results = similar(seeds, movies, vectors, cfg.dim, opts, extras);
    const names = seeds.map((i) => ({ id: movies[i].id, title: movies[i].title }));
    return {
      query: names.map((n) => n.title).join(" + "),
      interpreted: { matched: [], prefer: [], avoid: [] },
      results,
      kind: seeds.length > 1 ? "blend" : "similar",
      seeds: names,
    };
  }
  if (req.type === "lookup") {
    // 제목 자동완성: 앞부분이 맞는 걸 먼저, 그다음 포함, 인지도 순
    const q = norm(req.q ?? "");
    if (!q) return [];
    return movies
      .map((m) => {
        const t = norm(m.title);
        const o = norm(m.original_title ?? "");
        const rank = t.startsWith(q) || o.startsWith(q) ? 2 : t.includes(q) || o.includes(q) ? 1 : 0;
        return { m, rank };
      })
      .filter((x) => x.rank > 0)
      .sort((a, b) => b.rank - a.rank || (b.m.popularity ?? 0) - (a.m.popularity ?? 0))
      .slice(0, 8)
      .map(({ m }) => ({ id: m.id, title: m.title, year: m.year, poster_path: m.poster_path }));
  }
  if (req.type === "movie") {
    const m = movies.find((x) => x.id === req.ids?.[0]);
    return m ? { ...m, score: 0 } : null;
  }
  if (req.type === "map") {
    if (!extras) return [];
    return movies.map<MapPoint>((m, i) => ({
      id: m.id, title: m.title, year: m.year, x: extras.map[i][0], y: extras.map[i][1], bright: extras.axes.bright[i],
    }));
  }
  return null;
}

self.onmessage = async (e: MessageEvent) => {
  const req = e.data as Request;
  try {
    const { extractor, index } = await init(req.base);
    if (req.type === "init") return;
    if (req.type === "search") {
      const q = req.q ?? "";
      const it = interpret(q, index.cfg.moods, index.cfg);
      const out = await extractor(`query: ${index.cfg.expand_query === false ? q : queryText(q, it)}`, { pooling: "mean", normalize: true });
      const sims = similarities(out.data as Float32Array, index.vectors, index.cfg.dim);
      const lex = index.lexical.scores(q);
      const results = rank(sims, index.movies, it, index.cfg, req.opts ?? { k: 12 }, index.extras, lex);
      // 직접 말한 장르는 사용자가 쓴 단어 그대로 ("뮤지컬"), 긴 단어 우선으로 겹치는 건 하나만
      const genreWords = Object.keys(index.cfg.genre_words ?? {}).filter((w) => q.includes(w)).sort((a, b) => b.length - a.length);
      const said = genreWords.filter((w, i) => !genreWords.slice(0, i).some((x) => x.includes(w)));
      const matched = [...it.matched, ...said.filter((w) => !it.matched.includes(w))];
      if (it.country) matched.push(it.country === "ja" ? "일본 영화" : "한국 영화");
      post({ type: "result", id: req.id, data: { query: q, kind: "search", interpreted: { matched, prefer: it.prefer, avoid: it.avoid }, results } });
      return;
    }
    post({ type: "result", id: req.id, data: handle(req, extractor, index) });
  } catch (err) {
    if (req.type === "init" || req.type === "search") ready = null; // 다음 시도에서 다시 불러온다
    post({ type: "error", id: req.id, message: (err as Error).message });
  }
};

/// <reference lib="webworker" />
/**
 * 브라우저 안에서 질문을 임베딩하고 검색한다. 무거운 계산이라 화면이 멈추지 않게 Web Worker 에서 돈다.
 * 처음 한 번 모델(약 120MB)과 색인을 내려받고, 이후에는 브라우저 캐시를 쓴다.
 */
import { env, pipeline, type FeatureExtractionPipeline } from "@huggingface/transformers";

import { interpret, queryText, rank, similarities, type IndexConfig } from "./rank";
import type { Movie, SearchOptions } from "./types";

env.allowLocalModels = false;

type Index = { cfg: IndexConfig; movies: Omit<Movie, "score">[]; vectors: Int8Array };

let ready: Promise<{ extractor: FeatureExtractionPipeline; index: Index }> | null = null;

function post(msg: unknown) {
  (self as unknown as DedicatedWorkerGlobalScope).postMessage(msg);
}

async function loadIndex(base: string): Promise<Index> {
  const [cfg, movies, buf] = await Promise.all([
    fetch(`${base}/index/config.json`).then((r) => r.json()),
    fetch(`${base}/index/movies.json`).then((r) => r.json()),
    fetch(`${base}/index/vectors.bin`).then((r) => r.arrayBuffer()),
  ]);
  return { cfg, movies, vectors: new Int8Array(buf) };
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
    post({ type: "ready", count: index.cfg.count });
    return { extractor, index };
  })();
  return ready;
}

self.onmessage = async (e: MessageEvent) => {
  const { type, id, base, q, opts } = e.data as { type: string; id: number; base: string; q: string; opts: SearchOptions };
  try {
    const { extractor, index } = await init(base);
    if (type !== "search") return;
    const it = interpret(q, index.cfg.moods);
    const out = await extractor(`query: ${queryText(q, it)}`, { pooling: "mean", normalize: true });
    const sims = similarities(out.data as Float32Array, index.vectors, index.cfg.dim);
    const results = rank(sims, index.movies, it, index.cfg, opts);
    post({ type: "result", id, data: { query: q, interpreted: { matched: it.matched, prefer: it.prefer, avoid: it.avoid }, results } });
  } catch (err) {
    ready = null; // 다음 시도에서 다시 불러온다
    post({ type: "error", id, message: (err as Error).message });
  }
};

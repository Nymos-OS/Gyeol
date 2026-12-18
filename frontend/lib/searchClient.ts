/**
 * 검색 방식을 고른다.
 * - NEXT_PUBLIC_API_URL 이 있으면 FastAPI 서버(bge-m3)에 묻는다. 로컬 개발용.
 * - 없으면 브라우저 안에서 검색한다 (배포용, 서버 비용 0).
 */
import type { MapPoint, Movie, SearchOptions, SearchResponse } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL;
const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export const mode: "api" | "browser" = API ? "api" : "browser";

type Listener = (e: { type: "progress"; progress: number } | { type: "ready"; count: number; extras: boolean }) => void;

let worker: Worker | null = null;
let seq = 0;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const pending = new Map<number, { resolve: (r: any) => void; reject: (e: Error) => void }>();
const listeners = new Set<Listener>();

function getWorker(): Worker {
  if (worker) return worker;
  worker = new Worker(new URL("./search.worker.ts", import.meta.url), { type: "module" });
  worker.onmessage = (e) => {
    const msg = e.data;
    if (msg.type === "progress" || msg.type === "ready") listeners.forEach((l) => l(msg));
    const p = pending.get(msg.id);
    if (!p) return;
    pending.delete(msg.id);
    if (msg.type === "result") p.resolve(msg.data);
    else if (msg.type === "error") p.reject(new Error(`검색 준비 중 오류가 났어요: ${msg.message}`));
  };
  return worker;
}

/** 페이지를 열자마자 모델과 색인을 미리 받아 둔다 */
export function warmUp(listener: Listener): () => void {
  if (mode === "api") return () => {};
  listeners.add(listener);
  getWorker().postMessage({ type: "init", id: -1, base: BASE });
  return () => listeners.delete(listener);
}

export async function search(q: string, opts: SearchOptions): Promise<SearchResponse> {
  if (mode === "api") {
    const params = new URLSearchParams({ q, k: String(opts.k) });
    if (opts.yearFrom) params.set("year_from", String(opts.yearFrom));
    if (opts.yearTo) params.set("year_to", String(opts.yearTo));
    let res: Response;
    try {
      res = await fetch(`${API}/search?${params}`);
    } catch {
      throw new Error("API 서버에 연결할 수 없어요. 백엔드(uvicorn)가 켜져 있는지 확인해 주세요.");
    }
    const body = await res.json();
    if (!res.ok) throw new Error(body.detail ?? `서버 오류 (${res.status})`);
    return body;
  }
  return ask("search", { q, opts });
}

function ask<T>(type: string, payload: object): Promise<T> {
  const id = ++seq;
  return new Promise<T>((resolve, reject) => {
    pending.set(id, { resolve, reject });
    getWorker().postMessage({ type, id, base: BASE, ...payload });
  });
}

/** 아래 기능은 브라우저 검색에서만 된다 (영화 벡터가 브라우저에 있어야 해서) */
export const explore = mode === "browser";

/** 결이 비슷한 영화 (ids 가 두 개면 두 영화 섞기) */
export function similarTo(ids: number[], opts: SearchOptions): Promise<SearchResponse> {
  return ask("similar", { ids, opts });
}

export type TitleHit = { id: number; title: string; year: string; poster_path: string };
export function lookup(q: string): Promise<TitleHit[]> {
  return ask("lookup", { q });
}

export function mapPoints(): Promise<MapPoint[]> {
  return ask("map", {});
}

export function getMovie(id: number): Promise<Movie | null> {
  return ask("movie", { ids: [id] });
}

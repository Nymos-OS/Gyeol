/**
 * 브라우저 검색의 순수 로직. backend/gyeol/{mood,search,prior}.py 와 같은 규칙이다.
 * 규칙 값(분위기 사전, 가중치)은 export_static 이 만든 config.json 에서 읽는다.
 */
import type { Interpreted, Movie, SearchOptions } from "./types";

export type MoodRule = {
  triggers: string[];
  expand: string;
  prefer: string[];
  avoid: string[];
  hints?: string[];
  conflicts?: string[];
  labels?: Record<string, string>; // 화면용 이름 ("외로" -> "외로움")
};

export type IndexConfig = {
  model: string;
  dim: number;
  count: number;
  rating_w: number;
  pop_w: number;
  pool: number;
  moods: MoodRule[];
  prefer_bonus: number;
  avoid_penalty: number;
  tag_bonus?: number;
  tag_max_hits?: number;
  tag_penalty?: number;
};

export type Interpretation = Interpreted & { expand: string[]; hints: string[]; conflicts: string[] };

export function interpret(q: string, moods: MoodRule[]): Interpretation {
  const it: Interpretation = { matched: [], expand: [], prefer: [], avoid: [], hints: [], conflicts: [] };
  const prefer = new Set<string>();
  const avoid = new Set<string>();
  const hints = new Set<string>();
  const conflicts = new Set<string>();
  for (const mood of moods) {
    const hit = mood.triggers.find((t) => q.includes(t));
    if (!hit) continue;
    const label = mood.labels?.[hit] ?? hit;
    if (!it.matched.includes(label)) it.matched.push(label);
    if (mood.expand) it.expand.push(mood.expand);
    mood.prefer.forEach((g) => prefer.add(g));
    mood.avoid.forEach((g) => avoid.add(g));
    mood.hints?.forEach((h) => hints.add(h));
    mood.conflicts?.forEach((c) => conflicts.add(c));
  }
  prefer.forEach((g) => avoid.delete(g)); // 겹치면 원하는 쪽을 살린다
  hints.forEach((h) => conflicts.delete(h));
  it.hints = [...hints];
  it.conflicts = [...conflicts];
  it.prefer = [...prefer].sort();
  it.avoid = [...avoid].sort();
  return it;
}

export function queryText(q: string, it: Interpretation): string {
  return it.expand.length ? `${q}\nMood: ${it.expand.join(", ")}` : q;
}

/** int8 로 저장된 영화 벡터와 질문 벡터(정규화된 float)의 코사인 유사도 */
export function similarities(query: Float32Array, vectors: Int8Array, dim: number): Float32Array {
  const n = vectors.length / dim;
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let dot = 0;
    const off = i * dim;
    for (let j = 0; j < dim; j++) dot += query[j] * vectors[off + j];
    out[i] = dot / 127;
  }
  return out;
}

export function rank(
  sims: Float32Array,
  movies: Omit<Movie, "score">[],
  it: Interpretation,
  cfg: IndexConfig,
  opts: SearchOptions,
): Movie[] {
  // 1) 연도 조건을 통과한 영화 중 유사도 상위 pool 편 (지금은 pool 이 전체 편수보다 커서 전부)
  const idx: number[] = [];
  for (let i = 0; i < movies.length; i++) {
    const y = Number(movies[i].year) || 0;
    if (opts.yearFrom && y < opts.yearFrom) continue;
    if (opts.yearTo && y > opts.yearTo) continue;
    idx.push(i);
  }
  idx.sort((a, b) => sims[b] - sims[a]);
  const pool = idx.slice(0, Math.max(opts.k, cfg.pool));

  // 2) 장르 가산점/감점 + 평점·인지도 가산점
  const prefer = new Set(it.prefer);
  const avoid = new Set(it.avoid);
  const scored = pool.map((i) => {
    const m = movies[i];
    let score = sims[i];
    if (m.genres.some((g) => prefer.has(g))) score += cfg.prefer_bonus;
    if (m.genres.some((g) => avoid.has(g))) score -= cfg.avoid_penalty;
    // LLM 이 쓴 분위기 설명·태그가 검색어 분위기와 맞는지
    const text = `${m.mood ?? ""} ${(m.mood_tags ?? []).join(" ")}`;
    // 맞는 단어가 여러 개면 더 많이 (예전 config.json 은 tag_max_hits 가 없어서 1개까지)
    const hits = it.hints.filter((h) => text.includes(h)).length;
    score += (cfg.tag_bonus ?? 0) * Math.min(hits, cfg.tag_max_hits ?? 1);
    if (it.conflicts.some((c) => text.includes(c))) score -= cfg.tag_penalty ?? 0;
    score += cfg.rating_w * ((m.vote_average || 6.5) - 6.5) + cfg.pop_w * (m.popularity ?? 0);
    return { ...m, score };
  });
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, opts.k);
}

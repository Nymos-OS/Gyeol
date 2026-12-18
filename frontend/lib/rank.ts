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
  model_parts?: number; // 사이트에 조각으로 올린 자체 학습 모델이면 조각 수
  sim_std?: number; // 파인튜닝 모델: 질문마다 유사도를 이 폭으로 표준화
  expand_query?: boolean; // false 면 영어 분위기 확장 없이 검색어 그대로 임베딩
  moods: MoodRule[];
  prefer_bonus: number;
  avoid_penalty: number;
  tag_bonus?: number;
  tag_max_hits?: number;
  genre_words?: Record<string, string>;
  genre_bonus?: number;
  country_words?: Record<string, string>;
  country_bonus?: number;
  lexical_w?: number;
  tag_penalty?: number;
};

export type Interpretation = Interpreted & {
  expand: string[]; hints: string[]; conflicts: string[]; genres: string[]; country: string | null;
};

export function interpret(q: string, moods: MoodRule[], cfg?: Pick<IndexConfig, "genre_words" | "country_words">): Interpretation {
  const it: Interpretation = { matched: [], expand: [], prefer: [], avoid: [], hints: [], conflicts: [], genres: [], country: null };
  const prefer = new Set<string>();
  const avoid = new Set<string>();
  const hints = new Set<string>();
  const conflicts = new Set<string>();
  // 더 긴 트리거 안에 들어 있는 짧은 트리거는 무시한다 ("시간 여행"의 "여행"이 여행 분위기로 잡히지 않게)
  const present = moods.flatMap((m) => m.triggers.filter((t) => q.includes(t)));
  const covered = new Set(present.filter((t) => present.some((o) => o !== t && o.includes(t))));
  for (const mood of moods) {
    const hit = mood.triggers.find((t) => q.includes(t) && !covered.has(t));
    if (!hit) continue;
    const label = mood.labels?.[hit] ?? hit;
    if (!it.matched.includes(label)) it.matched.push(label);
    if (mood.expand) it.expand.push(mood.expand);
    mood.prefer.forEach((g) => prefer.add(g));
    mood.avoid.forEach((g) => avoid.add(g));
    mood.hints?.forEach((h) => hints.add(h));
    mood.conflicts?.forEach((c) => conflicts.add(c));
  }
  // 장르 이름을 직접 말하면("신나는 뮤지컬") 분위기에서 추측한 장르 가산점은 접고 그 장르를 우선한다
  const genres = new Set<string>();
  Object.entries(cfg?.genre_words ?? {}).forEach(([w, g]) => { if (q.includes(w)) genres.add(g); });
  if (genres.size) {
    prefer.clear();
    genres.forEach((g) => avoid.delete(g));
  }
  it.genres = [...genres];
  it.country = Object.entries(cfg?.country_words ?? {}).find(([w]) => q.includes(w))?.[1] ?? null;
  prefer.forEach((g) => avoid.delete(g)); // 겹치면 원하는 쪽을 살린다
  hints.forEach((h) => conflicts.delete(h));
  it.hints = [...hints];
  it.conflicts = [...conflicts];
  it.prefer = [...prefer].sort();
  it.avoid = [...avoid].sort();
  return it;
}

/** 원제의 글자로 나라 짐작: 가나 → 일본, 한글 → 한국 */
export function movieCountry(m: { original_title?: string }): string | null {
  const t = m.original_title ?? "";
  if (/[\u3040-\u30ff]/.test(t)) return "ja";
  if (/[가-힣]/.test(t)) return "ko";
  return null;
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

/** export_extras 가 만든 탐색용 데이터: 분위기 축(-1~1)과 지도 좌표 */
export type Extras = { axes: { bright: number[]; tense: number[] }; map: [number, number][] };

const AXIS_W = 0.06; // 슬라이더를 끝까지 밀었을 때 점수에 더해지는 최대치

function passesYear(m: { year: string }, opts: SearchOptions): boolean {
  const y = Number(m.year) || 0;
  if (opts.yearFrom && y < opts.yearFrom) return false;
  if (opts.yearTo && y > opts.yearTo) return false;
  return true;
}

function axisBonus(i: number, extras: Extras | null, opts: SearchOptions): number {
  if (!extras) return 0;
  return AXIS_W * ((opts.bright ?? 0) * extras.axes.bright[i] + (opts.tense ?? 0) * extras.axes.tense[i]);
}

/** 태그 중 검색어 분위기 단어가 들어 있는 것 (화면에 '왜 추천했는지'로 보여준다) */
export function whyTags(tags: string[], hints: string[]): string[] {
  return tags.filter((t) => hints.some((h) => t.includes(h)));
}

export function rank(
  sims: Float32Array,
  movies: Omit<Movie, "score">[],
  it: Interpretation,
  cfg: IndexConfig,
  opts: SearchOptions,
  extras: Extras | null = null,
  lexical: Float32Array | null = null,
): Movie[] {
  // 0) 파인튜닝한 모델은 유사도가 넓게 퍼져 있어서, 질문마다 표준화해 규칙을 맞춘 분포 폭(sim_std)으로 맞춘다
  if (cfg.sim_std) {
    const n = sims.length;
    let mean = 0;
    for (let i = 0; i < n; i++) mean += sims[i];
    mean /= n;
    let v = 0;
    for (let i = 0; i < n; i++) v += (sims[i] - mean) ** 2;
    const sd = Math.sqrt(v / n) || 1;
    const target = cfg.sim_std;
    sims = sims.map((s) => ((s - mean) / sd) * target);
  }
  // 0-1) 줄거리 키워드 매칭 점수를 유사도에 더한다 (하이브리드 검색)
  if (lexical && cfg.lexical_w) {
    const w = cfg.lexical_w;
    sims = sims.map((s, i) => s + w * lexical[i]);
  }
  // 1) 연도 조건을 통과한 영화 중 유사도 상위 pool 편 (지금은 pool 이 전체 편수보다 커서 전부)
  const idx: number[] = [];
  for (let i = 0; i < movies.length; i++) if (passesYear(movies[i], opts)) idx.push(i);
  idx.sort((a, b) => sims[b] - sims[a]);
  const pool = idx.slice(0, Math.max(opts.k, cfg.pool));

  // 2) 장르 가산점/감점 + 분위기 태그 + 평점·인지도 + 슬라이더
  const prefer = new Set(it.prefer);
  const avoid = new Set(it.avoid);
  const genres = new Set(it.genres);
  const scored = pool.map((i) => {
    const m = movies[i];
    let score = sims[i];
    if (m.genres.some((g) => prefer.has(g))) score += cfg.prefer_bonus;
    if (m.genres.some((g) => avoid.has(g))) score -= cfg.avoid_penalty;
    if (m.genres.some((g) => genres.has(g))) score += cfg.genre_bonus ?? 0;
    if (it.country && movieCountry(m) === it.country) score += cfg.country_bonus ?? 0;
    // LLM 분위기 설명·태그·줄거리에 검색어 분위기·소재 단어가 있는지 (여러 개면 더 많이, 예전 config 는 1개까지)
    const text = `${m.mood ?? ""} ${(m.mood_tags ?? []).join(" ")} ${m.overview ?? ""}`;
    const hits = it.hints.filter((h) => text.includes(h)).length;
    score += (cfg.tag_bonus ?? 0) * Math.min(hits, cfg.tag_max_hits ?? 1);
    if (it.conflicts.some((c) => text.includes(c))) score -= cfg.tag_penalty ?? 0;
    score += cfg.rating_w * ((m.vote_average || 6.5) - 6.5) + cfg.pop_w * (m.popularity ?? 0);
    score += axisBonus(i, extras, opts);
    return { ...m, score, why: whyTags(m.mood_tags ?? [], it.hints) };
  });
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, opts.k);
}

/** 영화 벡터(int8)를 정규화된 float 로 */
export function movieVector(vectors: Int8Array, dim: number, i: number): Float32Array {
  const v = new Float32Array(dim);
  let n = 0;
  for (let j = 0; j < dim; j++) {
    v[j] = vectors[i * dim + j] / 127;
    n += v[j] * v[j];
  }
  n = Math.sqrt(n) || 1;
  for (let j = 0; j < dim; j++) v[j] /= n;
  return v;
}

function zscore(a: Float32Array): Float32Array {
  let mean = 0;
  for (const x of a) mean += x;
  mean /= a.length;
  let sd = 0;
  for (const x of a) sd += (x - mean) ** 2;
  sd = Math.sqrt(sd / a.length) || 1;
  return a.map((x) => (x - mean) / sd);
}

const stems = (m: { mood_tags?: string[] }) => new Set((m.mood_tags ?? []).slice(0, 5).map((t) => t.slice(0, 2)));
function jaccard(a: Set<string>, b: Set<string>): number {
  let inter = 0;
  a.forEach((x) => { if (b.has(x)) inter++; });
  const union = a.size + b.size - inter;
  return union ? inter / union : 0;
}

/**
 * 결이 비슷한 영화. 벡터만 쓰면 줄거리·리뷰가 비슷한 영화(예: 유전 → 기생충)가 섞여서
 * 분위기 태그와 장르가 겹치는 정도를 함께 본다.
 * 영화를 두 편 주면 '섞기': 영화마다 점수를 따로 매기고 낮은 쪽을 써서 두 영화 모두와 가까운 영화를 찾는다.
 * 그래도 한쪽(예: 공포)으로 쏠리기 쉬워서, 밝기·긴장감 축에서 두 영화의 중간에 있는 영화에 가산점을 준다.
 */
export function similar(
  seeds: number[],
  movies: Omit<Movie, "score">[],
  vectors: Int8Array,
  dim: number,
  opts: SearchOptions,
  extras: Extras | null = null,
): Movie[] {
  const perSeed = seeds.map((s) => ({
    z: zscore(similarities(movieVector(vectors, dim, s), vectors, dim)),
    stems: stems(movies[s]),
    genres: new Set(movies[s].genres),
  }));
  const mid = extras && seeds.length > 1
    ? {
      bright: seeds.reduce((a, s) => a + extras.axes.bright[s], 0) / seeds.length,
      tense: seeds.reduce((a, s) => a + extras.axes.tense[s], 0) / seeds.length,
    }
    : null;
  const skip = new Set(seeds);
  const scored: Movie[] = [];
  for (let i = 0; i < movies.length; i++) {
    const m = movies[i];
    if (skip.has(i) || !passesYear(m, opts)) continue;
    const st = stems(m);
    const g = new Set(m.genres);
    let score = Math.min(...perSeed.map((p) => 0.1 * p.z[i] + 0.1 * jaccard(p.stems, st) + 0.05 * jaccard(p.genres, g)));
    if (mid && extras) score -= 0.04 * (Math.abs(extras.axes.bright[i] - mid.bright) + Math.abs(extras.axes.tense[i] - mid.tense));
    score += 0.03 * (m.popularity ?? 0) + axisBonus(i, extras, opts);
    scored.push({ ...m, score });
  }
  scored.sort((a, b) => b.score - a.score);
  // 시리즈물(존 윅 2, 3, 4…)이 목록을 다 채우지 않게 제목 앞부분이 같은 건 두 편까지
  const seen = new Map<string, number>();
  const series = (t: string) => t.replace(/[:：].*$/, "").replace(/\s*\d+$/, "").trim();
  const seedKeys = seeds.map((s) => series(movies[s].title));
  return scored.filter((m) => {
    const key = series(m.title);
    const n = (seen.get(key) ?? 0) + 1;
    seen.set(key, n);
    return n <= (seedKeys.includes(key) ? 2 : 3);
  }).slice(0, opts.k);
}

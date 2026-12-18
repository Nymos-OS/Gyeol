/**
 * 줄거리 키워드 매칭 (하이브리드 검색의 '단어' 쪽). backend/gyeol/lexical.py 와 같은 규칙이다.
 * 작은 임베딩 모델이 놓치는 "재난", "좀비" 같은 소재 단어가 제목·줄거리·분위기 설명에 실제로 나오는지 본다.
 */
import type { Movie } from "./types";

const STOP = new Set(["영화", "보는", "보기", "좋은", "이야기", "대한", "관한", "있는", "하는", "같이", "만드는",
  "생각", "나오는", "바탕", "필요한", "어울리는", "싶을", "싶은", "느낄", "넘치는"]);
const JOSA = /(으로|에서|에게|이랑|하고|처럼|보다|부터|까지|한테|은|는|이|가|을|를|의|에|도|만|랑|와|과)$/;

export function words(q: string): string[] {
  const out: string[] = [];
  for (let w of q.match(/[가-힣A-Za-z0-9]+/g) ?? []) {
    if (w.length > 2) w = w.replace(JOSA, "");
    if (w.length >= 2 && !STOP.has(w)) out.push(w);
  }
  return out;
}

function bigrams(text: string): Set<string> {
  const s = new Set<string>();
  for (let i = 0; i < text.length - 1; i++) s.add(text.slice(i, i + 2));
  return s;
}

type Doc = Pick<Movie, "title" | "overview" | "mood" | "mood_tags">;

export class Lexical {
  private docs: string[];
  private grams: Set<string>[];
  private idf = new Map<string, number>();
  private maxIdf: number;

  constructor(movies: Doc[]) {
    this.docs = movies.map((m) => `${m.title} ${m.overview ?? ""} ${m.mood ?? ""} ${(m.mood_tags ?? []).join(" ")}`);
    this.grams = this.docs.map(bigrams);
    const df = new Map<string, number>();
    for (const gs of this.grams) gs.forEach((g) => df.set(g, (df.get(g) ?? 0) + 1));
    const n = movies.length;
    df.forEach((c, g) => this.idf.set(g, Math.log((n + 1) / (c + 1))));
    this.maxIdf = Math.log(n + 1);
  }

  /** 영화마다 0~1 점수 */
  scores(q: string): Float32Array {
    const ws = words(q);
    const out = new Float32Array(this.docs.length);
    if (!ws.length) return out;
    for (const w of ws) {
      const gs = [...bigrams(w)].sort();
      const idfs = gs.map((g) => this.idf.get(g) ?? this.maxIdf);
      const total = idfs.reduce((a, b) => a + b, 0) || 1;
      const rarity = Math.min(1, total / gs.length / 3); // 흔한 단어("사람")는 덜 친다
      for (let i = 0; i < this.docs.length; i++) {
        let hit: number;
        if (this.docs[i].includes(w)) hit = 1;
        else {
          let have = 0;
          gs.forEach((g, j) => { if (this.grams[i].has(g)) have += idfs[j]; });
          hit = (0.5 * have) / total;
        }
        out[i] += rarity * hit;
      }
    }
    return out.map((s) => s / ws.length);
  }
}

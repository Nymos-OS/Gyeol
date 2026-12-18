import type { Movie } from "../../lib/types";

export const poster = (path: string, size = "w342") => `https://image.tmdb.org/t/p/${size}${path}`;
export const tmdb = (id: number) => `https://www.themoviedb.org/movie/${id}`;

/** 검색어와 맞은 태그를 앞에 두고 n개까지 */
export function orderedTags(m: Movie, n: number): { tag: string; hit: boolean }[] {
  const why = new Set(m.why ?? []);
  const tags = [...(m.mood_tags ?? [])].sort((a, b) => Number(why.has(b)) - Number(why.has(a)));
  return tags.slice(0, n).map((tag) => ({ tag, hit: why.has(tag) }));
}

/** 받침에 따라 '와/과' ('노트북과', '라라랜드와') */
export function wa(word: string): string {
  const c = word.charCodeAt(word.length - 1);
  if (c < 0xac00 || c > 0xd7a3) return "와";
  return (c - 0xac00) % 28 ? "과" : "와";
}

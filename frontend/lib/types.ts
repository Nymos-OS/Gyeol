export type Movie = {
  id: number;
  title: string;
  original_title?: string;
  year: string;
  genres: string[];
  overview: string;
  poster_path: string;
  vote_average?: number;
  mood: string;
  mood_tags: string[];
  popularity?: number;
  score: number;
  why?: string[]; // 검색어 분위기와 맞은 태그
};

export type Interpreted = { matched: string[]; prefer: string[]; avoid: string[] };

export type SearchResponse = {
  query: string;
  interpreted: Interpreted;
  results: Movie[];
  kind?: "search" | "similar" | "blend";
  seeds?: { id: number; title: string }[];
};

/** bright: -1(어둡게)~1(밝게), tense: -1(잔잔하게)~1(긴장감 있게) */
export type SearchOptions = { k: number; yearFrom?: number; yearTo?: number; bright?: number; tense?: number };

export type MapPoint = { id: number; title: string; year: string; x: number; y: number; bright: number };

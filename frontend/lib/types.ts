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
};

export type Interpreted = { matched: string[]; prefer: string[]; avoid: string[] };

export type SearchResponse = { query: string; interpreted: Interpreted; results: Movie[] };

export type SearchOptions = { k: number; yearFrom?: number; yearTo?: number };

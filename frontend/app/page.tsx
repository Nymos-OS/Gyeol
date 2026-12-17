"use client";

import { useState } from "react";

type Movie = {
  id: number;
  title: string;
  year: string;
  genres: string[];
  overview: string;
  poster_path: string;
  score: number;
};

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const EXAMPLES = [
  "비 오는 날 혼자 보기 좋은 잔잔한 영화",
  "보고 나면 여행 가고 싶어지는 영화",
  "새벽에 보기 좋은 몽환적인 분위기",
  "친구들이랑 웃으면서 볼 가벼운 영화",
];

export default function Home() {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Movie[]>([]);
  const [loading, setLoading] = useState(false);

  async function run(query: string) {
    if (!query.trim()) return;
    setQ(query);
    setLoading(true);
    try {
      const res = await fetch(`${API}/search?q=${encodeURIComponent(query)}`);
      setResults((await res.json()).results);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <h1>cinemood</h1>
      <p className="sub">보고 싶은 분위기를 문장으로 적어 보세요.</p>
      <form onSubmit={(e) => { e.preventDefault(); run(q); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="예: 비 오는 날 혼자 보기 좋은 잔잔한 영화" />
        <button disabled={loading}>{loading ? "찾는 중…" : "찾기"}</button>
      </form>
      <div className="examples">
        {EXAMPLES.map((ex) => (
          <button key={ex} className="chip" onClick={() => run(ex)}>{ex}</button>
        ))}
      </div>
      <section className="grid">
        {results.map((m) => (
          <article key={m.id} className="card">
            {m.poster_path ? <img src={`https://image.tmdb.org/t/p/w342${m.poster_path}`} alt={m.title} /> : <img alt="" />}
            <h3>{m.title}</h3>
            <div className="meta">{m.year} · {m.genres.join(", ")} · 유사도 {m.score.toFixed(2)}</div>
            <p className="overview">{m.overview}</p>
          </article>
        ))}
      </section>
    </main>
  );
}

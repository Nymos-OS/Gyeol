"use client";

import { FormEvent, useEffect, useState } from "react";

import { mode, search, warmUp } from "../lib/searchClient";
import type { SearchResponse } from "../lib/types";

const EXAMPLES = [
  "비 오는 날 혼자 보기 좋은 잔잔한 영화",
  "보고 나면 여행 가고 싶어지는 영화",
  "새벽에 보기 좋은 몽환적인 분위기",
  "친구들이랑 웃으면서 볼 가벼운 영화",
  "펑펑 울고 싶을 때 보는 감동 영화",
  "소름 돋는 반전이 있는 영화",
];

const ERAS: { label: string; from?: number; to?: number }[] = [
  { label: "전체" },
  { label: "2015년 이후", from: 2015 },
  { label: "2000~2014년", from: 2000, to: 2014 },
  { label: "2000년 이전", to: 1999 },
];

export default function Home() {
  const [q, setQ] = useState("");
  const [era, setEra] = useState(0);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [modelProgress, setModelProgress] = useState<number | null>(mode === "browser" ? 0 : null);

  useEffect(
    () =>
      warmUp((e) => {
        if (e.type === "progress") setModelProgress(e.progress);
        if (e.type === "ready") setModelProgress(null);
      }),
    [],
  );

  async function run(query: string, eraIndex = era) {
    const text = query.trim();
    if (!text) return;
    setQ(text);
    setLoading(true);
    setError("");
    const { from, to } = ERAS[eraIndex];
    try {
      setData(await search(text, { k: 12, yearFrom: from, yearTo: to }));
    } catch (e) {
      setData(null);
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    run(q);
  }

  function changeEra(i: number) {
    setEra(i);
    if (data) run(data.query, i);
  }

  const it = data?.interpreted;

  return (
    <main>
      <header>
        <h1>cinemood</h1>
        <p className="sub">보고 싶은 분위기를 문장으로 적어 보세요. 줄거리가 아니라 느낌으로 영화를 찾아 드려요.</p>
      </header>

      <form onSubmit={onSubmit}>
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          maxLength={200}
          placeholder="예: 비 오는 날 혼자 보기 좋은 잔잔한 영화"
          aria-label="분위기 검색어"
        />
        <button type="submit" disabled={loading}>{loading ? "찾는 중…" : "찾기"}</button>
      </form>

      <div className="row">
        <div className="examples">
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className="chip" onClick={() => run(ex)}>{ex}</button>
          ))}
        </div>
        <div className="eras" role="group" aria-label="개봉 연도">
          {ERAS.map((e, i) => (
            <button key={e.label} type="button" className={`era ${i === era ? "on" : ""}`} onClick={() => changeEra(i)}>
              {e.label}
            </button>
          ))}
        </div>
      </div>

      {it && (it.matched.length > 0 ? (
        <div className="interpreted">
          <span className="label">이렇게 이해했어요</span>
          {it.matched.map((m) => <span key={m} className="tag mood">{m}</span>)}
          {it.prefer.length > 0 && <span className="hint">더 찾는 장르: {it.prefer.join(", ")}</span>}
          {it.avoid.length > 0 && <span className="hint">덜 보여줄 장르: {it.avoid.join(", ")}</span>}
        </div>
      ) : (
        <div className="interpreted"><span className="hint">분위기 단어를 찾지 못해 문장 의미만으로 검색했어요.</span></div>
      ))}

      {modelProgress !== null && (
        <p className="status">
          브라우저에서 검색 모델을 준비하고 있어요{modelProgress > 0 ? ` (${Math.round(modelProgress)}%)` : ""}. 처음 한 번만 조금 걸려요.
        </p>
      )}

      {error && <p className="error">{error}</p>}

      {loading && !data && (
        <section className="grid">
          {Array.from({ length: 8 }).map((_, i) => <div key={i} className="card skeleton" />)}
        </section>
      )}

      {data && data.results.length === 0 && !loading && (
        <p className="empty">조건에 맞는 영화를 찾지 못했어요. 연도 조건을 풀거나 다른 표현으로 적어 보세요.</p>
      )}

      {data && data.results.length > 0 && (
        <section className={`grid ${loading ? "dim" : ""}`}>
          {data.results.map((m) => (
            <article key={m.id} className="card">
              <a href={`https://www.themoviedb.org/movie/${m.id}`} target="_blank" rel="noreferrer">
                {m.poster_path
                  ? <img src={`https://image.tmdb.org/t/p/w342${m.poster_path}`} alt={`${m.title} 포스터`} loading="lazy" />
                  : <div className="noposter">{m.title}</div>}
              </a>
              <h3>{m.title}</h3>
              <div className="meta">
                {m.year} · {m.genres.slice(0, 3).join(", ")}
                {m.vote_average ? ` · ★ ${m.vote_average.toFixed(1)}` : ""}
              </div>
              {m.mood_tags.length > 0 && (
                <div className="tags">{m.mood_tags.slice(0, 5).map((t) => <span key={t} className="tag">{t}</span>)}</div>
              )}
              <p className="mood">{m.mood || m.overview}</p>
            </article>
          ))}
        </section>
      )}

      <footer>
        {mode === "browser" ? "검색은 서버 없이 이 브라우저 안에서 실행돼요. " : ""}
        영화 정보와 포스터는 <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">TMDB</a> 에서 가져왔어요.
        This product uses the TMDB API but is not endorsed or certified by TMDB.
      </footer>
    </main>
  );
}

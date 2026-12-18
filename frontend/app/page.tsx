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

  // ?q= 로 들어오면 바로 검색 (검색 결과 링크를 공유할 수 있게)
  useEffect(() => {
    const initial = new URLSearchParams(window.location.search).get("q");
    if (initial) run(initial);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
    window.history.replaceState(null, "", `?q=${encodeURIComponent(text)}`);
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

  const results = data?.results ?? [];
  const [top, ...rest] = results;
  const poster = (path: string, size = "w342") => `https://image.tmdb.org/t/p/${size}${path}`;
  const tmdb = (id: number) => `https://www.themoviedb.org/movie/${id}`;

  return (
    <>
      {top?.poster_path && (
        <div className="ambient" aria-hidden style={{ backgroundImage: `url(${poster(top.poster_path, "w185")})` }} />
      )}
      <main className={data ? "has-results" : "landing"}>
        <header className="hero">
          <p className="brand">cinemood</p>
          <h1>오늘은 어떤 분위기의 <br />영화가 보고 싶나요?</h1>
          <p className="sub">줄거리가 아니라 느낌으로 찾아드려요. 떠오르는 장면이나 기분을 문장으로 적어 보세요.</p>
        </header>

        <form className="search" onSubmit={onSubmit}>
          <svg className="icon" viewBox="0 0 24 24" aria-hidden><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            maxLength={200}
            placeholder="비 오는 날 혼자 보기 좋은 잔잔한 영화"
            aria-label="분위기 검색어"
          />
          <button type="submit" disabled={loading}>{loading ? "찾는 중…" : "찾기"}</button>
        </form>

        <div className="examples">
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className="chip" onClick={() => run(ex)}>{ex}</button>
          ))}
        </div>

        {modelProgress !== null && (
          <p className="status">
            <span className="spinner" aria-hidden />
            검색 모델을 준비하고 있어요{modelProgress > 0 ? ` ${Math.round(modelProgress)}%` : ""} · 처음 한 번만 걸려요
          </p>
        )}

        {error && <p className="error">{error}</p>}

        {data && (
          <div className="toolbar">
            <div className="interpreted">
              {it && it.matched.length > 0 ? (
                <>
                  <span className="label">이렇게 이해했어요</span>
                  {it.matched.map((m) => <span key={m} className="pill">{m}</span>)}
                  {it.avoid.length > 0 && <span className="hint">{it.avoid.join("·")} 장르는 덜 보여드려요</span>}
                </>
              ) : (
                <span className="hint">분위기 단어를 찾지 못해 문장 의미만으로 찾았어요</span>
              )}
            </div>
            <div className="segmented" role="group" aria-label="개봉 연도">
              {ERAS.map((e, i) => (
                <button key={e.label} type="button" className={i === era ? "on" : ""} onClick={() => changeEra(i)}>
                  {e.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {loading && !data && (
          <section className="grid">
            {Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton" />)}
          </section>
        )}

        {data && results.length === 0 && !loading && (
          <p className="empty">조건에 맞는 영화를 찾지 못했어요. 연도 조건을 풀거나 다른 표현으로 적어 보세요.</p>
        )}

        {top && (
          <div className={loading ? "dim" : ""}>
            <a className="feature" href={tmdb(top.id)} target="_blank" rel="noreferrer">
              {top.poster_path
                ? <img src={poster(top.poster_path, "w500")} alt={`${top.title} 포스터`} />
                : <div className="noposter">{top.title}</div>}
              <div className="feature-body">
                <span className="eyebrow">가장 잘 어울리는 영화</span>
                <h2>{top.title}</h2>
                <p className="meta">
                  {top.year} · {top.genres.slice(0, 3).join(", ")}
                  {top.vote_average ? <> · <span className="star">★</span> {top.vote_average.toFixed(1)}</> : null}
                </p>
                {top.mood_tags.length > 0 && (
                  <div className="tags">{top.mood_tags.slice(0, 6).map((t) => <span key={t} className="tag">{t}</span>)}</div>
                )}
                <p className="mood-text">{top.mood || top.overview}</p>
              </div>
            </a>

            {rest.length > 0 && (
              <section className="grid">
                {rest.map((m, i) => (
                  <a key={m.id} className="card" href={tmdb(m.id)} target="_blank" rel="noreferrer">
                    <div className="poster">
                      {m.poster_path
                        ? <img src={poster(m.poster_path)} alt={`${m.title} 포스터`} loading="lazy" />
                        : <div className="noposter">{m.title}</div>}
                      <span className="rank">{i + 2}</span>
                      <div className="overlay"><p>{m.mood || m.overview}</p></div>
                    </div>
                    <h3>{m.title}</h3>
                    <p className="meta">
                      {m.year} · {m.genres.slice(0, 2).join(", ")}
                      {m.vote_average ? <> · <span className="star">★</span> {m.vote_average.toFixed(1)}</> : null}
                    </p>
                    {m.mood_tags.length > 0 && (
                      <div className="tags">{m.mood_tags.slice(0, 3).map((t) => <span key={t} className="tag">{t}</span>)}</div>
                    )}
                  </a>
                ))}
              </section>
            )}
          </div>
        )}

        <footer>
          {mode === "browser" ? "검색은 서버 없이 이 브라우저 안에서 실행돼요. " : ""}
          영화 정보와 포스터는 <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">TMDB</a>에서 가져왔어요.
          This product uses the TMDB API but is not endorsed or certified by TMDB.
          {" · "}<a href="https://github.com/Nymos-OS/cinemood" target="_blank" rel="noreferrer">GitHub</a>
        </footer>
      </main>
    </>
  );
}

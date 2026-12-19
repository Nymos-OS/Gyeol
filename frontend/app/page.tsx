"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { track } from "../lib/track";
import { explore, getMovie, mode, search, similarTo, warmUp, type TitleHit } from "../lib/searchClient";
import type { Movie, SearchOptions, SearchResponse } from "../lib/types";
import MoodMap from "./components/MoodMap";
import MovieModal from "./components/MovieModal";
import TitlePicker from "./components/TitlePicker";
import { orderedTags, poster, wa } from "./components/util";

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

const SLIDERS = [
  { key: "bright", left: "어둡게", right: "밝게" },
  { key: "tense", left: "잔잔하게", right: "긴장감 있게" },
] as const;
type Tune = { bright: number; tense: number };

type Tab = "mood" | "blend" | "map";
const TABS: { key: Tab; label: string }[] = [
  { key: "mood", label: "분위기로 찾기" },
  { key: "blend", label: "두 영화 섞기" },
  { key: "map", label: "분위기 지도" },
];

type Request = { kind: "search"; q: string } | { kind: "similar"; ids: number[] };

export default function Home() {
  const [tab, setTab] = useState<Tab>("mood");
  const [q, setQ] = useState("");
  const [era, setEra] = useState(0);
  const [tune, setTune] = useState<Tune>({ bright: 0, tense: 0 });
  const [last, setLast] = useState<Request | null>(null);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [modelProgress, setModelProgress] = useState<number | null>(mode === "browser" ? 0 : null);
  const [hasExtras, setHasExtras] = useState(false);
  const [open, setOpen] = useState<Movie | null>(null);
  const [slots, setSlots] = useState<(TitleHit | null)[]>([null, null]);

  const options = (eraIndex: number, t: Tune): SearchOptions => {
    const { from, to } = ERAS[eraIndex];
    return { k: 12, yearFrom: from, yearTo: to, bright: t.bright, tense: t.tense };
  };

  async function go(req: Request, eraIndex = era, t = tune) {
    setLast(req);
    setLoading(true);
    setError("");
    const url = req.kind === "search"
      ? `?q=${encodeURIComponent(req.q)}`
      : `?${req.ids.length > 1 ? "mix" : "like"}=${req.ids.join(",")}`;
    window.history.replaceState(null, "", url);
    track(req.kind, req.kind === "search" ? req.q : req.ids.join(","));
    try {
      const opts = options(eraIndex, t);
      setData(req.kind === "search" ? await search(req.q, opts) : await similarTo(req.ids, opts));
    } catch (e) {
      setData(null);
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function run(query: string) {
    const text = query.trim();
    if (!text) return;
    setQ(text);
    if (tab === "blend") setTab("mood");
    go({ kind: "search", q: text });
  }

  // 공유한 링크로 들어오면 바로 보여준다: ?q= 검색, ?like= 비슷한 영화, ?mix= 섞기
  useEffect(() => {
    track("visit");
    const p = new URLSearchParams(window.location.search);
    const ids = (p.get("like") ?? p.get("mix") ?? "").split(",").map(Number).filter(Boolean);
    if (p.get("q")) run(p.get("q")!);
    else if (ids.length) {
      if (p.get("mix")) setTab("blend");
      go({ kind: "similar", ids });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(
    () =>
      warmUp((e) => {
        if (e.type === "progress") setModelProgress(e.progress);
        if (e.type === "ready") { setModelProgress(null); setHasExtras(e.extras); }
      }),
    [],
  );

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    run(q);
  }

  function changeEra(i: number) {
    setEra(i);
    if (last) go(last, i);
  }

  function changeTune(t: Tune) {
    setTune(t);
    if (last) go(last, era, t);
  }

  const openById = useCallback(async (id: number) => {
    const m = await getMovie(id);
    if (m) setOpen(m);
  }, []);

  function showSimilar(m: Movie) {
    setOpen(null);
    setTab("mood");
    go({ kind: "similar", ids: [m.id] });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function addToBlend(m: Movie) {
    const hit = { id: m.id, title: m.title, year: m.year, poster_path: m.poster_path };
    setSlots(([a, b]) => (a && a.id !== m.id ? [a, hit] : [hit, b?.id === m.id ? null : b]));
    setOpen(null);
    setTab("blend");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const it = data?.interpreted;
  const results = data?.results ?? [];
  const [top, ...rest] = results;
  const ready = modelProgress === null;
  const showResults = data && tab !== "map";

  const heading = data?.kind === "similar"
    ? <>‘{data.seeds?.[0]?.title}’{wa(data.seeds?.[0]?.title ?? "")} 결이 비슷한 영화</>
    : data?.kind === "blend"
      ? <>‘{data.seeds?.[0]?.title}’ + ‘{data.seeds?.[1]?.title}’ 사이의 결</>
      : null;

  return (
    <>
      {top?.poster_path && tab !== "map" && (
        <div className="ambient" aria-hidden style={{ backgroundImage: `url(${poster(top.poster_path, "w185")})` }} />
      )}
      <main className={data || tab !== "mood" ? "has-results" : "landing"}>
        <header className="hero">
          <p className="brand">결 · gyeol</p>
          <h1>오늘은 어떤 분위기의 <br />영화가 보고 싶나요?</h1>
          <p className="sub">줄거리가 아니라 느낌으로 찾아드려요. 떠오르는 장면이나 기분을 문장으로 적어 보세요.</p>
        </header>

        {explore && (
          <nav className="tabs" aria-label="찾는 방법">
            {TABS.map((t) => (
              <button key={t.key} type="button" className={tab === t.key ? "on" : ""} onClick={() => setTab(t.key)}>
                {t.label}
              </button>
            ))}
          </nav>
        )}

        {tab !== "blend" && (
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
        )}

        {tab === "blend" && (
          <section className="blend">
            <p className="blend-lead">좋아하는 영화 두 편을 고르면, 두 영화의 결이 겹치는 영화를 찾아드려요.</p>
            <div className="blend-row">
              <TitlePicker value={slots[0]} onChange={(v) => setSlots(([, b]) => [v, b])} placeholder="첫 번째 영화 제목" />
              <span className="plus" aria-hidden>+</span>
              <TitlePicker value={slots[1]} onChange={(v) => setSlots(([a]) => [a, v])} placeholder="두 번째 영화 제목" />
              <button
                type="button"
                className="btn primary"
                disabled={!slots[0] || !slots[1] || loading || !ready}
                onClick={() => go({ kind: "similar", ids: [slots[0]!.id, slots[1]!.id] })}
              >
                {loading ? "섞는 중…" : "섞어서 찾기"}
              </button>
            </div>
          </section>
        )}

        {tab === "mood" && !data && (
          <div className="examples">
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" className="chip" onClick={() => run(ex)}>{ex}</button>
            ))}
          </div>
        )}

        {!ready && (
          <p className="status">
            <span className="spinner" aria-hidden />
            검색 모델을 준비하고 있어요{modelProgress! > 0 ? ` ${Math.round(modelProgress!)}%` : ""} · 처음 한 번만 걸려요
          </p>
        )}

        {error && <p className="error">{error}</p>}

        {tab === "map" && ready && (
          <>
            {data && <p className="map-caption">{heading ?? <>‘{data.query}’</>} 결과 {results.length}편을 지도에 표시했어요</p>}
            <MoodMap highlight={results.map((m) => ({ id: m.id, title: m.title }))} onPick={openById} />
          </>
        )}

        {showResults && (
          <div className="toolbar">
            <div className="interpreted">
              {heading ? (
                <span className="heading">{heading}</span>
              ) : it && it.matched.length > 0 ? (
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

        {showResults && hasExtras && (
          <div className="tuners">
            {SLIDERS.map((s) => (
              <label key={s.key} className="tuner">
                <span className={tune[s.key] < 0 ? "on" : ""}>{s.left}</span>
                <input
                  type="range" min={-1} max={1} step={0.5} value={tune[s.key]}
                  onChange={(e) => changeTune({ ...tune, [s.key]: Number(e.target.value) })}
                  aria-label={`${s.left} ↔ ${s.right}`}
                />
                <span className={tune[s.key] > 0 ? "on" : ""}>{s.right}</span>
              </label>
            ))}
            {(tune.bright !== 0 || tune.tense !== 0) && (
              <button type="button" className="reset" onClick={() => changeTune({ bright: 0, tense: 0 })}>초기화</button>
            )}
          </div>
        )}

        {showResults && loading && !top && (
          <section className="grid">
            {Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton" />)}
          </section>
        )}

        {showResults && results.length === 0 && !loading && (
          <p className="empty">조건에 맞는 영화를 찾지 못했어요. 연도 조건을 풀거나 다른 표현으로 적어 보세요.</p>
        )}

        {showResults && top && (
          <div className={loading ? "dim" : ""}>
            <button type="button" className="feature" onClick={() => setOpen(top)}>
              {top.poster_path
                ? <img src={poster(top.poster_path, "w500")} alt={`${top.title} 포스터`} />
                : <div className="noposter">{top.title}</div>}
              <div className="feature-body">
                <span className="eyebrow">{data?.kind === "search" ? "가장 잘 어울리는 영화" : "가장 가까운 영화"}</span>
                <h2>{top.title}</h2>
                <p className="meta">
                  {top.year} · {top.genres.slice(0, 3).join(", ")}
                  {top.vote_average ? <> · <span className="star">★</span> {top.vote_average.toFixed(1)}</> : null}
                </p>
                {top.mood_tags.length > 0 && (
                  <div className="tags">
                    {orderedTags(top, 6).map(({ tag, hit }) => <span key={tag} className={hit ? "tag hit" : "tag"}>{tag}</span>)}
                  </div>
                )}
                {top.why && top.why.length > 0 && <p className="why">검색어와 맞은 분위기: {top.why.join(" · ")}</p>}
                <p className="mood-text">{top.mood || top.overview}</p>
              </div>
            </button>

            {rest.length > 0 && (
              <section className="grid">
                {rest.map((m, i) => (
                  <button key={m.id} type="button" className="card" onClick={() => setOpen(m)}>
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
                      <div className="tags">
                        {orderedTags(m, 3).map(({ tag, hit }) => <span key={tag} className={hit ? "tag hit" : "tag"}>{tag}</span>)}
                      </div>
                    )}
                  </button>
                ))}
              </section>
            )}
          </div>
        )}

        <footer>
          {mode === "browser" ? "검색은 서버 없이 이 브라우저 안에서 실행돼요. " : ""}
          영화 정보와 포스터는 <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">TMDB</a>에서 가져왔어요.
          This product uses the TMDB API but is not endorsed or certified by TMDB.
          {" · "}<a href="https://github.com/Nymos-OS/gyeol" target="_blank" rel="noreferrer">GitHub</a>
        </footer>
      </main>

      {open && explore && (
        <MovieModal
          movie={open}
          onClose={() => setOpen(null)}
          onOpen={setOpen}
          onShowSimilar={showSimilar}
          onBlend={addToBlend}
        />
      )}
    </>
  );
}

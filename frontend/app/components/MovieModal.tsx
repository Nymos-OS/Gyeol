"use client";

import { useEffect, useState } from "react";

import { similarTo } from "../../lib/searchClient";
import type { Movie } from "../../lib/types";
import { orderedTags, poster, tmdb } from "./util";

type Props = {
  movie: Movie;
  onClose: () => void;
  onOpen: (m: Movie) => void;
  onShowSimilar: (m: Movie) => void;
  onBlend: (m: Movie) => void;
};

/** 영화 상세 + 결이 비슷한 영화. 비슷한 영화를 누르면 그 영화로 넘어가며 꼬리 물기 탐색 */
export default function MovieModal({ movie, onClose, onOpen, onShowSimilar, onBlend }: Props) {
  const [similar, setSimilar] = useState<Movie[] | null>(null);

  useEffect(() => {
    setSimilar(null);
    let alive = true;
    similarTo([movie.id], { k: 8 })
      .then((r) => alive && setSimilar(r.results))
      .catch(() => alive && setSimilar([]));
    return () => { alive = false; };
  }, [movie.id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={movie.title} onClick={(e) => e.stopPropagation()}>
        <button type="button" className="modal-close" onClick={onClose} aria-label="닫기">×</button>
        <div className="modal-head">
          {movie.poster_path
            ? <img src={poster(movie.poster_path, "w342")} alt={`${movie.title} 포스터`} />
            : <div className="noposter">{movie.title}</div>}
          <div>
            <h2>{movie.title}</h2>
            <p className="meta">
              {movie.year} · {movie.genres.slice(0, 3).join(", ")}
              {movie.vote_average ? <> · <span className="star">★</span> {movie.vote_average.toFixed(1)}</> : null}
            </p>
            <div className="tags">
              {orderedTags(movie, 8).map(({ tag, hit }) => <span key={tag} className={hit ? "tag hit" : "tag"}>{tag}</span>)}
            </div>
            <p className="mood-text">{movie.mood}</p>
            {movie.overview && <p className="overview">{movie.overview}</p>}
            <div className="modal-actions">
              <button type="button" className="btn primary" onClick={() => onShowSimilar(movie)}>결이 비슷한 영화 더 보기</button>
              <button type="button" className="btn" onClick={() => onBlend(movie)}>다른 영화와 섞기</button>
              <a className="btn ghost" href={tmdb(movie.id)} target="_blank" rel="noreferrer">TMDB ↗</a>
            </div>
          </div>
        </div>

        <h3 className="section-title">결이 비슷한 영화</h3>
        <div className="strip">
          {similar === null
            ? Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton" />)
            : similar.map((m) => (
              <button key={m.id} type="button" className="mini" onClick={() => onOpen(m)} title={m.mood}>
                {m.poster_path ? <img src={poster(m.poster_path, "w185")} alt="" loading="lazy" /> : <div className="noposter">{m.title}</div>}
                <span>{m.title}</span>
              </button>
            ))}
        </div>
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";

import { lookup, type TitleHit } from "../../lib/searchClient";
import { poster } from "./util";

type Props = { value: TitleHit | null; onChange: (v: TitleHit | null) => void; placeholder: string };

/** 영화 제목 자동완성 */
export default function TitlePicker({ value, onChange, placeholder }: Props) {
  const [text, setText] = useState("");
  const [hits, setHits] = useState<TitleHit[]>([]);
  const [active, setActive] = useState(0);

  useEffect(() => {
    if (!text.trim()) return setHits([]);
    let alive = true;
    const t = setTimeout(() => lookup(text).then((h) => alive && (setHits(h), setActive(0))), 120);
    return () => { alive = false; clearTimeout(t); };
  }, [text]);

  function pick(h: TitleHit) {
    onChange(h);
    setText("");
    setHits([]);
  }

  if (value) {
    return (
      <div className="slot filled">
        {value.poster_path ? <img src={poster(value.poster_path, "w185")} alt="" /> : <div className="noposter" />}
        <div className="slot-body">
          <strong>{value.title}</strong>
          <span>{value.year}</span>
        </div>
        <button type="button" className="slot-clear" onClick={() => onChange(null)} aria-label={`${value.title} 빼기`}>×</button>
      </div>
    );
  }

  return (
    <div className="slot">
      <input
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, hits.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          if (e.key === "Enter" && hits[active]) { e.preventDefault(); pick(hits[active]); }
        }}
        placeholder={placeholder}
        aria-label={placeholder}
      />
      {hits.length > 0 && (
        <ul className="suggest" role="listbox">
          {hits.map((h, i) => (
            <li key={h.id} role="option" aria-selected={i === active}>
              <button type="button" className={i === active ? "on" : ""} onMouseDown={(e) => { e.preventDefault(); pick(h); }}>
                {h.poster_path ? <img src={poster(h.poster_path, "w92")} alt="" /> : <span className="noimg" />}
                <span>{h.title}</span>
                <em>{h.year}</em>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

"use client";
/** 방문 기록 보기. 주소는 /visits, Vercel 에 넣어 둔 LOG_VIEW_KEY 를 입력하면 보인다. */
import { FormEvent, useEffect, useState } from "react";

type Row = { t: number; kind: string; q: string; ref: string; country: string; city: string; device: string; vid: string };

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const KIND: Record<string, string> = { visit: "방문", search: "검색", similar: "비슷한 영화" };
const fmt = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
});

function refName(ref: string): string {
  if (!ref) return "";
  try {
    return new URL(ref).hostname.replace(/^www\./, "");
  } catch {
    return ref;
  }
}

export default function Visits() {
  const [key, setKey] = useState("");
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState("");

  async function load(k: string) {
    setError("");
    const r = await fetch(`${BASE}/api/visits?key=${encodeURIComponent(k)}`, { cache: "no-store" });
    const data = await r.json();
    if (!r.ok) {
      setRows(null);
      setError(data.error ?? "불러오지 못했어요");
      return;
    }
    localStorage.setItem("gyeol-log-key", k);
    setRows(data.rows);
  }

  useEffect(() => {
    const saved = localStorage.getItem("gyeol-log-key");
    if (saved) {
      setKey(saved);
      load(saved);
    }
  }, []);

  function submit(e: FormEvent) {
    e.preventDefault();
    load(key);
  }

  const visitors = rows ? new Set(rows.map((r) => r.vid).filter(Boolean)).size : 0;

  return (
    <main className="visits">
      <h1>방문 기록</h1>
      <form onSubmit={submit}>
        <input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="보기 키" />
        <button type="submit">보기</button>
      </form>
      {error && <p className="error">{error}</p>}
      {rows && (
        <>
          <p className="hint">최근 {rows.length}건 · 방문자(브라우저) {visitors}명 · 한국 시간</p>
          <table>
            <thead>
              <tr><th>시각</th><th>종류</th><th>검색어</th><th>유입</th><th>지역</th><th>기기</th><th>방문자</th></tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td>{fmt.format(r.t)}</td>
                  <td>{KIND[r.kind] ?? r.kind}</td>
                  <td>{r.q}</td>
                  <td>{refName(r.ref)}</td>
                  <td>{[r.city, r.country].filter(Boolean).join(", ")}</td>
                  <td>{r.device}</td>
                  <td>{r.vid}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </main>
  );
}

"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { mapPoints } from "../../lib/searchClient";
import type { MapPoint } from "../../lib/types";

type Props = { highlight: { id: number; title: string }[]; onPick: (id: number) => void };

// 밝음 축을 diverging 색으로: 어두운 분위기(파랑) - 중립(회색) - 밝은 분위기(호박색)
const DARK = [91, 141, 239];
const MID = [74, 74, 80];
const BRIGHT = [232, 184, 92];
function color(b: number): string {
  const [a, c] = b < 0 ? [MID, DARK] : [MID, BRIGHT];
  const t = Math.min(1, Math.abs(b));
  const mix = a.map((v, i) => Math.round(v + (c[i] - v) * t));
  return `rgb(${mix.join(",")})`;
}

const PAD = 18;

/** 4,000편을 벡터가 가까운 것끼리 모이도록 2D 에 펼친 지도 (UMAP, export_extras.py) */
export default function MoodMap({ highlight, onPick }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [points, setPoints] = useState<MapPoint[] | null>(null);
  const [size, setSize] = useState({ w: 800, h: 520 });
  const [hover, setHover] = useState<{ p: MapPoint; x: number; y: number } | null>(null);
  const hi = useMemo(() => new Map(highlight.map((h, i) => [h.id, i])), [highlight]);

  useEffect(() => { mapPoints().then(setPoints).catch(() => setPoints([])); }, []);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      const w = e.contentRect.width;
      setSize({ w, h: Math.round(Math.min(640, Math.max(360, w * 0.62))) });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const px = (p: MapPoint) => [PAD + p.x * (size.w - 2 * PAD), PAD + (1 - p.y) * (size.h - 2 * PAD)];

  useEffect(() => {
    const c = canvas.current;
    if (!c || !points) return;
    const dpr = window.devicePixelRatio || 1;
    c.width = size.w * dpr;
    c.height = size.h * dpr;
    const g = c.getContext("2d")!;
    g.scale(dpr, dpr);
    g.clearRect(0, 0, size.w, size.h);
    const dim = hi.size > 0;
    g.globalAlpha = dim ? 0.35 : 0.85;
    for (const p of points) {
      if (hi.has(p.id)) continue;
      const [x, y] = px(p);
      g.fillStyle = color(p.bright);
      g.beginPath();
      g.arc(x, y, 2.2, 0, Math.PI * 2);
      g.fill();
    }
    // 검색 결과: 크게, 표면색 테두리, 상위 몇 편은 이름까지
    g.globalAlpha = 1;
    const shown = points.filter((p) => hi.has(p.id)).sort((a, b) => hi.get(b.id)! - hi.get(a.id)!);
    for (const p of shown) {
      const [x, y] = px(p);
      g.fillStyle = color(p.bright);
      g.strokeStyle = "#f2efe9";
      g.lineWidth = 2;
      g.beginPath();
      g.arc(x, y, 6, 0, Math.PI * 2);
      g.fill();
      g.stroke();
    }
    g.font = "600 12px Pretendard, system-ui, sans-serif";
    g.textBaseline = "middle";
    // 순위 높은 영화부터 이름을 붙이고, 이미 붙인 이름과 겹치면 건너뛴다
    const boxes: [number, number, number, number][] = [];
    const ordered = [...shown].sort((a, b) => hi.get(a.id)! - hi.get(b.id)!).slice(0, 8);
    for (const p of ordered) {
      const [x, y] = px(p);
      const left = x > size.w - 140;
      const w = g.measureText(p.title).width + 14;
      const box: [number, number, number, number] = [left ? x - w : x, y - 9, left ? x : x + w, y + 9];
      if (boxes.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
      boxes.push(box);
      g.textAlign = left ? "right" : "left";
      g.lineWidth = 4;
      g.strokeStyle = "rgba(11,11,13,.9)";
      g.strokeText(p.title, x + (left ? -10 : 10), y);
      g.fillStyle = "#f2efe9";
      g.fillText(p.title, x + (left ? -10 : 10), y);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [points, size, hi]);

  function nearest(e: React.MouseEvent): MapPoint | null {
    if (!points) return null;
    const r = canvas.current!.getBoundingClientRect();
    const mx = e.clientX - r.left;
    const my = e.clientY - r.top;
    let best: MapPoint | null = null;
    let bd = 12 * 12; // 점보다 넓게 잡히도록
    for (const p of points) {
      const [x, y] = px(p);
      const d = (x - mx) ** 2 + (y - my) ** 2;
      if (d < bd) { bd = d; best = p; }
    }
    return best;
  }

  return (
    <div className="map-wrap" ref={wrap}>
      <div className="map-legend">
        <span>어두운 분위기</span>
        <i className="ramp" aria-hidden />
        <span>밝은 분위기</span>
        <span className="map-note">가까운 점일수록 결이 비슷해요 · 점을 누르면 영화 정보</span>
      </div>
      {points === null && <div className="skeleton map-skeleton" style={{ height: size.h }} />}
      {points?.length === 0 && <p className="empty">지도 데이터가 아직 없어요.</p>}
      <canvas
        ref={canvas}
        style={{ width: size.w, height: size.h, display: points?.length ? "block" : "none" }}
        onMouseMove={(e) => {
          const p = nearest(e);
          const r = canvas.current!.getBoundingClientRect();
          setHover(p ? { p, x: e.clientX - r.left, y: e.clientY - r.top } : null);
        }}
        onMouseLeave={() => setHover(null)}
        onClick={(e) => { const p = nearest(e); if (p) onPick(p.id); }}
        role="img"
        aria-label="영화 분위기 지도. 비슷한 분위기의 영화가 가까이 모여 있어요."
      />
      {hover && (
        <div className="map-tip" style={{ left: hover.x, top: hover.y }}>
          <strong>{hover.p.title}</strong> <span>{hover.p.year}</span>
        </div>
      )}
    </div>
  );
}

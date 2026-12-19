/**
 * 방문·검색 한 건을 기록한다. IP 는 저장하지 않는다 (시각, 종류, 검색어, 유입 경로, 나라·도시, 기기만).
 */
import { dbReady, ensureTable, LOG_MAX, sql } from "../../../lib/db";

const BOT = /bot|crawl|spider|slurp|preview|headless|lighthouse|vercel/i;

function device(ua: string): string {
  const os = /iphone|ipad/i.test(ua) ? "iOS" : /android/i.test(ua) ? "Android" : /mac os/i.test(ua) ? "Mac"
    : /windows/i.test(ua) ? "Windows" : /linux/i.test(ua) ? "Linux" : "기타";
  const browser = /edg\//i.test(ua) ? "Edge" : /samsungbrowser/i.test(ua) ? "삼성 인터넷" : /chrome|crios/i.test(ua) ? "Chrome"
    : /firefox|fxios/i.test(ua) ? "Firefox" : /safari/i.test(ua) ? "Safari" : "기타";
  return `${os} · ${browser}`;
}

const clip = (s: unknown, n: number) => (typeof s === "string" ? s.slice(0, n) : "");

export async function POST(req: Request) {
  const ua = req.headers.get("user-agent") ?? "";
  if (!dbReady || BOT.test(ua)) return new Response(null, { status: 204 });
  let body: Record<string, unknown> = {};
  try {
    body = await req.json();
  } catch {
    return new Response(null, { status: 400 });
  }
  const kind = body.kind === "search" ? "search" : body.kind === "similar" ? "similar" : "visit";
  const city = req.headers.get("x-vercel-ip-city");
  const e = {
    kind,
    q: clip(body.q, 200),
    ref: clip(body.ref, 200),
    country: req.headers.get("x-vercel-ip-country") ?? "",
    city: city ? decodeURIComponent(city) : "",
    device: device(ua),
    vid: clip(body.vid, 16), // 브라우저마다 무작위로 만든 방문자 번호 (같은 사람의 기록을 묶어 보려고)
  };
  try {
    await ensureTable();
    await sql!`INSERT INTO visits (kind, q, ref, country, city, device, vid)
      VALUES (${e.kind}, ${e.q}, ${e.ref}, ${e.country}, ${e.city}, ${e.device}, ${e.vid})`;
    // 가끔(약 100건에 한 번) 오래된 기록을 지워 최근 LOG_MAX 건만 남긴다
    if (Math.random() < 0.01) {
      await sql!`DELETE FROM visits WHERE id <= (SELECT max(id) FROM visits) - ${LOG_MAX}`;
    }
  } catch {
    // 기록 실패는 사이트 사용에 영향을 주지 않는다
  }
  return new Response(null, { status: 204 });
}

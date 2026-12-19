/**
 * 방문·검색 한 건을 기록한다. IP 는 저장하지 않는다 (시각, 종류, 검색어, 유입 경로, 나라·도시, 기기만).
 */
import { LOG_KEY, LOG_MAX, redis, redisReady } from "../../../lib/redis";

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
  if (!redisReady || BOT.test(ua)) return new Response(null, { status: 204 });
  let body: Record<string, unknown> = {};
  try {
    body = await req.json();
  } catch {
    return new Response(null, { status: 400 });
  }
  const kind = body.kind === "search" ? "search" : body.kind === "similar" ? "similar" : "visit";
  const city = req.headers.get("x-vercel-ip-city");
  const entry = {
    t: Date.now(),
    kind,
    q: clip(body.q, 200),
    ref: clip(body.ref, 200),
    country: req.headers.get("x-vercel-ip-country") ?? "",
    city: city ? decodeURIComponent(city) : "",
    device: device(ua),
    vid: clip(body.vid, 16), // 브라우저마다 무작위로 만든 방문자 번호 (같은 사람의 기록을 묶어 보려고)
  };
  try {
    await redis([["LPUSH", LOG_KEY, JSON.stringify(entry)], ["LTRIM", LOG_KEY, 0, LOG_MAX - 1]]);
  } catch {
    // 기록 실패는 사이트 사용에 영향을 주지 않는다
  }
  return new Response(null, { status: 204 });
}

/**
 * 방문 기록 저장소: Upstash Redis (Vercel Storage 에서 만들면 환경 변수가 자동으로 들어온다).
 * SDK 없이 REST API 로 부른다. 환경 변수가 없으면 기록 기능만 조용히 꺼진다.
 */
const URL = process.env.KV_REST_API_URL ?? process.env.UPSTASH_REDIS_REST_URL;
const TOKEN = process.env.KV_REST_API_TOKEN ?? process.env.UPSTASH_REDIS_REST_TOKEN;

export const redisReady = Boolean(URL && TOKEN);

export async function redis(commands: (string | number)[][]): Promise<{ result: unknown }[]> {
  const r = await fetch(`${URL}/pipeline`, {
    method: "POST",
    headers: { Authorization: `Bearer ${TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(commands.map((c) => c.map(String))),
    cache: "no-store",
  });
  if (!r.ok) throw new Error(`redis ${r.status}`);
  return r.json();
}

export const LOG_KEY = "gyeol:visits";
export const LOG_MAX = 20000; // 최근 2만 건만 보관 (오래된 것부터 지운다)

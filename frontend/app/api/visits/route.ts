/** 방문 기록 보기 (/visits 화면에서 부른다). Vercel 환경 변수 LOG_VIEW_KEY 와 같은 키를 줘야 한다. */
import { LOG_KEY, redis, redisReady } from "../../../lib/redis";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const key = new URL(req.url).searchParams.get("key") ?? "";
  if (!process.env.LOG_VIEW_KEY || key !== process.env.LOG_VIEW_KEY) {
    return Response.json({ error: "키가 맞지 않아요" }, { status: 401 });
  }
  if (!redisReady) return Response.json({ error: "저장소(Upstash Redis)가 연결되지 않았어요" }, { status: 503 });
  const [res] = await redis([["LRANGE", LOG_KEY, 0, 1999]]);
  const rows = (res.result as string[]).map((s) => JSON.parse(s));
  return Response.json({ rows });
}

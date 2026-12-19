/** 방문 기록 보기 (/visits 화면에서 부른다). Vercel 환경 변수 LOG_VIEW_KEY 와 같은 키를 줘야 한다. */
import { dbReady, ensureTable, sql } from "../../../lib/db";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const key = new URL(req.url).searchParams.get("key") ?? "";
  if (!process.env.LOG_VIEW_KEY || key !== process.env.LOG_VIEW_KEY) {
    return Response.json({ error: "키가 맞지 않아요" }, { status: 401 });
  }
  if (!dbReady) return Response.json({ error: "저장소(Neon Postgres)가 연결되지 않았어요" }, { status: 503 });
  await ensureTable();
  const rows = await sql!`SELECT (extract(epoch FROM t) * 1000)::float8 AS t, kind, q, ref, country, city, device, vid
    FROM visits ORDER BY id DESC LIMIT 2000`;
  return Response.json({ rows });
}

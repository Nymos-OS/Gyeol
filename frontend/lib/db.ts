/**
 * 방문 기록 저장소: Neon Postgres 무료 플랜 (Vercel Storage 에서 만들면 DATABASE_URL 이 자동으로 들어온다).
 * HTTP 로 질의하는 드라이버라 서버리스 함수에서 연결 관리가 필요 없다. 환경 변수가 없으면 기록 기능만 꺼진다.
 */
import { neon } from "@neondatabase/serverless";

// 연결 이름(접두어)을 붙여 연결해도 찾도록 STORAGE_ 도 본다
const URL = process.env.DATABASE_URL ?? process.env.POSTGRES_URL
  ?? process.env.STORAGE_DATABASE_URL ?? process.env.STORAGE_POSTGRES_URL;
export const dbReady = Boolean(URL);
export const sql = URL ? neon(URL) : null;

export const LOG_MAX = 20000; // 최근 2만 건만 보관

let ensured: Promise<unknown> | null = null;
/** 처음 한 번 테이블을 만든다 (마이그레이션 도구 없이) */
export function ensureTable() {
  ensured ??= sql!`CREATE TABLE IF NOT EXISTS visits (
    id bigserial PRIMARY KEY,
    t timestamptz NOT NULL DEFAULT now(),
    kind text NOT NULL,
    q text, ref text, country text, city text, device text, vid text
  )`.catch((e) => {
    ensured = null; // 실패하면 다음 요청에서 다시 시도
    throw e;
  });
  return ensured;
}

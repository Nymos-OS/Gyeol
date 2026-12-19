/** 방문·검색 기록을 보낸다 (IP 는 저장 안 함). 실패해도 화면에는 영향이 없다. */
const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

function visitorId(): string {
  try {
    let id = localStorage.getItem("gyeol-vid");
    if (!id) {
      id = Math.random().toString(36).slice(2, 10);
      localStorage.setItem("gyeol-vid", id);
    }
    return id;
  } catch {
    return "";
  }
}

export function track(kind: "visit" | "search" | "similar", q = "") {
  if (typeof window === "undefined" || location.hostname === "localhost") return;
  const body = JSON.stringify({ kind, q, ref: kind === "visit" ? document.referrer : "", vid: visitorId() });
  fetch(`${BASE}/api/log`, { method: "POST", body, headers: { "Content-Type": "application/json" }, keepalive: true })
    .catch(() => undefined);
}

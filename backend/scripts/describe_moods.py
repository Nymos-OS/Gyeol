"""LLM 으로 영화마다 "보는 느낌" 설명을 만든다. 결과는 data/moods.jsonl (이어서 실행 가능).

줄거리와 리뷰는 '무슨 일이 일어나는지'를 주로 말해서 분위기 검색에 약하다.
그래서 영화마다 톤, 속도, 여운, 어울리는 상황을 짧게 써 두고 그 문장을 함께 임베딩한다.

실행 (backend 폴더에서):
  python -m scripts.describe_moods --limit 20   # 먼저 20편만 해서 결과와 비용 확인
  python -m scripts.describe_moods              # 나머지 전부
"""
import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import anthropic

from cinemood.config import LLM_MODEL, MOODS_PATH, MOVIES_PATH

# 100만 토큰당 달러 (입력, 출력). 비용 추정용
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}

SYSTEM = """너는 영화의 '분위기'를 설명하는 큐레이터야.
주어진 영화 정보(와 네가 이 영화에 대해 알고 있는 것)를 바탕으로, 이 영화를 볼 때 어떤 느낌인지 한국어로 써 줘.
이 설명은 "비 오는 날 혼자 보기 좋은 잔잔한 영화" 같은 검색에 쓰이니, 영화마다 다른 점이 드러나야 해.

형식:
분위기: (2~3문장, '~다'로 끝나는 평서문. 톤의 밝기(밝은/어두운), 속도(느긋한/빠른), 강도(잔잔한/자극적인), 보고 난 뒤의 기분을 구체적으로. 줄거리 요약과 스포일러는 쓰지 마.)
태그: (짧은 한국어 단어 8개를 쉼표로. 앞의 5개는 감정 톤, 뒤의 3개 이하는 어울리는 상황.)

지킬 것:
- 날씨나 계절(비, 눈, 여름 등)은 영화 속에서 실제로 두드러질 때만 써. 분위기를 꾸미려고 지어내지 마.
- 상황 태그는 그 상황에서 사람들이 기대하는 기분과 영화의 톤이 맞을 때만 붙여. 예: '비 오는 날'과 '혼자 보기 좋은'은 잔잔하거나 촉촉한 감성의 영화에, '친구와 보기 좋은'은 가볍거나 신나는 영화에. 어둡고 자극적인 영화에는 '잠 못 드는 밤'처럼 그 톤에 맞는 상황을 붙여.
- '여운이 남는다', '몰입감' 같은 말은 거의 모든 영화에 해당하니 그 영화만의 특징일 때만 써.
- 다른 말은 덧붙이지 마."""


def prompt(m: dict) -> str:
    reviews = "\n".join(f"- {r}" for r in m.get("reviews", [])[:3]) or "(없음)"
    return (
        f"제목: {m['title']} ({m.get('original_title', '')}, {m.get('year', '')})\n"
        f"장르: {', '.join(m.get('genres', []))}\n"
        f"줄거리: {m.get('overview', '')}\n"
        f"키워드: {', '.join(m.get('keywords', [])[:20])}\n"
        f"관객 리뷰 일부:\n{reviews}"
    )


def describe(client: anthropic.Anthropic, m: dict):
    response = client.beta.messages.create(
        model=LLM_MODEL,
        max_tokens=2000,
        output_config={"effort": "low"},  # 단순한 작업이라 생각을 짧게 해서 비용을 아낀다
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # 드물게 안전 필터에 걸리면 다른 모델이 대신 답한다
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt(m)}],
    )
    if response.stop_reason == "refusal":
        return None, response.usage
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return text, response.usage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="이번에 처리할 최대 편수 (0 = 전부)")
    ap.add_argument("--workers", type=int, default=8, help="동시에 보낼 요청 수")
    args = ap.parse_args()

    movies = [json.loads(line) for line in MOVIES_PATH.open(encoding="utf-8")]
    done = set()
    if MOODS_PATH.exists():
        done = {json.loads(line)["id"] for line in MOODS_PATH.open(encoding="utf-8")}
    todo = [m for m in movies if m["id"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"모델 {LLM_MODEL}: 이미 {len(done)}편 완료, 이번에 {len(todo)}편 처리")

    client = anthropic.Anthropic()  # ANTHROPIC_API_KEY 환경 변수(.env)를 읽는다
    lock = threading.Lock()
    tokens_in = tokens_out = 0
    failed = 0
    with MOODS_PATH.open("a", encoding="utf-8") as f, ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(describe, client, m): m for m in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            m = futures[fut]
            try:
                text, usage = fut.result()
            except anthropic.AuthenticationError:
                raise SystemExit("API 키가 올바르지 않아요. .env 의 ANTHROPIC_API_KEY 를 확인해 주세요.")
            except anthropic.APIStatusError as e:
                failed += 1
                print(f"  실패 ({e.status_code}): {m['title']} - 다시 실행하면 이어서 해요")
                continue
            except anthropic.APIConnectionError:
                failed += 1
                print(f"  연결 실패: {m['title']} - 다시 실행하면 이어서 해요")
                continue
            with lock:
                tokens_in += usage.input_tokens
                tokens_out += usage.output_tokens
                if text:
                    f.write(json.dumps({"id": m["id"], "mood": text}, ensure_ascii=False) + "\n")
                    f.flush()
                else:
                    failed += 1
            if i <= 3 and text:
                print(f"\n[{m['title']}]\n{text}\n")
            if i % 50 == 0 or i == len(todo):
                print(f"{i}/{len(todo)} 완료")

    pin, pout = PRICES.get(LLM_MODEL, (0, 0))
    cost = tokens_in / 1e6 * pin + tokens_out / 1e6 * pout
    print(f"\n토큰: 입력 {tokens_in:,} / 출력 {tokens_out:,}, 비용 약 ${cost:.2f}"
          + (f" (1편당 ${cost / len(todo):.4f}, 4,000편이면 약 ${cost / len(todo) * 4000:.0f})" if todo else ""))
    if failed:
        print(f"실패 {failed}편은 다시 실행하면 이어서 처리해요.")


if __name__ == "__main__":
    main()

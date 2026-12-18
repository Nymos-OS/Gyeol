"""검색 모델 학습용 '사람이 칠 법한 검색어'를 영화마다 만든다. 결과는 train/queries.jsonl (이어서 실행 가능).

지금 검색 모델(e5-small)은 일반 문장으로 학습된 모델이라 "속이 뻥 뚫리는", "먹먹한" 같은 표현과 영화를 잘 못 잇는다.
영화마다 검색어 4개를 만들어 (검색어, 영화) 쌍으로 모델을 더 학습시키면, 사전에 없는 표현에도 통하게 된다.

비용을 아끼려고 가장 싼 모델(Haiku)을 반값인 배치 방식으로 쓰고, 한 요청에 영화 10편씩 묶는다.

실행 (backend 폴더에서):
  python -m scripts.gen_queries --limit 100   # 먼저 100편만: 실제 비용과 결과 예시를 보여준다
  python -m scripts.gen_queries --all         # 나머지 전부 (100편 결과로 추정한 비용을 먼저 보여준다)

배치는 보통 몇 분, 길면 1시간쯤 걸린다. 창을 닫아도 배치는 계속 돌아가니
다시 같은 명령을 실행하면 이어서 결과를 받아온다.
"""
import argparse
import json
import time

import anthropic
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

from gyeol.config import ROOT, STATIC_DIR

MODEL = "claude-haiku-5-5"
PRICE_IN, PRICE_OUT = 0.10 / 2, 0.50 / 2  # 100만 토큰당 달러, 배치 50% 할인 반영
PER_REQUEST = 10
OUT_DIR = ROOT / "train"
OUT = OUT_DIR / "queries.jsonl"
PENDING = OUT_DIR / "pending_batch.json"  # 아직 결과를 안 받은 배치 ID 와 요청별 영화 ID
COST_LOG = OUT_DIR / "cost.json"

SYSTEM = """너는 영화 추천 서비스의 검색 로그를 흉내 내는 사람이야.
영화마다, 이 영화를 찾고 싶은 사람이 검색창에 실제로 칠 법한 한국어 검색어 4개를 써 줘.

4개는 각각 이런 식으로 달라야 해:
1. 상황이나 기분: 언제, 어떤 마음일 때 보고 싶은지 ("야근하고 지친 날 아무 생각 없이 볼 영화")
2. 보고 난 느낌이나 분위기: ("보고 나서 한참 먹먹한 영화", "끝까지 숨 막히게 쫄리는")
3. 소재나 이야기: 줄거리를 일반적인 말로 ("가짜 인생을 살고 있다는 걸 알게 되는 이야기")
4. 짧은 키워드형: 3~6단어 ("잔잔한 가족 드라마", "통쾌한 복수극")

지킬 것:
- 제목, 인물 이름, 배우, 감독, 시리즈 이름, 고유한 지명은 절대 쓰지 마. 그걸 모르는 사람이 찾는 검색어여야 해.
- 이 영화에 꽤 잘 맞되, 비슷한 다른 영화들도 함께 걸릴 만한 자연스러운 표현으로. 너무 줄거리를 그대로 옮기지 마.
- 말투는 실제 검색처럼 짧고 구어체로. 반말, 줄임말, "~할 때 보는 영화", "~한 거" 같은 표현 섞어도 좋아.
- 영화마다 표현을 다양하게. 같은 문구를 여러 영화에 반복하지 마.

출력은 JSON 하나만. 키는 영화 번호(문자열), 값은 검색어 4개 배열:
{"0": ["...", "...", "...", "..."], "1": [...]}"""


def describe(i: int, m: dict) -> str:
    tags = ", ".join(m.get("mood_tags", []))
    return (
        f"[{i}] 장르: {', '.join(m.get('genres', []))} / {m.get('year', '')}\n"
        f"줄거리: {m.get('overview', '')}\n"
        f"분위기: {m.get('mood', '')}\n"
        f"태그: {tags}"
    )


def request_for(n: int, chunk: list[dict]) -> Request:
    body = "\n\n".join(describe(i, m) for i, m in enumerate(chunk))
    return Request(
        custom_id=f"c{n}",  # 64자 제한이 있어서 번호만 쓰고, 영화 ID 는 PENDING 파일에 둔다
        params=MessageCreateParamsNonStreaming(
            model=MODEL,
            max_tokens=4000,
            thinking={"type": "disabled"},  # 생각 토큰을 안 써서 비용을 아낀다
            output_config={"effort": "low"},
            system=SYSTEM,
            messages=[{"role": "user", "content": body}],
        ),
    )


def parse(text: str, ids: list[int]) -> dict[int, list[str]]:
    start, end = text.find("{"), text.rfind("}")
    data = json.loads(text[start : end + 1])
    out = {}
    for k, qs in data.items():
        if k.isdigit() and int(k) < len(ids) and isinstance(qs, list):
            qs = [q.strip() for q in qs if isinstance(q, str) and q.strip()]
            if qs:
                out[ids[int(k)]] = qs[:4]
    return out


def collect(client: anthropic.Anthropic, pending: dict) -> tuple[int, float]:
    batch_id, chunk_ids = pending["batch"], pending["chunks"]
    while True:
        batch = client.messages.batches.retrieve(batch_id)
        if batch.processing_status == "ended":
            break
        c = batch.request_counts
        print(f"  처리 중... 완료 {c.succeeded + c.errored}/{c.processing + c.succeeded + c.errored + c.canceled + c.expired}"
              " (창을 닫아도 돼요. 다시 실행하면 이어서 받아와요)")
        time.sleep(30)

    tokens_in = tokens_out = films = 0
    examples = []
    with OUT.open("a", encoding="utf-8") as f:
        for result in client.messages.batches.results(batch_id):
            if result.result.type != "succeeded":
                continue
            msg = result.result.message
            tokens_in += msg.usage.input_tokens
            tokens_out += msg.usage.output_tokens
            ids = chunk_ids[int(result.custom_id[1:])]
            text = "".join(b.text for b in msg.content if b.type == "text")
            try:
                got = parse(text, ids)
            except (json.JSONDecodeError, ValueError):
                continue
            for mid, qs in got.items():
                f.write(json.dumps({"id": mid, "queries": qs}, ensure_ascii=False) + "\n")
                films += 1
                if len(examples) < 3:
                    examples.append(qs)
    cost = tokens_in / 1e6 * PRICE_IN + tokens_out / 1e6 * PRICE_OUT
    log = json.loads(COST_LOG.read_text()) if COST_LOG.exists() else {"films": 0, "cost": 0.0}
    log = {"films": log["films"] + films, "cost": round(log["cost"] + cost, 4)}
    COST_LOG.write_text(json.dumps(log))
    PENDING.unlink(missing_ok=True)
    print("\n예시:")
    for qs in examples:
        print("  " + " / ".join(qs))
    print(f"\n이번 배치: {films}편, 토큰 입력 {tokens_in:,} / 출력 {tokens_out:,}, 비용 약 ${cost:.3f}")
    print(f"지금까지 합계: {log['films']}편, 약 ${log['cost']:.3f}")
    return films, cost


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--limit", type=int, help="이번에 처리할 편수 (먼저 100편으로 비용 확인)")
    g.add_argument("--all", action="store_true", help="남은 영화 전부")
    args = ap.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    client = anthropic.Anthropic()  # .env 의 ANTHROPIC_API_KEY 를 읽는다

    try:
        if PENDING.exists():
            print("지난번에 보낸 배치 결과를 받아올게요.")
            collect(client, json.loads(PENDING.read_text()))
            return

        movies = json.loads((STATIC_DIR / "movies.json").read_text(encoding="utf-8"))
        done = {json.loads(line)["id"] for line in OUT.open(encoding="utf-8")} if OUT.exists() else set()
        todo = [m for m in movies if m["id"] not in done]
        if args.limit:
            todo = todo[: args.limit]
        if not todo:
            print(f"전부 끝났어요 ({len(done)}편). train/queries.jsonl 을 커밋해서 올려 주세요.")
            return

        if args.all:
            log = json.loads(COST_LOG.read_text()) if COST_LOG.exists() else None
            if not log or not log["films"]:
                raise SystemExit("먼저 --limit 100 으로 비용을 확인해 주세요.")
            est = log["cost"] / log["films"] * len(todo)
            print(f"남은 {len(todo)}편, 예상 비용 약 ${est:.2f}")
            if input("진행할까요? (y/n) ").strip().lower() != "y":
                return

        chunks = [todo[i : i + PER_REQUEST] for i in range(0, len(todo), PER_REQUEST)]
        batch = client.messages.batches.create(requests=[request_for(n, c) for n, c in enumerate(chunks)])
        pending = {"batch": batch.id, "chunks": [[m["id"] for m in c] for c in chunks]}
        PENDING.write_text(json.dumps(pending))
        print(f"{len(todo)}편을 요청 {len(chunks)}개로 보냈어요. 결과를 기다리는 중...")
        collect(client, pending)
    except anthropic.AuthenticationError:
        raise SystemExit("API 키가 올바르지 않아요. .env 의 ANTHROPIC_API_KEY 를 확인해 주세요.")


if __name__ == "__main__":
    main()

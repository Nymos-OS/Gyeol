"""학습한 모델(data/e5-gyeol)을 브라우저용으로 내보내고, 영화 벡터를 그 모델로 다시 만든다.

1. ONNX 로 변환 후 int8 양자화 → data/e5-gyeol-onnx/ (Transformers.js 가 읽는 폴더 구조)
2. 사이트에 함께 올린다: frontend/public/models/<이름>/ . 모델 파일(118MB)은 GitHub 의 파일당 100MB 제한 때문에
   40MB 조각으로 나눠 두고, 브라우저(search.worker.ts)가 조각을 받아 이어 붙인다. 외부 서비스 가입이 필요 없다.
3. frontend/public/index/vectors.bin 을 새 모델로 다시 계산하고 config.json 의 model 을 바꾼다.

실행 (backend 폴더에서):
  python -m scripts.export_finetuned --name e5-gyeol
모델을 바꿔 다시 올릴 땐 이름도 바꿔야(e5-gyeol-2 등) 방문자 브라우저 캐시에 남은 옛 모델을 안 쓴다.
"""
import argparse
import json
import shutil

import numpy as np

from gyeol.config import DATA_DIR, ROOT, STATIC_DIR
from scripts.finetune import MAX_LEN, OUT_DIR, embed_movies, load_movies

ONNX_DIR = DATA_DIR / "e5-gyeol-onnx"
PART_BYTES = 40_000_000
SIM_STD = 0.016  # 개발셋에서 고른 값 (0.008~0.035 를 비교)


def export_onnx():
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import AutoModel, AutoTokenizer

    (ONNX_DIR / "onnx").mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(OUT_DIR)
    model = AutoModel.from_pretrained(OUT_DIR).eval()
    enc = tok(["query: 테스트"], return_tensors="pt")
    enc["token_type_ids"] = torch.zeros_like(enc["input_ids"])  # Xenova 원본 모델과 입력 이름을 맞춘다
    fp32 = ONNX_DIR / "onnx" / "model.onnx"
    class Wrap(torch.nn.Module):  # 키워드 인자로만 받는 최신 transformers 를 위해 감싼다
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, input_ids, attention_mask, token_type_ids):
            return self.m(input_ids=input_ids, attention_mask=attention_mask,
                          token_type_ids=token_type_ids).last_hidden_state

    torch.onnx.export(
        Wrap(model), (enc["input_ids"], enc["attention_mask"], enc["token_type_ids"]), str(fp32),
        input_names=["input_ids", "attention_mask", "token_type_ids"], output_names=["last_hidden_state"],
        dynamic_axes={n: {0: "batch", 1: "seq"} for n in ["input_ids", "attention_mask", "token_type_ids", "last_hidden_state"]},
        opset_version=17, dynamo=False,
    )
    quantize_dynamic(str(fp32), str(ONNX_DIR / "onnx" / "model_quantized.onnx"), weight_type=QuantType.QUInt8, per_channel=True)  # 채널별: 원본과 코사인 0.971 → 0.985
    fp32.unlink()  # 브라우저는 양자화 모델만 쓴다
    tok.save_pretrained(ONNX_DIR)
    model.config.save_pretrained(ONNX_DIR)
    for f in ONNX_DIR.iterdir():  # Transformers.js 에 필요 없는 파일 정리
        if f.name in ("sentencepiece.bpe.model",):
            f.unlink()
    shutil.copy(OUT_DIR / "README.md", ONNX_DIR / "README.md") if (OUT_DIR / "README.md").exists() else None
    size = (ONNX_DIR / "onnx" / "model_quantized.onnx").stat().st_size / 1e6
    print(f"ONNX q8 저장: {ONNX_DIR} ({size:.0f}MB)")


def publish(name: str) -> int:
    """사이트의 public/models/<name>/ 에 설정 파일과 모델 조각을 둔다. 조각 수를 돌려준다."""
    dest = ROOT / "frontend" / "public" / "models" / name
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "onnx").mkdir(parents=True)
    for f in ("config.json", "tokenizer.json", "tokenizer_config.json"):
        shutil.copy(ONNX_DIR / f, dest / f)
    data = (ONNX_DIR / "onnx" / "model_quantized.onnx").read_bytes()
    parts = (len(data) + PART_BYTES - 1) // PART_BYTES
    for i in range(parts):
        (dest / "onnx" / f"model_quantized.onnx.part{i}").write_bytes(data[i * PART_BYTES : (i + 1) * PART_BYTES])
    print(f"{dest} 에 조각 {parts}개")
    return parts


def export_vectors(repo: str, parts: int):
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(str(OUT_DIR))
    model.max_seq_length = MAX_LEN
    movies = load_movies()
    v = embed_movies(model, movies).astype(np.float32)
    q = np.clip(np.round(v * 127), -127, 127).astype(np.int8)
    (STATIC_DIR / "vectors.bin").write_bytes(q.tobytes())
    cfg = json.loads((STATIC_DIR / "config.json").read_text(encoding="utf-8"))
    cfg["model"] = repo
    cfg["model_parts"] = parts
    cfg["sim_std"] = SIM_STD
    cfg["expand_query"] = False  # 학습한 모델은 한국어 검색어를 그대로 넣는 게 개발셋에서 더 나았다
    (STATIC_DIR / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"벡터 {len(movies)}편 갱신, 모델 = {repo}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="e5-gyeol", help="사이트에 올릴 모델 이름 (public/models/<이름>)")
    ap.add_argument("--skip-onnx", action="store_true")
    args = ap.parse_args()
    if not args.skip_onnx:
        export_onnx()
    export_vectors(args.name, publish(args.name))


if __name__ == "__main__":
    main()

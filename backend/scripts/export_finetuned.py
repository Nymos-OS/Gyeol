"""학습한 모델(data/e5-gyeol)을 브라우저용으로 내보내고, 영화 벡터를 그 모델로 다시 만든다.

1. ONNX 로 변환 후 int8 양자화 → data/e5-gyeol-onnx/ (Transformers.js 가 읽는 폴더 구조)
   이 폴더를 Hugging Face 모델 저장소에 올리면 브라우저가 거기서 받아 간다.
2. frontend/public/index/vectors.bin 을 새 모델로 다시 계산하고 config.json 의 model 을 바꾼다.

실행 (backend 폴더에서):
  python -m scripts.export_finetuned --repo 사용자명/e5-gyeol
"""
import argparse
import json
import shutil

import numpy as np

from gyeol.config import DATA_DIR, STATIC_DIR
from scripts.finetune import MAX_LEN, OUT_DIR, embed_movies, load_movies

ONNX_DIR = DATA_DIR / "e5-gyeol-onnx"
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


def export_vectors(repo: str):
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(str(OUT_DIR))
    model.max_seq_length = MAX_LEN
    movies = load_movies()
    v = embed_movies(model, movies).astype(np.float32)
    q = np.clip(np.round(v * 127), -127, 127).astype(np.int8)
    (STATIC_DIR / "vectors.bin").write_bytes(q.tobytes())
    cfg = json.loads((STATIC_DIR / "config.json").read_text(encoding="utf-8"))
    cfg["model"] = repo
    cfg["sim_std"] = SIM_STD
    cfg["expand_query"] = False  # 학습한 모델은 한국어 검색어를 그대로 넣는 게 개발셋에서 더 나았다
    (STATIC_DIR / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"벡터 {len(movies)}편 갱신, 모델 = {repo}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="Hugging Face 모델 저장소 이름 (예: 사용자명/e5-gyeol)")
    ap.add_argument("--skip-onnx", action="store_true")
    args = ap.parse_args()
    if not args.skip_onnx:
        export_onnx()
    export_vectors(args.repo)


if __name__ == "__main__":
    main()

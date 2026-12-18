# 🎬 결 (gyeol)

> 영화의 **결**이 맞는 영화를 찾아드려요.

[![CI](https://github.com/Nymos-OS/gyeol/actions/workflows/ci.yml/badge.svg)](https://github.com/Nymos-OS/gyeol/actions/workflows/ci.yml)

**🔗 데모: https://gyeol-cinema.vercel.app** (서버 없이 브라우저에서 검색해요. 처음 접속 때 모델을 받느라 몇 초 걸려요)

> "비 오는 날 혼자 보기 좋은 잔잔한 영화"처럼 **분위기를 문장으로 적으면** 어울리는 영화를 찾아주는 시맨틱 검색 서비스

영화마다 줄거리, 키워드, 관객 리뷰, 그리고 LLM 이 쓴 "보는 느낌" 설명을 다국어 문장 임베딩으로 벡터화하고,
사용자의 문장과 의미가 가까운 영화를 벡터 DB에서 찾은 뒤 분위기·장르·평점으로 다시 정렬합니다.

<!-- 스크린샷: docs/screenshot.png 를 추가하고 아래 줄의 주석을 풀어 주세요 -->
<!-- ![검색 화면](docs/screenshot.png) -->

**검색 흐름**

1. 검색어에서 분위기 단어("잔잔", "비 오는", "혼자")를 해석하고 영어 분위기 표현을 덧붙여 임베딩
2. 벡터 DB 에서 의미가 가까운 후보 100편 검색
3. 분위기에 맞는 장르는 가산점, 어긋나는 장르(잔잔한데 공포)는 감점
4. 평점과 인지도로 소폭 보정해서 상위 12편 반환

## 구조

```
TMDB API ──collect──▶ data/movies.jsonl ──build_index──▶ Chroma (벡터 DB)
                                                             │
                  Next.js 검색 화면 ──▶ FastAPI /search ──────┘
                                         (질문 임베딩 → 최근접 검색)
```

| 영역 | 기술 |
|---|---|
| 데이터 | TMDB API (한국어 줄거리, 장르, 키워드, 관객 리뷰) + Claude 로 만든 영화별 분위기 설명 |
| 임베딩 | sentence-transformers, `BAAI/bge-m3` (가벼운 대안: `intfloat/multilingual-e5-small`) |
| 벡터 DB | Chroma (코사인 거리) |
| 백엔드 | FastAPI (로컬 개발, 평가용) |
| 브라우저 검색 | Transformers.js (WASM) + Web Worker |
| 프론트엔드 | Next.js (App Router) |

## 실행 방법

### 1. 준비
1. [TMDB](https://www.themoviedb.org/) 가입 → 설정 → API 에서 **API 읽기 액세스 토큰**을 발급받습니다.
2. 루트에서 `cp .env.example .env` 후 `TMDB_TOKEN` 을 채웁니다.

### 2. 백엔드
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m scripts.collect        # 영화 수집 (기본 200페이지 ≈ 4,000편)
python -m scripts.describe_moods # (선택) LLM 으로 영화별 분위기 설명 생성, ANTHROPIC_API_KEY 필요
python -m scripts.build_index    # 임베딩 + 벡터 DB 적재
python -m scripts.search_cli "비 오는 날 잔잔한 영화"   # 터미널에서 확인
uvicorn app.main:app --reload    # http://localhost:8000/docs
```

### 3. 프론트엔드
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev                      # http://localhost:3000
```

## 배포: 서버 없이 브라우저에서 검색

배포 사이트는 서버가 없습니다. 방문자 브라우저가 작은 임베딩 모델(`multilingual-e5-small`, 약 120MB, 처음 한 번만 받음)을
[Transformers.js](https://huggingface.co/docs/transformers.js) 로 Web Worker 안에서 돌리고,
미리 내보낸 영화 벡터(int8, 약 1.5MB)와 비교합니다. 분위기 해석과 재정렬 규칙은 파이썬과 같은 값을 `config.json` 으로 내보내 씁니다.
그래서 **사용자가 늘어도 서버 비용과 LLM 토큰 비용이 0** 입니다. LLM 은 색인을 만들 때 한 번만 썼습니다.

```
[색인 만들 때, 내 PC]  movies + LLM 분위기 설명 ─▶ e5-small 임베딩 ─▶ frontend/public/index/ (정적 파일)
[검색할 때, 방문자 브라우저]  질문 ─▶ 분위기 해석 ─▶ e5-small (WASM) ─▶ 코사인 유사도 ─▶ 장르·평점 재정렬
```

### 정적 색인 만들기 (PowerShell, backend 폴더)
```powershell
$env:EMBED_MODEL="intfloat/multilingual-e5-small"   # 이 창에서만 e5-small 사용
python -m scripts.build_index      # e5-small 색인 (bge-m3 색인과 따로 저장돼요)
python -m scripts.evaluate --sweep # bge-m3 와 품질 비교
python -m scripts.export_static    # frontend/public/index/ 에 내보내기
```

### Vercel 배포
1. 내보낸 `frontend/public/index/` 를 커밋하고 푸시합니다.
2. [Vercel](https://vercel.com) 에 GitHub 로 가입 → Add New Project → `gyeol` 선택
3. **Root Directory** 를 `frontend` 로 지정하고 Deploy. 환경 변수는 필요 없습니다.

로컬에서 `frontend/.env.local` 에 `NEXT_PUBLIC_API_URL` 이 있으면 FastAPI 서버(bge-m3)로, 없으면 배포 사이트처럼 브라우저 안에서 검색합니다.

## 평가

`eval/queries.json` 에 분위기 질문 25개와 각 질문의 정답 영화, 기대 장르, 나오면 안 되는 장르를 적어 두었습니다.
검색 방식 세 가지를 같은 질문으로 비교합니다.

| 방식 | 설명 |
|---|---|
| baseline | 질문 문장을 그대로 임베딩 |
| expand | 분위기 단어를 해석해 영어 분위기 표현을 덧붙임 |
| mood | expand + 장르 가산점/감점으로 재정렬 |
| rated | mood + 평점·인지도 가산점 (기본값) |

```bash
cd backend
python -m scripts.evaluate --details --sweep   # 결과는 eval/results.md
```

지표: Hit@10, Recall@10, MRR@10 (정답 영화 기준), 장르 일치율, 금지 장르 비율.

### 결과 (영화 3,999편, `BAAI/bge-m3`)

LLM 분위기 설명을 문서에 넣기 전과 후:

| 방식 | Hit@10 | Recall@10 | MRR@10 | 장르 일치율 | 금지 장르 비율 |
|---|---|---|---|---|---|
| baseline (전 → 후) | 0.28 → **0.32** | 0.067 → **0.097** | 0.133 → 0.110 | 0.82 → **0.86** | 12.0% → **6.4%** |
| expand (전 → 후) | 0.32 → **0.36** | 0.078 → **0.088** | 0.139 → **0.155** | 0.77 → **0.83** | 11.6% → **6.4%** |
| mood (전 → 후) | 0.28 → **0.32** | 0.082 → 0.079 | 0.132 → **0.151** | 0.89 → **0.91** | 3.2% → **2.0%** |
| rated, 최적 가중치 (전 → 후) | 0.68 → 0.64 | 0.180 → **0.216** | 0.323 → **0.361** | | 1.2% → 1.2% |

- **분위기 설명 효과**: 아무 보정 없는 baseline 에서도 잘못된 장르가 절반(12% → 6.4%)으로 줄고 Recall 이 45% 올랐습니다.
- **장르 재정렬(mood)**: 금지 장르 비율을 baseline 대비 3분의 1로 줄입니다.
- **평점·인지도(rated)**: 정답 적중이 2배로 뛰지만, 정답 목록이 유명한 영화 위주라 점수가 부풀었을 수 있습니다. 가중치를 키울수록 "인기순 추천"에 가까워지는 트레이드오프가 있습니다.
- 질문이 25개라 0.04 차이는 질문 1개 차이입니다. 작은 변화는 오차로 봐야 합니다.
- 최적 가중치는 LLM 전 `RATING_W=0.01, POP_W=0.12`, 후 `RATING_W=0.02, POP_W=0.12` (기본값으로 설정).

### 큰 모델 vs 배포용 작은 모델 (둘 다 LLM 분위기 설명 포함)

| 방식 | bge-m3 (2.3GB, 서버) | e5-small (120MB, 브라우저) |
|---|---|---|
| baseline Hit@10 / MRR | 0.32 / 0.110 | 0.24 / 0.076 |
| mood Hit@10 / MRR | 0.32 / 0.151 | **0.44 / 0.128** |
| rated Hit@10 / MRR / Recall | 0.64 / 0.361 / 0.216 | **0.84 / 0.417 / 0.217** |
| rated 금지 장르 비율 | **1.2%** | 4.4% |

- 문장만 그대로 비교하면(baseline) 큰 모델이 낫지만, 분위기 해석과 재정렬을 거친 최종 결과는 작은 모델이 오히려 정답을 더 위에 올렸다. 검색 품질은 모델 크기보다 파이프라인 설계에 크게 좌우된다는 걸 확인했다.
- 대신 작은 모델은 어긋난 장르가 조금 더 섞인다(1.2% → 4.4%). 질문 25개 평가라 차이를 과하게 해석하지는 않는다.
- 배포 사이트는 e5-small, `RATING_W=0.01, POP_W=0.08` 로 내보냈다 (점수와 숨은 영화 발견 사이의 절충).

### 배포 사이트를 그대로 평가해서 찾은 문제 (`scripts/evaluate_static.py`)

위 e5-small 점수는 서버(Chroma)에서 잰 것이라, 브라우저 검색과 똑같이(int8 벡터 + 같은 ONNX 모델) 다시 재 보니 Hit@10 이 0.84 가 아니라 **0.64** 였다.

- **원인 1, 후보 100편 제한**: e5-small 은 유사도 차이가 아주 작다 (1위 0.91, 100위 0.89). "펑펑 울고 싶을 때"의 정답인 반딧불의 묘·그린 마일은 유사도 1,000위 밖이라 분위기 태그가 완벽해도 후보에 못 들어왔다. 4,000편뿐이라 전부 재정렬하도록 바꿨다.
- **원인 2, '감동'과 '울고 싶다'를 한 묶음으로 봄**: '따뜻한'이 가산점 단어라 토토로·타잔 같은 밝은 영화가 올라왔다. '울고 싶다'를 따로 떼서 '먹먹·애잔·비극·눈물'에 가산점, '밝은·경쾌·유쾌'에 감점을 줬다.
- **태그 가산점을 맞은 개수만큼** (최대 2개): '먹먹한, 눈물나는' 처럼 여러 개 맞는 영화가 더 위로.

| 배포 색인 기준 | Hit@10 | Recall@10 | MRR@10 | 금지 장르 |
|---|---|---|---|---|
| 이전 | 0.64 | 0.148 | 0.362 | 2.0% |
| 개선 후 | **0.80** | **0.221** | **0.439** | **0.8%** |

"펑펑 울고 싶을 때 + 2000년 이전" 결과: 토이 스토리·토토로·타잔 → 반딧불의 묘·타이타닉·시네마 천국·필라델피아

## 기술적 선택과 이유

| 결정 | 이유 |
|---|---|
| 줄거리만이 아니라 리뷰와 LLM 분위기 설명을 함께 임베딩 | 줄거리는 "무슨 일이 일어나는지"만 말한다. 분위기 검색에는 "어떤 느낌인지"가 필요했고, 평가에서 오답 장르가 12% → 6.4% 로 줄었다 |
| 임베딩 모델 `bge-m3` | 한국어 질문과 영어 리뷰가 섞인 다국어 검색에 강하다. `e5-small` 은 가볍지만 분위기 구분이 약했다 |
| 분위기 단어 사전 + 장르 재정렬 | 문장 전체를 임베딩하면 "혼자" 같은 구체적 단어가 "잔잔한" 보다 세게 작용해 '혼자 있다 습격당하는' 공포 영화가 올라왔다. 색인을 다시 만들지 않고 검색 단계에서 고칠 수 있다 |
| LLM 은 색인 때 한 번만 사용 | 검색할 때마다 LLM 을 부르면 느리고 비싸다. 4,000편 설명 생성 비용은 약 $1 (Claude Haiku 5.5) |
| 평가셋을 먼저 만들고 숫자로 비교 | "좋아 보인다" 대신 변경마다 Hit/Recall/MRR 로 효과를 확인했다. 가중치도 그리드 탐색으로 골랐다 |
| 배포는 브라우저 안 검색 (e5-small) | bge-m3 서버는 메모리 4GB 가 필요해 무료 호스팅에 올릴 수 없다. 작은 모델을 브라우저에서 돌리면 운영 비용이 0 이고 사용자가 늘어도 걱정이 없다. 품질 차이는 평가로 측정했다 |
| Chroma | 설치 없이 파일로 동작해 실험이 빠르다. `store.py` 만 바꾸면 pgvector 로 옮길 수 있게 감쌌다 |

## 한계와 배운 점

- **평가셋의 편향**: 정답 목록을 사람이 골라 유명한 영화 위주다. 그래서 인지도 가산점의 효과가 실제보다 크게 나왔을 수 있다. 질문 25개라 작은 차이는 오차로 본다.
- **인기 vs 발견**: 인지도 가중치를 올릴수록 점수는 오르지만 늘 아는 영화만 추천하게 된다. 숫자만 보고 최적화하면 서비스의 재미가 줄어드는 트레이드오프를 체감했다.
- **LLM 출력 검수**: 시험 생성에서 LLM 이 분위기를 꾸미려고 영화에 없는 '비 오는 밤'을 지어냈다. 20편만 먼저 돌려 보고 프롬프트를 고친 뒤 전체를 돌렸다.

## 로드맵
- [x] TMDB 수집, 임베딩, 벡터 검색 API, 검색 화면
- [ ] 수집 규모 확대 (1만 편) 와 모델 비교 (e5-small vs bge-m3)
- [x] 분위기 사전으로 검색어 해석 + 장르 재정렬 (`backend/gyeol/mood.py`)
- [ ] 하이브리드 검색 (BM25 키워드 + 벡터)
- [x] LLM 으로 영화별 분위기 설명 생성 (`scripts/describe_moods.py`)
- [x] 검색 화면: 해석된 분위기, 영화별 분위기 설명과 태그, 연도 필터
- [x] GitHub Actions 로 테스트와 빌드 자동 실행
- [ ] LLM 으로 질문 해석 (분위기 / 장르 / 연도 조건 분리) 과 재정렬, "추천 이유" 생성
- [x] 평가셋 (질문 25개) 과 자동 채점 스크립트
- [x] 평가 결과 표를 README 에 추가
- [x] 서버 없는 정적 배포 (브라우저 내 임베딩 검색, Vercel)

## 데이터 출처
This product uses the TMDB API but is not endorsed or certified by TMDB.

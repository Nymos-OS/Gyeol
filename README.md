# 🎬 cinemood

[![CI](https://github.com/Nymos-OS/cinemood/actions/workflows/ci.yml/badge.svg)](https://github.com/Nymos-OS/cinemood/actions/workflows/ci.yml)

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
| 백엔드 | FastAPI |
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

## 기술적 선택과 이유

| 결정 | 이유 |
|---|---|
| 줄거리만이 아니라 리뷰와 LLM 분위기 설명을 함께 임베딩 | 줄거리는 "무슨 일이 일어나는지"만 말한다. 분위기 검색에는 "어떤 느낌인지"가 필요했고, 평가에서 오답 장르가 12% → 6.4% 로 줄었다 |
| 임베딩 모델 `bge-m3` | 한국어 질문과 영어 리뷰가 섞인 다국어 검색에 강하다. `e5-small` 은 가볍지만 분위기 구분이 약했다 |
| 분위기 단어 사전 + 장르 재정렬 | 문장 전체를 임베딩하면 "혼자" 같은 구체적 단어가 "잔잔한" 보다 세게 작용해 '혼자 있다 습격당하는' 공포 영화가 올라왔다. 색인을 다시 만들지 않고 검색 단계에서 고칠 수 있다 |
| LLM 은 색인 때 한 번만 사용 | 검색할 때마다 LLM 을 부르면 느리고 비싸다. 4,000편 설명 생성 비용은 약 $1 (Claude Haiku 5.5) |
| 평가셋을 먼저 만들고 숫자로 비교 | "좋아 보인다" 대신 변경마다 Hit/Recall/MRR 로 효과를 확인했다. 가중치도 그리드 탐색으로 골랐다 |
| Chroma | 설치 없이 파일로 동작해 실험이 빠르다. `store.py` 만 바꾸면 pgvector 로 옮길 수 있게 감쌌다 |

## 한계와 배운 점

- **평가셋의 편향**: 정답 목록을 사람이 골라 유명한 영화 위주다. 그래서 인지도 가산점의 효과가 실제보다 크게 나왔을 수 있다. 질문 25개라 작은 차이는 오차로 본다.
- **인기 vs 발견**: 인지도 가중치를 올릴수록 점수는 오르지만 늘 아는 영화만 추천하게 된다. 숫자만 보고 최적화하면 서비스의 재미가 줄어드는 트레이드오프를 체감했다.
- **LLM 출력 검수**: 시험 생성에서 LLM 이 분위기를 꾸미려고 영화에 없는 '비 오는 밤'을 지어냈다. 20편만 먼저 돌려 보고 프롬프트를 고친 뒤 전체를 돌렸다.

## 로드맵
- [x] TMDB 수집, 임베딩, 벡터 검색 API, 검색 화면
- [ ] 수집 규모 확대 (1만 편) 와 모델 비교 (e5-small vs bge-m3)
- [x] 분위기 사전으로 검색어 해석 + 장르 재정렬 (`backend/cinemood/mood.py`)
- [ ] 하이브리드 검색 (BM25 키워드 + 벡터)
- [x] LLM 으로 영화별 분위기 설명 생성 (`scripts/describe_moods.py`)
- [x] 검색 화면: 해석된 분위기, 영화별 분위기 설명과 태그, 연도 필터
- [x] GitHub Actions 로 테스트와 빌드 자동 실행
- [ ] LLM 으로 질문 해석 (분위기 / 장르 / 연도 조건 분리) 과 재정렬, "추천 이유" 생성
- [x] 평가셋 (질문 25개) 과 자동 채점 스크립트
- [x] 평가 결과 표를 README 에 추가
- [ ] pgvector 로 이전, 배포 (Vercel + Render)

## 데이터 출처
This product uses the TMDB API but is not endorsed or certified by TMDB.

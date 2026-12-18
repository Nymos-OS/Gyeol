# 🎬 cinemood

> "비 오는 날 혼자 보기 좋은 잔잔한 영화"처럼 **분위기를 문장으로 적으면** 어울리는 영화를 찾아주는 시맨틱 검색 서비스

영화의 줄거리, 장르, 키워드를 다국어 문장 임베딩으로 벡터화하고, 사용자의 문장과 의미가 가까운 영화를 벡터 DB에서 찾습니다.

## 구조

```
TMDB API ──collect──▶ data/movies.jsonl ──build_index──▶ Chroma (벡터 DB)
                                                             │
                  Next.js 검색 화면 ──▶ FastAPI /search ──────┘
                                         (질문 임베딩 → 최근접 검색)
```

| 영역 | 기술 |
|---|---|
| 데이터 | TMDB API (한국어 줄거리, 장르, 키워드, 관객 리뷰) |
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

## 로드맵
- [x] TMDB 수집, 임베딩, 벡터 검색 API, 검색 화면
- [ ] 수집 규모 확대 (1만 편) 와 모델 비교 (e5-small vs bge-m3)
- [x] 분위기 사전으로 검색어 해석 + 장르 재정렬 (`backend/cinemood/mood.py`)
- [ ] 하이브리드 검색 (BM25 키워드 + 벡터)
- [ ] LLM 으로 질문 해석 (분위기 / 장르 / 연도 조건 분리) 과 재정렬, "추천 이유" 생성
- [ ] 평가셋 (질문 30개) 으로 Recall@10, nDCG 측정 후 결과 표 추가
- [ ] pgvector 로 이전, 배포 (Vercel + Render)

## 데이터 출처
This product uses the TMDB API but is not endorsed or certified by TMDB.

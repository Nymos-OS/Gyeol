"""TMDB API 클라이언트. https://developer.themoviedb.org/reference"""
import time

import httpx

BASE = "https://api.themoviedb.org/3"


class TMDB:
    def __init__(self, token: str):
        if not token:
            raise RuntimeError(".env 에 TMDB_TOKEN 을 넣어 주세요.")
        self.client = httpx.Client(
            base_url=BASE,
            headers={"Authorization": f"Bearer {token}", "accept": "application/json"},
            timeout=20,
        )

    def _get(self, path: str, **params) -> dict:
        for attempt in range(5):
            r = self.client.get(path, params=params)
            if r.status_code == 429:  # rate limit
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
            return r.json()
        r.raise_for_status()
        return {}

    def popular_ids(self, page: int) -> list[int]:
        data = self._get(
            "/discover/movie",
            language="ko-KR",
            sort_by="vote_count.desc",
            include_adult="false",
            page=page,
        )
        return [m["id"] for m in data.get("results", [])]

    def movie(self, movie_id: int) -> dict:
        ko = self._get(f"/movie/{movie_id}", language="ko-KR", append_to_response="keywords")
        # 영어 정보와 리뷰를 한 번에 받는다. 리뷰는 대부분 영어지만
        # "잔잔하다", "여운이 남는다" 같은 분위기 표현이 줄거리보다 훨씬 많이 들어 있다.
        en = self._get(f"/movie/{movie_id}", language="en-US", append_to_response="reviews")
        overview = ko.get("overview") or en.get("overview", "")
        reviews = [
            r["content"].replace("\r", " ").replace("\n", " ")[:600]
            for r in en.get("reviews", {}).get("results", [])[:3]
        ]
        return {
            "id": ko["id"],
            "title": ko.get("title", ""),
            "original_title": ko.get("original_title", ""),
            "year": (ko.get("release_date") or "")[:4],
            "runtime": ko.get("runtime") or 0,
            "genres": [g["name"] for g in ko.get("genres", [])],
            "keywords": [k["name"] for k in ko.get("keywords", {}).get("keywords", [])],
            "overview": overview,
            "overview_en": en.get("overview", ""),
            "tagline": ko.get("tagline", "") or en.get("tagline", ""),
            "reviews": reviews,
            "poster_path": ko.get("poster_path") or "",
            "vote_average": ko.get("vote_average", 0),
            "vote_count": ko.get("vote_count", 0),
        }

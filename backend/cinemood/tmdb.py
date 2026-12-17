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
        overview = ko.get("overview") or ""
        if not overview:  # 한국어 줄거리가 없으면 영어로 대체
            overview = self._get(f"/movie/{movie_id}", language="en-US").get("overview", "")
        return {
            "id": ko["id"],
            "title": ko.get("title", ""),
            "original_title": ko.get("original_title", ""),
            "year": (ko.get("release_date") or "")[:4],
            "runtime": ko.get("runtime") or 0,
            "genres": [g["name"] for g in ko.get("genres", [])],
            "keywords": [k["name"] for k in ko.get("keywords", {}).get("keywords", [])],
            "overview": overview,
            "tagline": ko.get("tagline", ""),
            "poster_path": ko.get("poster_path") or "",
            "vote_average": ko.get("vote_average", 0),
        }

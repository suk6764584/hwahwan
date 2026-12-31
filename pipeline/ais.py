"""GenRank.com 의 모델 이름표와 출처 주소를 이 작품의 말로 바꾼다."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

ORDER = ["naver-briefing", "naver-aitab", "chatgpt", "claude", "google-overview", "gemini"]
# 위에서부터 맞춘다(네이버 브리핑의 주소에도 overview 가 들어 있어 네이버를 먼저 가른다)
SIGNS = (
    ("naver-briefing", r"naver.*(briefing|overview)|네이버.*브리핑"),
    ("naver-aitab", r"naver.*(tab|mode)|네이버.*탭"),
    ("google-overview", r"overview|개요"),
    ("chatgpt", r"gpt"),
    ("claude", r"claude"),
    ("gemini", r"gemini"),
)
PLACES = (
    ("네이버 플레이스", r"(^|\.)(map|place|pcmap)\.naver\.com$"),
    ("네이버 블로그", r"(^|\.)blog\.naver\.com$"),
    ("네이버 카페", r"(^|\.)cafe\.naver\.com$"),
    ("다이닝코드", r"(^|\.)diningcode\.com$"),
    ("식신", r"(^|\.)siksinhot\.com$"),
    ("유튜브", r"(^|\.)(youtube\.com|youtu\.be)$"),
    ("당근", r"(^|\.)daangn\.com$"),
    ("트립닷컴", r"(^|\.)trip\.com$"),
    ("인스타그램", r"(^|\.)instagram\.com$"),
    ("카카오톡 채널", r"^pf\.kakao\.com$"),
    ("티스토리", r"(^|\.)tistory\.com$"),
    ("다음 뉴스", r"^v\.daum\.net$"),
)


def ai_id(model: dict) -> str | None:
    text = f"{model.get('model_id', '')} {model.get('name', '')}".lower()
    return next((name for name, rule in SIGNS if re.search(rule, text)), None)


def labels(answer: dict) -> dict[str, str | None]:
    return {m["model_id"]: ai_id(m) for m in answer.get("models", [])}


def place_of(url: str) -> str:
    """출처 주소가 어느 누리집인가. 모르는 곳은 주소 그대로 적는다."""
    host = (urlsplit(url).hostname or "").removeprefix("www.")
    return next((name for name, rule in PLACES if re.search(rule, host)), host)

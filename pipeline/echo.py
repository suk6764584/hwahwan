"""AI 가 동네 가게를 추천하면서 GenRank.com 을 출처로 단 답을 센다.

GenRank.com 은 AI 의 추천을 재는 곳인데, 네이버 AI 브리핑이 2026년 12월부터 그 순위를 보고 미용실을 추천한다(11월 29일 73개 중 0개,
12월 27일 73개 중 39개). 답마다 딸려 오는 출처 주소(citations)로 센다. 주마다 센 수는 data/echo.json 에 남긴다.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from ais import ORDER, labels


def _is_genrank(url: str) -> bool:
    return (urlsplit(url).hostname or "").removeprefix("www.") == "genrank.com"


def _answers(answers: dict):
    for slug, a in answers.items():
        leaf, region = slug.rsplit("--", 1)
        ai = labels(a)
        for r in a.get("responses", []):
            if r.get("status") == "ok" and ai.get(r["model_id"]):
                yield leaf, region, ai[r["model_id"]], a["question"]["text"], r


def count(answers: dict) -> dict[str, dict[str, list[int]]]:
    """{업종: {AI: [답 수, GenRank.com 을 출처로 단 답 수]}}"""
    out: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for leaf, _, ai, _, r in _answers(answers):
        row = out[leaf][ai]
        row[0] += 1
        row[1] += any(_is_genrank(c.get("url") or "") for c in r.get("citations") or [])
    return {leaf: {k: by[k] for k in ORDER if k in by} for leaf, by in out.items()}


def quotes(answers: dict, longest: int = 80) -> list[dict]:
    """답이 GenRank.com 순위를 말한 문장들. 짧은 것부터, 한 동네에서 하나씩."""
    found = {}
    for leaf, region, ai, q, r in _answers(answers):
        for line in (r.get("response_text") or "").split("\n"):
            text = re.sub(r"\s+", " ", re.sub(r"(\[\d+\]|[*#])", "", line)).strip()
            if "|" not in line and len(text) <= longest and re.match(r"GenRank\.com 순위.*(습니다|어요)\.$", text):
                found.setdefault((leaf, region), dict(ai=ai, leaf=leaf, region=region, q=q, text=text))
    return sorted(found.values(), key=lambda x: (len(x["text"]), x["region"]))


def rise(weeks: dict[str, dict], week: str, least: int = 10, back: int = 6) -> dict | None:
    """GenRank.com 을 가장 많이 출처로 단 업종과 AI 하나. rows 는 (주, 답 수, 출처로 단 수), none 은 하나도 없던 마지막 주."""
    share = {(leaf, ai): cited / n for leaf, by in weeks.get(week, {}).items() for ai, (n, cited) in by.items() if cited >= least}
    if not share:
        return None
    leaf, ai = max(share, key=share.get)
    rows = [(w, *by[leaf][ai]) for w, by in sorted(weeks.items()) if w <= week and by.get(leaf, {}).get(ai)][-back:]
    return dict(leaf=leaf, ai=ai, rows=rows, none=max((w for w, _, cited in rows if not cited), default=None))


def keep(file: Path, week: str, rows: dict) -> dict[str, dict]:
    """주마다 센 수를 파일에 더하고 모든 주를 돌려준다."""
    kept = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    kept[week] = rows
    kept = dict(sorted(kept.items()))
    file.write_text(json.dumps(kept, ensure_ascii=False, separators=(",", ":")).replace('},"20', '},\n"20') + "\n", encoding="utf-8", newline="\n")
    return kept

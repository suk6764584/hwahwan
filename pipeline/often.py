"""네 주 동안 한 번이라도 나온 식당은 얼마나 되는지(rarely), 빠짐없이 나온 가게는 있는지(check).

네 주 동안 같은 질문을 AI 여섯에게 스물네 번 했을 때 빠짐없이 나온 가게가 있는지 센다. 첫 화면 「AI 추천 개근상」 자료다.

GenRank.com 답에는 최근 네 주 동안 AI 마다 몇 번 물었고 몇 번 나왔는지(cells_4w)가 딸려 온다. GenRank.com 화면은 질문 하나씩 보여 주므로,
스물네 번 다 나온 집이 전국에 있는지는 질문 476개의 답을 모두 모아 세어 봐야 안다. 2026년 12월 27일까지는 한 곳도 없고, 스물세 번이 네 곳이다.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import names
import pick
from ais import ORDER, labels
from places import LEAVES, REGIONS


def standing(week: dict) -> list[dict]:
    """한 주 자료에서 화환이 서 있는 집. 그 주에 처음 나온 집과, 네 주 동안 가장 많이 나온 집이다."""
    return [*week["shops"], *week.get("most", {}).get("shops", [])]


def _tally(a: dict) -> dict[str, dict[str, list[int]]]:
    """{이름의 id: {AI: [나온 횟수, 물은 횟수]}}"""
    ai, got = labels(a), defaultdict(dict)
    for c in (a.get("cells_4w") or {}).get("cells", []):
        if k := ai.get(c["model_id"]):
            n, of = got[c["entity_id"]].get(k, [0, 0])
            got[c["entity_id"]][k] = [n + c["mentions"], of + c["trials"]]
    return got


def _named(a: dict, i: str) -> dict[str, str]:
    """이 답에서 그 집을 추천한 AI 와 답변 글."""
    ai = labels(a)
    return {
        ai[r["model_id"]]: r.get("response_text") or ""
        for r in a.get("responses", [])
        if r.get("status") == "ok" and ai.get(r["model_id"]) and any(e["id"] == i for e in r.get("entities") or [])
    }


def check(answers: dict, book: names.Book, most: int = 4, past=None) -> dict:
    """asked 물은 횟수, names 한 번이라도 나온 이름 수, top 가장 많이 나온 횟수, at_top 그만큼 나온 이름 수, full 빠짐없이 나온 이름 수,
    shops 가장 많이 나온 집 가운데 영업 중인 것을 확인한 집. 어느 주에 빠졌는지는 past(질문 주소, 주) 로 지난 답을 물어 적는다."""
    best: dict[tuple[str, str], tuple] = {}
    for slug, a in answers.items():
        region = slug.rsplit("--", 1)[1]
        for i, got in _tally(a).items():
            n, of = (sum(x[k] for x in got.values()) for k in (0, 1))
            if n and (n, of) > best.get((region, i), (0, 0))[:2]:
                best[(region, i)] = (n, of, slug, got)
    if not best:
        return dict(asked=0, names=0, top=0, at_top=0, full=0, shops=[])
    asked, top = max(b[1] for b in best.values()), max(b[0] for b in best.values())
    first = sorted(((k, b) for k, b in best.items() if b[0] == top), key=lambda x: (list(REGIONS).index(x[0][0]), x[0][1]))
    shops = []
    for (region, i), (_, _, slug, got) in first:
        if len(shops) < most and (s := _shop(answers[slug], slug, region, i, got, book)):
            shops.append({**s, "days": _days(answers[slug], slug, i, past)})
    full = sum(b[0] == b[1] == asked for b in best.values())
    return dict(asked=asked, names=len(best), top=top, at_top=len(first), full=full, shops=shops)


def rarely(answers: dict, restaurants: int) -> dict:
    """영업 중인 식당(open) 가운데 네 주 동안 한 번이라도 추천에 나온 곳은 많아야 몇 곳(named)인지. restaurants 는 make_book.py 가 센 식당 수다.
    나온 이름을 모두 서로 다른 식당으로 쳐서 많은 쪽으로 센다. 인허가 자료와 이름이 안 맞은 집도 여기 들어간다."""
    named = {
        c["entity_id"]
        for slug, a in answers.items()
        if slug.startswith("places-dining")
        for c in (a.get("cells_4w") or {}).get("cells", [])
        if c["mentions"]
    }
    return dict(open=restaurants, named=len(named))


def _shop(a: dict, slug: str, region: str, i: str, got: dict, book: names.Book) -> dict | None:
    leaf, me = slug.rsplit("--", 1)[0], next(e for e in a["entities"] if e["id"] == i)
    leaf_name, kind, _ = LEAVES[leaf]
    if not (hit := book.find(me["name"], REGIONS[region]["areas"], kind)):
        return None
    if leaf_name in ("카페", "식당"):
        kind = leaf_name = "빵집" if hit["kind"] == "빵집" else leaf_name
    said = {k: pick.quote(text, me["name"]) for k, text in _named(a, i).items()}
    return dict(
        slug=me["slug"], name=me["name"], region=region, leaf=leaf, leaf_name=leaf_name, kind=kind, open=hit["open"], addr=hit["addr"], q=a["question"]["text"],
        asked=sum(of for _, of in got.values()), hits=sum(n for n, _ in got.values()), missed={k: of - n for k in ORDER if k in got for n, of in [got[k]] if n < of},
        ais=[dict(id=k, leaf=leaf, quote=said.get(k, "")) for k in ORDER if got.get(k, [0])[0]], now=[k for k in ORDER if k in said],
    )  # fmt: skip


def _days(a: dict, slug: str, i: str, past) -> list[dict]:
    """네 주 동안 주마다 추천한 AI. 한 주라도 답을 읽지 못하면 비워 둔다."""
    cells = a["cells_4w"]
    if not past or not cells.get("from_week"):
        return []
    week, out = date.fromisoformat(cells["from_week"]), []
    while (day := week.isoformat()) <= cells["to_week"]:
        got = a if day == a["week_start"] else past(slug, day)
        if not got:
            return []
        out.append(dict(week=day, ais=[k for k in ORDER if k in _named(got, i)]))
        week += timedelta(weeks=1)
    return out

"""나라가 뽑은 백년가게를 AI 6곳이 아는지 하나씩 맞대 본다.

자료: 소상공인시장진흥공단 「전국 백년가게 지정리스트 현황 정보」(2026-08-20 기준, 공공데이터포털 15132695, 이용허락 제한 없음).
한 업종을 30년 넘게 이어 온 가게를 골라 지정한 명단이다. data/baeknyeon.tsv 에는 이름과 주소만 담고 전화번호는 뺐다.

모른다고도 안다고도 잘못 말하지 않도록 세 가지를 지킨다.
- 인허가 자료에서 식당, 카페, 빵집으로 영업 중인 것을 확인한 집만 센다.
- 이름이 똑같을 때만 불렸다고 적는다. 조금만 겹치면(「새만포면옥」과 「만포면옥 본점」) 판단하지 않고 뺀다.
- 그 집이 든 구나 시를 물은 질문을 모두 본다. 을지로나 신촌처럼 구의 한 곳만 물은 동네에서는 판단하지 않는다.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

import names
from ais import ORDER, labels
from places import LEAVES, REGIONS, SPOT, WIDE

LIST = Path(__file__).resolve().parents[1] / "data" / "baeknyeon.tsv"
SHORT = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천", "대전광역시": "대전", "울산광역시": "울산",
    "세종특별자치시": "세종", "경기도": "경기", "강원특별자치도": "강원", "강원도": "강원", "충청북도": "충북", "충청남도": "충남",
    "전북특별자치도": "전북", "전라북도": "전북", "전라남도": "전남", "광주광역시": "광주", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}  # fmt: skip


def _shorten(addr: str) -> str:
    """「서울특별시 서대문구」와 「서울 서대문구」를 같은 꼴로."""
    head, _, rest = " ".join(addr.split()).partition(" ")
    return f"{SHORT.get(head, head)} {rest}".strip()


def _areas(region: str) -> list[str]:
    r = REGIONS[region]
    return [_shorten(a.replace("전남광주통합특별시", r["sido"])) for a in r["areas"][: 1 if region not in WIDE else None]]


AREAS = {region: _areas(region) for region in REGIONS if region not in SPOT}


def towns_of(addr: str) -> list[str]:
    """이 주소가 든 동네. 구와 시 전체가 함께 있으면 구를 앞에 둔다.
    「을지로」처럼 이름이 행정구역보다 좁은 동네(SPOT)는 뺀다. 을지로 맛집을 물었는데 서소문 가게가 안 나왔다고 모른다고 할 수 없다."""
    here = _shorten(addr)
    found = [r for r, areas in AREAS.items() if any(here == a or here.startswith(a + " ") for a in areas)]
    return sorted(found, key=lambda r: r in WIDE)


def load(path: Path = LIST) -> list[tuple[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [tuple(x.split("\t")[:2]) for x in lines if x and not x.startswith("#")]


def spots(listed: list[tuple[str, str]]) -> dict[str, set[tuple]]:
    """명단을 {이름: {(시도, 시군구)}} 로."""
    out = defaultdict(set)
    for name, addr in listed:
        for k in names.keys(plain(name)):
            out[k].add(tuple(_shorten(addr).split()[:2]))
    return out


def is_listed(shop: dict, where: dict[str, set[tuple]]) -> bool:
    """처음 불린 이 집이 명단에 있는 그 집인가. 이름이 같고 시군구도 같아야 한다. 주소를 하나로 정하지 못한 집은 아니라고 본다."""
    here = tuple(_shorten(shop["addr"]).split()[:2])
    return bool(here) and any(here in where.get(k, ()) for k in names.keys(shop["name"]))


def plain(name: str) -> str:
    """회사 표시를 뗀 간판 이름."""
    return re.sub(r"\s*(주식회사|유한회사|\(주\)|\(유\)|㈜)\s*", " ", name).strip()


def _called(answers: dict) -> tuple[dict, dict, dict]:
    """동네마다 {이름: 부른 AI}, 이번 주 것과 최근 4주 것. 그리고 4주 동안 살펴본 답의 수."""
    now, month = (defaultdict(lambda: defaultdict(set)) for _ in range(2))
    looked: dict[str, int] = defaultdict(int)
    for slug, a in answers.items():
        region, ai = slug.rsplit("--", 1)[1], labels(a)
        month[region]  # 나온 이름이 없어도 물어본 동네로 친다
        name = {e["id"]: e["name"] for e in a.get("entities", [])}
        for r in a.get("responses", []):
            for e in (r.get("entities") or []) if ai.get(r["model_id"]) else []:
                name[e["id"]] = e["name"]
                for k in names.keys(e["name"]):
                    now[region][k].add(ai[r["model_id"]])
                    month[region][k].add(ai[r["model_id"]])
        cells = (a.get("cells_4w") or {}).get("cells", [])
        looked[region] += sum(max((c["trials"] for c in cells if c["model_id"] == m), default=0) for m in ai)
        for c in cells:
            if c["mentions"] and ai.get(c["model_id"]):
                for k in names.keys(name.get(c["entity_id"], "")):
                    month[region][k].add(ai[c["model_id"]])
    return now, month, dict(looked)


def check(answers: dict, listed: list[tuple[str, str]], book: names.Book) -> dict:
    """all 확인한 백년가게 수, never 4주 동안 한 번도 안 나온 수, near 비슷한 이름이 나와 판단하지 않은 수,
    looked 동네마다 살펴본 답의 수, shops 판단한 집들."""
    ours = lambda leaf, region: LEAVES[leaf][1] in names.FOOD and region not in SPOT  # noqa: E731
    now, month, looked = _called({s: a for s, a in answers.items() if ours(*s.rsplit("--", 1))})
    shops, count, near = [], 0, 0
    for raw, addr in listed:
        name, towns = plain(raw), [t for t in towns_of(addr) if t in month]
        tries = [(n, t, kind) for n in dict.fromkeys((name, raw)) for t in towns for kind in ("식당", "빵집", "카페")]
        hit = next((h for n, t, kind in tries if (h := book.find(n, REGIONS[t]["areas"], kind))), None)
        if not hit:
            continue
        count += 1
        mine = names.keys(name)
        by = lambda seen: [a for a in ORDER if any(a in seen[t].get(k, ()) for t in towns for k in mine)]  # noqa: E731
        lately = by(month)
        if not lately and any(k in said or said in k for t in towns for said in month[t] for k in mine):
            near += 1
            continue
        shops.append(
            dict(slug=names.norm(name), name=name, region=towns[0], towns=towns, kind=hit["kind"], open=hit["open"], addr=addr, now=by(now), month=lately)
        )
    shops.sort(key=lambda s: (bool(s["month"]), s["open"] or "9999"))
    return dict(all=count, never=sum(not s["month"] for s in shops), near=near, looked=looked, shops=shops)

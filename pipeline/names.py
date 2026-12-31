"""AI 가 부른 이름을 전국 인허가 자료(행정안전부)의 영업 중인 가게와 맞춘다.

이름이 같아도 어느 집인지 알 수 없으면 문 연 해를 말하지 않는다. 틀린 해를 적는 것보다 비우는 쪽이 낫다.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path

BRANCH = re.compile(r"\s*[(\[]?\s*\S*?(본점|지점|직영점|점)\s*[)\]]?$")
FOOD = {"식당", "카페", "빵집"}


def norm(s) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", str(s)).lower()


def keys(name: str) -> list[str]:
    """견줄 이름들. 적힌 그대로 → 괄호를 뗀 것 → 지점 이름을 뗀 것. site/static/app.js 의 keys() 와 같다."""
    bare = re.sub(r"\(.*?\)|\[.*?\]", "", name).strip()
    cut = BRANCH.sub("", bare).strip() if re.search(r"\s\S*점$", bare) else bare
    out = []
    for s in (name, bare, cut):
        k = norm(s)
        if len(k) >= 2 and k not in out:
            out.append(k)
    return out


def branch_of(name: str) -> str:
    """「등촌샤브칼국수 신촌점」이면 「등촌샤브칼국수」. 지점 표시가 없으면 빈 글."""
    found = re.match(r"(.+?)(?:\s*[(\[][^()\[\]]*점\s*[)\]]|\s\S*점)$", name.strip())
    base = norm(found[1]) if found else ""
    return base if len(base) >= 2 else ""


def count_branches(all_names) -> dict[str, int]:
    """지점 표시가 붙은 간판의 수. 이름마다 센다."""
    return Counter(b for b in map(branch_of, all_names) if b)


def short(name: str) -> str:
    """이름을 되돌릴 수 없는 여덟 글자로. 단골집 찾기에는 이것만 싣는다."""
    return hashlib.sha256(norm(name).encode()).hexdigest()[:8]


def code(region: str, slug: str) -> str:
    """가게 한 곳의 짧은 주소(/w/xxxxxxxx/)."""
    return hashlib.sha256(f"{region}/{slug}".encode()).hexdigest()[:8]


class Book:
    """영업 중인 가게 책. rows 는 dict 목록이거나 표(DataFrame)."""

    def __init__(self, rows, chains: dict | None = None):
        rows = rows.to_dict("records") if hasattr(rows, "to_dict") else rows
        self.at = defaultdict(list)
        for r in rows:
            self.at[r["키"]].append((r["업종"], r["사업장명"], str(r["인허가일자"])[:10], str(r["주소"])))
        self.branches = chains if chains is not None else count_branches(r["사업장명"] for r in rows)

    @classmethod
    def load(cls, path: Path) -> "Book":
        """make_book.py 가 줄여 둔 책(탭으로 나눈 글, gzip). 첫 줄들은 전국 지점 수."""
        chains, rows = {}, []
        with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
            for r in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                if r[0] == "#":
                    chains[r[1]] = int(r[2])
                else:
                    rows.append(
                        {
                            "업종": r[0],
                            "키": norm(re.sub(r"\(.*?\)|\[.*?\]", "", r[1])),
                            "사업장명": r[1],
                            "인허가일자": r[2],
                            "주소": r[3],
                        }
                    )
        return cls(rows, chains)

    def find(self, name: str, areas: list[str], kind: str):
        """그 동네에서 같은 이름으로 영업 중인 가게. 먹을거리 집은 식당·카페·빵집끼리, 미용실은 미용실끼리만 맞춘다."""
        ok = FOOD if kind in FOOD else {"미용실"}
        for k in keys(name):
            near = [r for r in self.at.get(k, ()) if r[0] in ok and any(r[3].startswith(a) for a in areas)]
            near = [r for r in near if r[0] == kind] or near
            if near:
                days = {r[2] for r in near}
                sure = len(days) == 1
                return dict(
                    name=near[0][1],
                    kind=near[0][0],
                    open=near[0][2] if sure else "",
                    addr=near[0][3] if len({r[3] for r in near}) == 1 else "",
                )
        return None

    def chain(self, name: str, many: int = 10) -> bool:
        """전국에 「○○ △△점」 간판이 여럿인 이름이면 동네 가게로 치지 않는다. 지점 이름을 떼고 불려도 같다."""
        return any(self.branches.get(k, 0) >= many for k in keys(name))

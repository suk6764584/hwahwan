"""전국 인허가 자료를 이 작품에 필요한 만큼만 줄인다 → data/book.tsv.gz

자료: 행정안전부 지방행정 인허가 자료(일반음식점, 휴게음식점, 제과점영업, 미용업). https://file.localdata.go.kr 에서 가입 없이 받는다.
쓰는 법: python pipeline/make_book.py <받아 둔 폴더>   (없으면 내려받는다. 1GB 가까이 되어 몇 분 걸린다)
- 영업 중인 가게만, GenRank.com 이 재는 75개 동네 안에서만 남긴다. 편의점은 뺀다.
- 맨 앞에는 「○○ △△점」 간판이 전국에 10곳 넘는 이름과 그 수를 적는다(동네 가게가 아닌 체인을 거르는 데 씀).
- 영업 중인 식당이 모두 몇 곳인지는 data/open.json 에 따로 적는다. 일반음식점 허가에는 술집도 들어 있어 업태를 보고 뺀다(DRINK).
"""

from __future__ import annotations

import gzip
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from names import branch_of, keys
from places import REGIONS

FILES = {"general_restaurants": "식당", "rest_cafes": "카페", "bakeries": "빵집", "beauty_salons": "미용실"}
DRINK = {"호프/통닭", "정종/대포집/소주방", "감성주점", "라이브카페"}  # 식당으로 세지 않는 업태
AREAS = tuple(sorted({a for r in REGIONS.values() for a in r["areas"]}))


def rows(raw: Path):
    import pandas as pd

    for name, kind in FILES.items():
        p = raw / f"{name}.csv"
        if not p.exists():
            print("내려받는 중", name)
            urllib.request.urlretrieve(f"https://file.localdata.go.kr/file/download/{name}/info", p)
        for d in pd.read_csv(
            p,
            encoding="cp949",
            encoding_errors="replace",
            dtype=str,
            chunksize=300000,
            on_bad_lines="skip",
            usecols=["인허가일자", "영업상태명", "사업장명", "업태구분명", "도로명주소", "지번주소"],
        ):
            d = d[d["영업상태명"].str.startswith("영업", na=False) & (d["업태구분명"] != "편의점")]
            a = d["도로명주소"].fillna(d["지번주소"]).fillna("")
            yield from zip([kind] * len(d), d["사업장명"].fillna(""), d["인허가일자"].fillna("").str[:10], a, d["업태구분명"].fillna(""))


def tidy(kind: str, name: str, day: str, addr: str) -> tuple[str, str, str, str]:
    name = re.sub(r"\s+", " ", name).strip()
    addr = re.sub(r"\s*\(.*", "", re.sub(r"\s+", " ", addr)).split(",")[0].strip()
    return kind, name, day, addr


def main(raw: Path, out: Path) -> None:
    branches, shops, food = Counter(), set(), set()
    for *row, what in rows(raw):
        kind, name, day, addr = tidy(*row)
        if not keys(name):
            continue
        if base := branch_of(name):
            branches[base] += 1
        if addr.startswith(AREAS):
            shops.add("\t".join((kind, name, day, addr)))
            if kind == "식당" and what not in DRINK:
                food.add((name, day, addr))
    chains = [f"#\t{base}\t{n}" for base, n in sorted(branches.items()) if n >= 10]
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(out, "wb", compresslevel=9, mtime=0) as f:
        f.write("\n".join([*chains, *sorted(shops), ""]).encode())
    (out.parent / "open.json").write_text(json.dumps({"식당": len(food), "뺀 업태": sorted(DRINK)}, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"가게 {len(shops):,}곳, 술집을 뺀 식당 {len(food):,}곳, 지점 간판이 10곳 넘는 이름 {len(chains):,}개, {out.stat().st_size / 1e6:.1f}MB")


if __name__ == "__main__":
    main(
        Path(sys.argv[1]) if len(sys.argv) > 1 else Path("raw"),
        Path(__file__).resolve().parents[1] / "data" / "book.tsv.gz",
    )

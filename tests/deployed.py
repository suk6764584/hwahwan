"""배포한 사이트를 갈래마다 열어 본다. 쪽마다 제목, 설명, 공유 그림이 그 쪽 것인지, 출처와 측정한 날이 있는지 보고 하나라도 빠지면 실패로 끝난다.

쓰는 법: python tests/deployed.py https://suk6764584.github.io/hwahwan/ [갈래마다 몇 쪽]. README 에 적은 주소는 언제나 함께 연다.
.github/workflows/weekly.yml 이 배포한 바로 뒤에 돌리고, 연 쪽과 제목은 Actions 실행 기록에 남는다.
"""

from __future__ import annotations

import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

KINDS = {"w/": "가게", "b/": "백년가게", "q/": "질문", "r/": "동네", "c/": "업종"}


def fetch(url: str) -> tuple[int, str]:
    """(상태, 글). 막 배포한 주소는 잠깐 안 열릴 수 있어 몇 번 다시 연다."""
    status = 0
    for turn in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "hwahwan-check/1.0"}), timeout=30) as r:
                return r.status, r.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            status = e.code
        except OSError:
            status = 0
        time.sleep(5 * (turn + 1))
    return status, ""


def check(base: str, read=fetch, each: int = 3, also=()) -> tuple[list[tuple], list[tuple[str, str]]]:
    """([(갈래, 주소, 상태, 제목)], [(주소, 빠진 것)]). also 는 갈래마다 고른 쪽 말고 꼭 열어 볼 주소."""
    kind = lambda url: "첫 화면" if url == base else KINDS.get(url[len(base) :][:2], "그 밖") if url.count("/") > base.count("/") + 1 else "그 밖"  # noqa: E731
    groups: dict[str, list[str]] = {}
    for url in re.findall(r"<loc>(.*?)</loc>", read(base + "sitemap.xml")[1]):
        groups.setdefault(kind(url), []).append(url)
    pick = [(k, u) for k, all_ in groups.items() for u in (all_ if k == "그 밖" else all_[:: max(1, len(all_) // each)][:each])]
    had = {u for _, u in pick}
    pick += [(kind(u), u) for u in dict.fromkeys(a.split("#")[0] for a in also) if u.startswith(base) and u not in had]
    rows, bad, seen = [], [], {}
    for k, url in pick:
        status, html = read(url)
        find = lambda rule: (re.search(rule, html) or [None, ""])[1]  # noqa: E731, B023
        title, desc, picture = find(r"<title>([^<]+)</title>"), find(r'name="description" content="([^"]+)"'), find(r'og:image" content="([^"]+)"')
        text = re.sub(r"<[^>]+>", "", html)
        rows.append((k, url, status, title))
        for what, fine in (
            ("안 열림", status == 200),
            ("제목이 없거나 다른 쪽과 같음", title and seen.setdefault(title, url) == url),
            ("설명이 없음", len(desc) >= 15),
            ("공유 그림이 없거나 안 열림", picture and read(picture)[0] == 200),
            ("출처나 측정한 날이 없음", "출처: GenRank.com" in text and "측정" in text),
            ("검색을 막음", "noindex" not in html),
        ):
            if not fine:
                bad.append((url, what))
    return rows, bad


if __name__ == "__main__":
    told = re.findall(r"https://[^\s)]+", (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8"))  # 설명서에 적은 주소
    rows, bad = check(sys.argv[1].rstrip("/") + "/", each=int(sys.argv[2]) if len(sys.argv) > 2 else 3, also=told)
    for row in rows:
        print(*row, sep="  ")
    print(f"갈래 {len({r[0] for r in rows})}가지, {len(rows)}쪽을 열어 봄, 빠진 것 {len(bad)}개", *bad, sep="\n")
    raise SystemExit(1 if bad or not rows else 0)

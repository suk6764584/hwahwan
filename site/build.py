"""data/weeks/*.json → 정적 쪽(dist/). 서버 없이 열리고, 화면 글은 모두 첫 HTML 에 들어 있다.

쓰는 법: python site/build.py [주간 자료 …] [--names 이름표 폴더] [--out dist] [--base https://…/] [--og]

화면 글은 templates/ 에, 화환이 선 그림은 scene.py 에 있다. 여기서는 어느 가게를 어느 쪽에 놓을지만 정한다.

가게(w/), 백년가게(b/), 질문(q/), 동네(r/), 업종(c/)마다 주소가 따로 있다. 쪽마다 다른 제목, 설명, 공유 그림은
heads.py 가 정하고 Site.write 가 templates/base.html 의 <head> 에 넣는다. 가미분식 쪽(w/0a448707/)이면
  <title>가미분식 사장님, 화환 왔습니다 (신촌 식당)</title>
  <meta name="description" content="12월 27일에 「신촌 맛집 추천해 줘」라고 물었더니 네이버 AI 브리핑이 추천했어요. …">
  <meta property="og:image" content="https://suk6764584.github.io/hwahwan/og/0a448707.jpg">   가미분식 간판과 화환 그림(og.py)
배포한 뒤 tests/deployed.py 가 갈래마다 쪽을 열어 제목, 설명, 공유 그림이 그 쪽 것인지 다시 본다.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "pipeline")]

import segno  # noqa: E402
from jinja2 import Environment, FileSystemLoader, StrictUndefined  # noqa: E402
from markupsafe import Markup, escape  # noqa: E402

import echo  # noqa: E402
import heads  # noqa: E402
import names  # noqa: E402
import scene as sc  # noqa: E402
from often import standing  # noqa: E402
from places import LEAVES  # noqa: E402
from words import AI, LISTED, MINE_SAYS, asked, counted_from, day, is_, missed_when, often_said, ribbon_says, soil, span, star_says, topic, when, who, years  # noqa: E402

GEN = "https://www.genrank.com/ko-kr"
REPO = "suk6764584/hwahwan"
STARS = "https://www.data.go.kr/data/15132695/fileData.do"  # 백년가게 명단
SIDO = "서울 경기 인천 강원 대전 세종 충북 충남 대구 경북 부산 울산 경남 광주 전남 전북 제주".split()
KIND_NAME = {leaf: "카페와 빵집" if name == "카페" else name for leaf, (name, _, _) in LEAVES.items()}
MINE_KINDS = ("식당", "카페", "빵집", "미용실", "네일샵", "집")
FIRST_CSS = (HERE / "static" / "first.css").read_text(encoding="utf-8")  # 첫 화면은 HTML 안에 넣고(templates/home.html), 다른 쪽은 style.css 앞에 붙여 파일 하나로 받는다
REAL = "s9"  # 가게 앞에서 휴대폰을 든 사진(static/img/front.webp) 속 가게의 앞모습(stores.json)


def callers(shop: dict) -> list[str]:
    return [a["id"] for a in shop["ais"]]


def fold(line: str) -> str:
    """달력 파일은 한 줄이 75바이트를 넘지 못한다. 넘으면 다음 줄 앞에 빈칸을 두고 잇는다(RFC 5545)."""
    out, size = "", 0
    for c in line:
        if size + len(c.encode()) > 74:
            out, size = out + "\r\n ", 1
        out, size = out + c, size + len(c.encode())
    return out


def ask(shop: dict, answer: dict | None = None) -> str:
    """이 가게가 나온 답변이 기록된 GenRank.com 질문 쪽. AI 하나의 답변을 주면 그 AI 가 답한 질문으로."""
    return f"{GEN}/q/{quote((answer or shop)['leaf'])}--{shop['region']}"


def hold_dates(html: str) -> str:
    """「12월 27일」, 「이번 주」, 질문 끝의 「추천해 줘」가 두 줄로 갈라지지 않게 본문에서만 안 끊기는 빈칸으로 바꾼다. 자료(script)와 그림(svg), 두 줄로 적는 dt 는 그대로 둔다."""
    head, tag, body = html.partition("<body>")
    parts = re.split(r"(<script.*?</script>|<svg.*?</svg>|<dt>.*?</dt>)", body, flags=re.S)
    pairs = r"(?<=\d년) (?=\d+월 \d+일[^<>]*<)|(?<=\d월) (?=\d+일[^<>]*<)|(?<=추천해) (?=줘[^<>]*<)|(?<=이번) (?=주[^<>]*<)"
    parts[::2] = [re.sub(pairs, "\u00a0", p) for p in parts[::2]]
    return head + tag + "".join(parts)


def question_head(question: str) -> Markup:
    """질문을 넣은 제목. 송명의 낫표는 반이 빈칸이라 그만큼 당기고(style.css 의 .q-in, .q-out), 낫표가 말과 떨어져 다음 줄로 가지 않게 한다."""
    first, *middle, last = question.split(" ")
    return Markup('AI한테 <span class="nb"><span class="q-in">「</span>{}</span> {} <span class="nb">{}<span class="q-out">」</span>라고</span> 물었더니').format(first, " ".join(middle), last)


def small(svg: str) -> Markup:
    """작게 놓는 가게 그림. 가게 앞과 화환을 작은 판(-c.webp)으로 바꾼다."""
    return Markup(re.sub(r"(static/img/(?:s\d+|w-[a-z-]+))\.webp", r"\1-c.webp", svg))


def packed(css: str, static: str) -> Markup:
    """HTML 의 <style> 에 넣을 모양. 주석과 줄바꿈을 빼고, 글꼴과 그림 주소를 그 쪽에서 본 주소로 바꾼다."""
    css = re.sub(r"\s+", " ", re.sub(r"/\*.*?\*/", "", css, flags=re.S)).strip()
    css = re.sub(r"([{;][\w-]+): ", r"\1:", re.sub(r"\s*([{};])\s*", r"\1", css)).replace(";}", "}")
    return Markup(re.sub(r"url\((?=fonts/|img/)", f"url({static}", css))


def later(svg: str) -> Markup:
    """처음에 안 보이는 그림. 주소를 data-href 에 두었다가 눈앞에 올 때 받는다(templates/base.html 의 near)."""
    return Markup(re.sub(r"(<image [^>]*?)href=", r"\1data-href=", svg))


def by_age(shops: list[dict]) -> list[dict]:
    """영업 허가가 이른 순서. 모르는 집은 뒤로."""
    return sorted(shops, key=lambda s: s.get("open") or "9999")


def by_decade(shops: list[dict]) -> list[tuple[str, list[dict]]]:
    """오래된 순서로 늘어놓은 가게를 십 년씩 묶는다. 1960년보다 이르면 한데 모은다."""
    groups: dict[str, list[dict]] = {}
    for s in by_age(shops):
        if s.get("open"):
            ten = int(s["open"][:3]) * 10
            groups.setdefault(f"{ten}년대" if ten >= 1960 else "1960년 이전", []).append(s)
    return list(groups.items())


def spread(shops: list[dict], most: int, each: int = 1) -> list[dict]:
    """앞에서부터 고르되 한 동네에서 each 곳까지만. 모자라면 남은 집으로 채운다."""
    seen, first, rest = Counter(), [], []
    for s in shops:
        seen[s["region"]] += 1
        (first if seen[s["region"]] <= each else rest).append(s)
    return [*first, *rest][:most]


class Site:
    """여러 주의 자료로 누리집 한 벌을 만든다."""

    def __init__(self, weeks: list[dict], out: Path, base: str, names_dir: Path | None = None):
        self.weeks, self.now, self.week = weeks, weeks[-1], weeks[-1]["week"]
        self.fresh = {w["week"] for w in weeks[-2:]}  # 가게마다 공유 그림을 따로 그릴 주
        self.monday = date.fromisoformat(self.week) + timedelta(days=8)  # 새 추천이 올라오는 날
        self.out, self.base, self.names_dir = out, base.rstrip("/") + "/", names_dir
        self.root = "/" + self.base.split("/", 3)[3]
        self.addresses: list[str] = []
        self.cards: list[tuple[str, dict, str]] = []  # 공유 그림을 그릴 (짧은 주소, 가게, 처음 불린 주)
        self.stars: list[tuple[str, dict]] = []  # 공유 그림을 그릴 (짧은 주소, 백년가게)
        self.shops = self.now["shops"]
        self.count = Counter(s["region"] for s in self.shops)
        self.hundred = self.now.get("hundred") or dict(all=0, never=0, near=0, looked={}, shops=[])
        self.prize = self.now.get("most") or dict(asked=0, names=0, top=0, at_top=0, full=0, shops=[])  # 네 주 동안 가장 많이 나온 집
        self.cited = self._cited()
        self.rare = self._rare()
        self.later = self._follow()
        aged = [s for s in by_age(self.shops) if s["aged"] and (years(s, self.week) or 0) >= 10]
        self.aged = aged  # 오래된 집이라는 뒷받침이 있는 집
        self.lead = spread([*aged, *(s for s in by_age(self.shops) if not s["aged"])], 8)  # 첫 화면에 세울 집
        self.unknown = spread([s for s in self.hundred["shops"] if not s["month"]], 10)
        past = by_age(self.weeks[-2]["shops"]) if len(self.weeks) > 1 else []
        self.wilted = spread(sorted(past, key=lambda s: (bool(self.after(s)[-1][1]), not s["aged"])), 8)  # 지난주 집은 시든 화환부터
        self.face = self._shopfronts()
        self.env = self._environment()

    # ---- 쪽 쓰기
    def write(
        self,
        template: str,
        path: str,
        *,
        title: str,
        desc: str,
        og: str = "home",
        nav: str = "",
        back: tuple[str, str] | None = None,
        data: dict | None = None,
        where: str = "",
        **ctx,
    ) -> None:
        """where 는 쪽 제목 뒤에만 붙는 동네와 업종. 이름이 같은 가게가 여러 동네에 있어 제목이 겹치지 않게 한다.
        back 은 휴대폰에서 메뉴 대신 보일 (돌아갈 주소, 이름)."""
        html = self.env.get_template(template).render(
            path=path, title=title, desc=desc, og=og, nav=nav, back=back, data=data, where=where, **ctx
        )
        html = hold_dates(re.sub(r"\n\s*(?=<)", "", html).strip())  # 태그 사이 줄바꿈만 없애 가볍게 한다
        page = self.out / path if path.endswith(".html") else self.out / path / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(html, encoding="utf-8")
        if not path.endswith(".html"):
            self.addresses.append(self.base + path)

    def _cited(self) -> dict | None:
        """AI 가 GenRank.com 을 출처로 단 답. 가장 많은 업종과 AI 하나를 골라 주마다 센 수와 답 문장을 묶는다."""
        found = self.now.get("echo") or dict(weeks={}, quotes=[])
        if not (best := echo.rise(found["weeks"], self.week)):
            return None
        said = [q for q in found["quotes"] if (q["leaf"], q["ai"]) == (best["leaf"], best["ai"])]
        return dict(best, name=LEAVES[best["leaf"]][0], quote=said[0] if said else None)

    def _rare(self) -> dict | None:
        """영업 중인 식당 가운데 네 주 동안 한 번이라도 나온 곳. never 는 100곳 중 안 나온 곳인데, 나온 몫을 올림해서 적은 쪽으로 말한다."""
        if not (r := self.now.get("rare")):
            return None
        return dict(r, never=100 - math.ceil(r["named"] * 100 / r["open"]))

    def _follow(self) -> dict[str, list[tuple[str, list[str]]]]:
        """화환을 받은 뒤 주마다 어느 AI 가 다시 불렀는지."""
        found = {}
        for i, week in enumerate(self.weeks):
            for shop in standing(week):
                key = self.code(shop)
                found[key] = [(w["week"], w.get("still", {}).get(key, [])) for w in self.weeks[i + 1 :]]
        return found

    def _shopfronts(self) -> dict[str, str]:
        """가게마다 어떤 앞모습을 줄지. 나란히 서는 줄마다 돌아가며 나눠 이웃한 집이 같은 모습으로 서지 않게 한다."""
        face: dict[str, str] = {}
        turn: Counter = Counter()

        def line_up(shops, code) -> None:
            last = ""
            for shop in shops:
                if (key := code(shop)) not in face:
                    fit = sc.fronts(shop["kind"], self.opened(shop))
                    turn[fit[0]] += fit[turn[fit[0]] % len(fit)] == last  # 바로 앞집과 같으면 하나 건너뛴다
                    face[key] = fit[turn[fit[0]] % len(fit)]
                    turn[fit[0]] += 1
                last = face[key]

        line_up(self.lead, self.code)
        line_up(self.prize["shops"], self.code)
        line_up(self.unknown, self.star_code)
        line_up(self.wilted, self.code)
        for week in reversed(self.weeks):
            line_up(sorted(by_age(standing(week)), key=lambda s: s["region"]), self.code)
        line_up(self.hundred["shops"], self.star_code)
        return face

    def _environment(self) -> Environment:
        env = Environment(
            loader=FileSystemLoader(HERE / "templates"),
            autoescape=True,
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        env.globals.update(
            first_css=packed(FIRST_CSS, f"{self.root}static/"),
            next_day=day(self.monday.isoformat()), root=self.root, base=self.base, gen=GEN, repo=REPO, stars_from=STARS, week=self.week, counted=counted_from(self.now["since"]), preview=self.now.get("preview", False), svg_defs=Markup(sc.defs(self.root)),
            ai=AI, flowers=sc.FLOWERS, day=day, when=when, span=span, years=years, who=who, callers=callers, ask=ask, about=self.about_line, about_link=self.about_link,
            town=self.town, link=self.link, after=self.after, picture=self.picture, small=small, later=later, says=lambda shop, week: ribbon_says(shop, week)[1], star_says=star_says, bloom=lambda ids: Markup("".join(f'<i class="fl {m}"></i>' for a, m in zip(AI, "abcdef") if a in ids)), is_=is_, topic=topic, most=lambda marks: Counter(marks).most_common(1)[0][0], prize=self.prize, stamps=self.stamps, missed_when=missed_when, cited=self.cited, hundred=self.hundred, star_link=self.star_link, star_picture=self.star_picture, star_asks=self.star_asks, star_looked=self.star_looked,
            towns_by_sido=self.towns_by_sido(only_with_shops=True), towns_open=set(self.count),
            kinds_now=[dict(key=k, name=n, count=c) for k, n in KIND_NAME.items() if (c := sum(s["leaf"] == k for s in self.shops))],
        )  # fmt: skip
        return env

    # ---- 가게가 놓인 자리
    @staticmethod
    def code(shop: dict) -> str:
        return names.code(shop["region"], shop["slug"])

    def link(self, shop: dict) -> str:
        return f"{self.root}w/{self.code(shop)}/"

    def town(self, shop: dict) -> dict:
        return next(w["regions"][shop["region"]] for w in reversed(self.weeks) if shop["region"] in w["regions"])

    def about_link(self, shop: dict) -> Markup:
        """about_line 과 같은 글인데 동네 이름을 누르면 그 동네로 간다."""
        text, name = escape(self.about_line(shop)), escape(self.town(shop)["name"])
        return Markup(f'<a href="{self.root}r/{shop["region"]}/">{name}</a>{text[len(name):]}') if shop["region"] in self.count else text

    def about_line(self, shop: dict) -> str:
        since = f", {shop['open'][:4]}년 허가" if shop.get("open") else ""
        return f"{self.town(shop)['name']} {shop.get('leaf_name') or shop['kind']}{since}"

    # ---- 백년가게
    @staticmethod
    def star_code(shop: dict) -> str:
        return names.code("baeknyeon", shop["slug"] + shop["addr"])

    def star_link(self, shop: dict) -> str:
        return f"{self.root}b/{self.star_code(shop)}/"

    def star_picture(self, shop: dict, uid: str) -> Markup:
        """백년가게 앞에 선 화환. 부른 AI 가 없으면 들꽃, 앞선 주에만 불렀으면 시든 꽃을 꽂는다."""
        code = self.star_code(shop)
        svg = sc.scene(
            shop["name"], self.face[code], code, shop["month"], "단골 일동", star_says(shop)[1], gone=[a for a in shop["month"] if a not in shop["now"]], root=self.root, uid=uid,
            title=f"백년가게 {shop['name']} 앞에 놓인 {'축하 화환' if shop['month'] else '들꽃 화환'}",
        )  # fmt: skip
        return Markup(svg)

    def star_asks(self, shop: dict) -> list[tuple[str, str]]:
        """이 집을 찾아본 질문들. (주소, 질문)"""
        ours = lambda leaf, region: region in shop["towns"] and LEAVES[leaf][1] in names.FOOD  # noqa: E731
        return [(slug, q) for slug, q in self.now["asks"].items() if ours(*slug.rsplit("--", 1))]

    def star_looked(self, shop: dict) -> int:
        return sum(self.hundred["looked"].get(t, 0) for t in shop["towns"])

    def star_page(self, shop: dict) -> None:
        code, town, (says, first) = self.star_code(shop), self.town(shop), star_says(shop)
        looked, group = self.star_looked(shop), "식당" if shop["kind"] == "식당" else "카페"
        if not shop["month"]:
            line = f"최근 4주 동안 AI한테 {town['name']} 맛집을 물어봤는데 답변 {looked}개에 한 번도 안 나왔어요."
            note = "최근 4주 동안 AI 추천에 없던 백년가게예요."
        elif shop["now"]:
            line = f"{day(self.week)}에 {town['name']} 맛집을 물어봤더니 {who(shop['now'])} 추천했어요."
            note = f"{day(self.week)} {who(shop['now'])} 추천한 백년가게예요."
        else:
            line = f"{who(shop['month'])} 추천한 적 있는데 {day(self.week)}에는 빠졌어요."
            note = f"{day(self.week)} AI 추천에서 빠진 백년가게예요."
        self.write(
            "hundred.html", **heads.star(shop, code, town, line), nav="100", back=(f"{self.root}100/", "백년가게"),
            data=dict(page="shop", name=shop["name"], say=first, url=f"{self.base}b/{code}/", at=f"b/{code}", ask=f"{GEN}/q/{self.star_asks(shop)[0][0]}", had=shop["now"], week=self.week, note=note),
            s=shop, says=says, first=first, line=line, hello=line if shop["month"] else "AI 추천에는 아직 없지만 단골은 알고 있어요.", looked=looked, asks=self.star_asks(shop), face=self.face[code], group=group, soils=soil(self.now["reads"], shop["region"], group),
            wreath=Markup(sc.bare(code, shop["month"], "단골 일동", first, gone=[a for a in shop["month"] if a not in shop["now"]], root=self.root)),
            qr=self.qr(f"b/{code}/"), qr_got=self.qr(f"b/{code}/#f={quote('단골 일동')}"),
        )  # fmt: skip
        self.stars.append((code, shop))

    def star_pages(self) -> None:
        shops = self.hundred["shops"]
        if not shops:
            return
        for shop in shops:
            self.star_page(shop)
        groups = {g: [s for s in shops if self.town(s)["sido"] == g] for g in SIDO}
        self.write(
            "hundreds.html", "100/", nav="100", og="100", title="우리 동네 백년가게, AI 추천에 있을까요?",
            desc=f"백년가게 {self.hundred['all']}곳 중 {self.hundred['never']}곳은 최근 4주 동안 AI 맛집 추천에 한 번도 안 나왔어요. 지역별로 찾아보세요.",
            groups=[(g, some) for g, some in groups.items() if some], lead=self.unknown,
        )  # fmt: skip

    def after(self, shop: dict) -> list[tuple[str, list[str]]]:
        return self.later.get(self.code(shop), [])

    def still(self, shop: dict) -> list[str]:
        """이번 주에 이 가게를 추천한 AI."""
        after = self.after(shop)
        return after[-1][1] if after else shop.get("now", callers(shop))

    @staticmethod
    def stamps(shop: dict) -> list[str]:
        """네 주 동안 물은 횟수만큼의 꽃. 한 줄이 한 주, 차례는 AI 순서다. 빠진 자리는 시든 꽃. 어느 주에 빠졌는지 모르면 마지막 줄에 둔다."""
        weeks = shop["asked"] // len(AI)
        named = [set(d["ais"]) for d in shop["days"]] or [{a for a in AI if shop["missed"].get(a, 0) < weeks - i} for i in range(weeks)]
        return [mark if a in week else f"{mark}x" for week in named for a, mark in zip(AI, "abcdef")]

    def gone(self, shop: dict) -> list[str]:
        """처음 부른 AI 가운데 가장 최근 답에서는 부르지 않은 곳. 이 꽃이 시든다."""
        after = self.after(shop)
        return [a for a in callers(shop) if a not in after[-1][1]] if after else []

    def opened(self, shop: dict) -> int | None:
        return int(shop["open"][:4]) if shop.get("open") else None

    def seed(self, shop: dict) -> str:
        return shop["region"] + shop["slug"]

    def picture(self, shop: dict, week: str, uid: str) -> Markup:
        """가게 앞에 화환이 선 그림."""
        svg = sc.scene(
            shop["name"], self.face[self.code(shop)], self.seed(shop), callers(shop), "단골 일동", ribbon_says(shop, week)[1],
            gone=self.gone(shop), missed=shop.get("missed"), root=self.root, uid=uid, title=f"{shop['name']} 앞에 놓인 축하 화환. {who(callers(shop), tail=False)} 추천",
        )  # fmt: skip
        return Markup(svg)

    def towns_by_sido(self, only_with_shops: bool) -> list[tuple[str, list[dict]]]:
        groups: dict[str, list[dict]] = {}
        for key, t in self.now["regions"].items():
            if self.count[key] or not only_with_shops:
                groups.setdefault(t["sido"], []).append(dict(key=key, name=t["name"], count=self.count[key]))
        order = sorted(groups, key=lambda g: SIDO.index(g) if g in SIDO else len(SIDO))
        return [(g, sorted(groups[g], key=lambda t: t["name"])) for g in order]

    def qr(self, path: str) -> Markup:
        return Markup(segno.make(self.base + path, error="m", mask=2).svg_inline(scale=4, border=0))

    # ---- 쪽마다 정하는 것
    def back_to(self, shop: dict) -> tuple[str, str]:
        """가게 쪽에서 돌아갈 곳. 이번 주에 새로 나온 가게가 있는 동네면 그 동네, 아니면 첫 화면."""
        here = shop["region"] in self.count
        return (f"{self.root}r/{shop['region']}/", f"{self.town(shop)['name']} 가게") if here else (self.root, "이번 주 가게")

    def shop_page(self, shop: dict, week: str) -> None:
        code, town = self.code(shop), self.town(shop)
        says, first = ribbon_says(shop, week)
        if "hits" in shop:  # 네 주 동안 가장 많이 나온 집
            page, line, note = "often.html", f"{often_said(shop)} 전국에서 가장 많이 나온 가게예요.", f"4주 동안 {shop['asked']}번 중 {shop['hits']}번 추천된 가게예요."
        else:
            topics = [{"식당": "맛집"}.get(g := LEAVES[a["leaf"]][2], g) for a in shop["ais"]]
            line = asked(shop, week, town["name"], list(dict.fromkeys(topics))) + " 전에는 안 나오던 가게예요."
            page, note = "shop.html", f"{day(week)} {who(callers(shop))} 처음 추천했어요."
        self.write(
            page, **heads.shop(shop, code, town, line, week in self.fresh), back=self.back_to(shop),
            data=dict(page="shop", name=shop["name"], say=first, url=f"{self.base}w/{code}/", at=f"w/{code}", ask=ask(shop), had=self.still(shop), week=self.week, note=note),
            s=shop, of=week, same_question=sum(x["region"] == shop["region"] and x["leaf"] == shop["leaf"] for x in self.shops), says=says, first=first, line=line, hello=line, face=self.face[code], group=LEAVES[shop["leaf"]][2], soils=soil(self.now["reads"], shop["region"], LEAVES[shop["leaf"]][2]),
            wreath=Markup(sc.bare(self.seed(shop), callers(shop), "단골 일동", first, gone=self.gone(shop), missed=shop.get("missed"), root=self.root)),
            qr=self.qr(f"w/{code}/"), qr_got=self.qr(f"w/{code}/#f={quote('단골 일동')}"),
        )  # fmt: skip
        if week in self.fresh:
            self.cards.append((code, shop, week))

    def home_page(self) -> None:
        past, stars = self.last_week(), self.hundred
        bakeries = [s for s in by_age(self.shops) if s["kind"] == "빵집"]  # 계산대 사진이 빵집이라 그 주에 처음 나온 빵집을 얹는다. 이름만 들어도 빵집이고 짧은 곳부터
        host = min(bakeries, key=lambda s: (not re.search("빵|베이커리|제과|과자", s["name"]), len(s["name"]) > 8), default=self.lead[0])
        says = ribbon_says(host, self.week)[1]
        real = min((s for s in self.lead if s["kind"] == "식당"), key=lambda s: (self.face[self.code(s)] != REAL, len(s["name"]) > 5), default=host)  # 가게 앞 사진과 앞모습이 같고, 간판 이름이 사진 속 휴대폰에 가릴 만큼 짧은 곳
        found = f" 식당 100곳 중 {self.rare['never']}곳은 4주 동안 한 번도 안 나왔어요." if self.rare else ""
        found += f" 처음 나온 가게 10곳 중 {past['of_ten']}곳은 한 주 만에 빠져요." if past else ""
        best = self.prize
        found += f" 4주 동안 {best['asked']}번 물어 다 나온 가게는 {'전국에 ' + str(best['full']) + '곳이에요' if best['full'] else '전국에 한 곳도 없어요'}." if best["shops"] else ""
        self.write(
            "home.html", "", nav="now", title="화환 왔습니다 - AI 추천에 처음 뜬 동네 가게에 화환 보내기",
            desc=f"챗GPT, 네이버 AI가 이번 주에 처음 추천한 동네 가게 {len(self.shops):,}곳에 화환을 보내 보세요.{found}",
            shops=self.shops, lead=self.lead, old=self.aged, monday=self.monday, got=self.now.get("questions", 0), asked_all=self.now.get("asked", 0), past=past, bed=self.flower_bed(),
            host=host, host_says=says, host_scene=later(small(self.picture(host, self.week, "j"))),
            host_wreath=later(small(sc.bare(self.seed(host), callers(host), "단골 일동", says, gone=self.gone(host), root=self.root, uid="k"))),
            rare=self.rare, real=real,
            real_scene=later(small(sc.scene(
                real["name"], REAL, self.seed(real), callers(real), "단골 일동", ribbon_says(real, self.week)[1], gone=self.gone(real), missed=real.get("missed"),
                root=self.root, uid="r", title=f"휴대폰 카메라에 비친 {real['name']} 앞에 화환이 서 있는 모습", part=(186, 575),
            ))),
            kitchen=later(small(sc.scene("엄마네 부엌", sc.fronts("집", None)[0], "home", [], "큰아들", "엄마 밥이 1등", root=self.root, uid="m", title="아파트 현관 앞에 놓인 들꽃 화환"))),
            sharp=re.findall(r'href="(.*?-c\.webp)"', small(self.picture(self.lead[0], self.week, "h0")))[:2],
        )  # fmt: skip

    def last_week(self) -> dict | None:
        """지난주에 처음 나온 가게가 이번 주에 몇 곳이나 남았는지. 화환 열 개로 줄여 보여 줄 그림 이름도 함께 준다."""
        if len(self.weeks) < 2 or not self.weeks[-2]["shops"]:
            return None
        past = self.weeks[-2]
        again, count = sum(bool(self.after(s)[-1][1]) for s in past["shops"]), len(past["shops"])
        of_ten = min(9, max(1, round((count - again) * 10 / count)))
        ais = ["claude", "naver-aitab", "gemini", "naver-briefing", "google-overview", "chatgpt"]
        ten = [ais[i % 6] + ("" if i < 10 - of_ten else "-dry") for i in range(10)]
        return dict(week=past["week"], all=count, again=again, of_ten=of_ten, ten=ten)

    def bloom_life(self) -> list[dict]:
        """꽃(AI)마다 한 주를 넘긴 몫. 지난주에 처음 추천한 가게를 이번 주에도 추천했는지 센다. 오래가는 꽃부터."""
        rows = []
        for a in AI:
            first = [s for s in (self.weeks[-2]["shops"] if len(self.weeks) > 1 else []) if a in callers(s)]
            if first:
                still = sum(a in self.after(s)[-1][1] for s in first)
                rows.append(dict(id=a, first=len(first), still=still, share=round(still * 100 / len(first))))
        return sorted(rows, key=lambda r: -r["still"] / r["first"])

    def flower_bed(self) -> list[tuple[str, int, list[str]]]:
        """백년가게 하나에 꽃 한 송이. (이름, 몇 곳, 꽃 표시). 표시는 style.css 의 .fl 과 같다: AI 차례 a~f, 시들었으면 x 를 붙이고, 들꽃은 w, 모름은 n."""
        mark, shops = dict(zip(AI, "abcdef")), self.hundred["shops"]
        now = [mark[s["now"][0]] for s in shops if s["now"]]
        dry = [f"{mark[s['month'][0]]}x" for s in shops if s["month"] and not s["now"]]
        near, never = self.hundred["near"], self.hundred["never"]
        groups = [("이번 주에 추천됨", now), ("이번 주에 빠짐", dry), ("이름이 비슷해서 모름", ["n"] * near), ("한 번도 안 나옴", ["w"] * never)]
        return [(name, len(marks), marks) for name, marks in groups if marks]

    def last_page(self) -> None:
        """지난주에 처음 나온 가게들. 이번 주 답변에서 빠진 집은 꽃이 시들어 있다."""
        if not (past := self.last_week()):
            return
        gone, shops = past["all"] - past["again"], self.weeks[-2]["shops"]
        self.write(
            "list.html", "last/", nav="now", title=f"지난주에 처음 나온 가게 {past['all']:,}곳, 이번 주에는?",
            desc=f"{day(past['week'])}에 처음 나온 가게 {past['all']:,}곳 중 {gone:,}곳이 {day(self.week)} AI 답변에서 빠졌어요. 빠진 가게는 화환 꽃이 시들어요.",
            h1=f"지난주 {past['all']:,}곳 중 {gone:,}곳은 이번 주에 빠졌어요", lead="추천에서 빠지면 화환 꽃이 시들고, 다시 나오면 살아나요.", of=past["week"],
            source=dict(what="지역 지수", href=f"{GEN}/r", weeks=f"{day(past['week'])}과 {when(self.week)}"), shops=self.wilted, table=[], asks=[], rows=by_decade(self.oldest(shops)), rows_title="1999년까지 영업 허가를 받은 가게", stars=[], life=self.bloom_life(), past=past,
        )  # fmt: skip

    @staticmethod
    def oldest(shops: list[dict]) -> list[dict]:
        """2000년이 되기 전에 영업 허가를 받은 가게. 중간에 끊으면 십 년마다 적는 숫자가 틀리므로 해로 나눈다."""
        return [s for s in by_age(shops) if s.get("open", "9999") < "2000"]

    def sent_page(self) -> None:
        self.write("sent.html", "sent/", nav="sent", title="내가 보낸 화환, 이번 주에도 그대로일까요?", desc="보낸 화환이 모이는 곳이에요. 월요일마다 새 추천이 올라오면 꽃이 그대로인지 시들었는지 볼 수 있어요.")

    def town_pages(self) -> None:
        when = day(self.week)
        self.write(
            "towns.html", "r/", nav="now", title="동네별로 보기: 이번 주 AI 추천에 처음 나온 가게", desc=f"전국 {len(self.now['regions'])}개 동네에서 이번 주 AI 추천에 처음 나온 가게를 볼 수 있어요.",
            h1="동네별로 보기", lead=f"숫자는 {when}에 처음 나온 가게 수예요.",
        )  # fmt: skip
        for key in self.count:
            here = by_age([s for s in self.shops if s["region"] == key])
            town = self.town(here[0])
            leaves = [leaf for leaf in LEAVES if any(s["leaf"] == leaf for s in here)]
            asks = [
                dict(
                    leaf=leaf,
                    region=key,
                    q=next(s["q"] for s in here if s["leaf"] == leaf),
                    count=sum(s["leaf"] == leaf for s in here),
                )
                for leaf in leaves
            ]
            self.write(
                "list.html", **heads.town(key, town, here, when, self.code(here[0])), nav="now",
                h1=f"{town['name']}에서 AI가 새로 추천한 가게", of=self.week,
                lead=Markup(f'<a href="{GEN}/r/{key}">{when} AI 답변</a>에 {town["name"]} 가게 {len(here)}곳이 처음 나왔어요. 사장님은 아직 모르실 거예요.'),
                source=dict(what=f"{town['name']} 지수", href=f"{GEN}/r/{key}", weeks=None), shops=here[:24], table=here, asks=asks, rows=[], rows_title="", stars=[s for s in self.hundred["shops"] if key in s["towns"]],
            )  # fmt: skip
        for slug, asked in ({f"{s['leaf']}--{s['region']}": s["q"] for s in self.shops} | self.now["asks"]).items():
            self.question_page(slug, asked, when)

    def question_page(self, slug: str, asked: str, when: str) -> None:
        """질문마다 한 쪽. 이번 주에 새로 나온 가게가 없으면 가장 가까운 앞선 주에 처음 나온 가게를 보여 준다."""
        leaf, region = slug.rsplit("--", 1)
        by_week = [(w["week"], by_age([s for s in w["shops"] if (s["leaf"], s["region"]) == (leaf, region)])) for w in reversed(self.weeks)]
        new, (of, some) = by_week[0][1], next((x for x in by_week if x[1]), by_week[0])
        href, here = f"{GEN}/q/{slug}", dict(leaf=leaf, region=region)
        if new:
            lead = f'최근 4주 동안 <a href="{href}">GenRank.com 답변</a>에 {new[0]["names"]}곳이 나왔고, 그중 {when}에 처음 나온 가게는 {len(new)}곳이에요.'
        else:
            lead = f'{when} <a href="{href}">GenRank.com 답변</a>에는 새로 나온 가게가 없었어요.' + (f" 아래는 {day(of)}에 처음 나온 가게 {len(some)}곳이에요." if some else "")
        self.write(
            "list.html", **heads.question(slug, asked, new, some, when, self.code(some[0]) if some else "home"), nav="now", back=self.back_to(here),
            h1=question_head(asked), of=of, lead=Markup(lead),
            source=dict(what="답변 전체", href=href, weeks=None), shops=some, table=[], asks=[], rows=[], rows_title="", stars=[],
        )  # fmt: skip

    def kind_pages(self) -> None:
        when = day(self.week)
        for leaf, name in KIND_NAME.items():
            some = by_age([s for s in self.shops if s["leaf"] == leaf])
            if not some:
                continue
            self.write(
                "list.html", **heads.kind(leaf, name, some, when, self.code(some[0])), nav="now",
                h1=f"이번 주 AI가 새로 추천한 {name}", of=self.week,
                lead=Markup(f'<a href="{GEN}/c/{leaf}">{when} AI 답변</a>에 전국 {len({s["region"] for s in some})}개 동네에서 {len(some):,}곳이 처음 나왔어요. 오래된 가게부터 보여 드려요.'),
                source=dict(what=f"{LEAVES[leaf][0]} 지수", href=f"{GEN}/c/{leaf}", weeks=None), shops=some[:16], table=[], asks=[], rows=by_decade(some), rows_title="영업 허가를 받은 해", stars=[],
            )  # fmt: skip

    def old_page(self) -> None:
        old = self.oldest(self.shops)
        if not old:
            return
        self.write(
            "list.html", "old/", nav="now", og=self.code(old[0]), title="오래된 가게부터 보기: 이번 주 AI 추천에 처음 나온 곳",
            desc=f"이번 주 AI 추천에 처음 나온 가게를 오래된 순서로 볼 수 있어요. 가장 오래된 곳은 {old[0]['open'][:4]}년에 영업 허가를 받은 {old[0]['name']}이에요.",
            h1="오래된 가게인데 이제야 나왔어요", of=self.week,
            lead=Markup(f'<a href="{GEN}/r">{day(self.week)} AI 답변</a>에 처음 나온 가게 중 {len(old)}곳은 1999년까지 영업 허가를 받은 집이에요.'),
            source=dict(what="지역 지수", href=f"{GEN}/r", weeks=None), shops=old[:12], table=[], asks=[], rows=by_decade(old), rows_title="영업 허가를 받은 해", stars=[],
        )  # fmt: skip

    def mine_page(self) -> None:
        """목록에 없는 단골집. 이름 찾기는 브라우저가 하고, 여기서는 필요한 표만 건넨다."""
        self.write(
            "mine.html", "mine/", nav="mine", og="mine", title="단골집에 화환 보내기", desc="가게 이름을 적으면 간판에 들어가요. AI 추천에 있는 가게인지도 찾아 드려요. 엄마네 부엌도 돼요.",
            kinds=MINE_KINDS, says=MINE_SAYS, all_towns=self.towns_by_sido(only_with_shops=False),
            front=Markup(sc.scene("단골집", sc.fronts("식당", None)[0], "mine", [], "단골 일동", MINE_SAYS[0], root=self.root, uid="a", title="가게 앞에 놓인 화환")),
            wreath=Markup(sc.bare("mine", [], "단골 일동", MINE_SAYS[0], root=self.root)),
            data=dict(
                page="mine", name="단골집", say=MINE_SAYS[0], listed=LISTED, url=f"{self.base}mine/", gen=GEN, day=day(self.week), week=self.week,
                ais=list(AI.items()), stores=sc.STORES, cells=sc.cells(), box=sc.BOX,
            ),
        )  # fmt: skip
        if self.names_dir and self.names_dir.exists():
            this_week = self.names_dir / self.week
            shutil.copytree(
                this_week if this_week.exists() else self.names_dir,
                self.out / "n",
                ignore=shutil.ignore_patterns("2*"),
            )

    def finder(self) -> None:
        """첫 화면에서 이름으로 찾을 때 쓰는 표. 이번 주 가게, 지난 몇 주 가게, 백년가게 차례. 한 가게는 한 번만 담는다."""
        rows, seen = [], set()
        for week in reversed(self.weeks):
            new = "이번 주 새로 추천" if week is self.now else f"{day(week['week'])} 처음 추천"
            for s in standing(week):
                how = f"{s['asked']}번 중 {s['hits']}번 추천" if "hits" in s else new
                if (key := (s["region"], names.norm(s["name"]))) not in seen:
                    seen.add(key)
                    rows.append([s["name"], f"{self.town(s)['name']} {s['leaf_name']}, {how}", f"w/{self.code(s)}/"])
        for s in self.hundred["shops"]:
            if not any((town, names.norm(s["name"])) in seen for town in s["towns"]):
                rows.append([s["name"], f"{self.town(s)['name']} {s['kind']}, 백년가게", f"b/{self.star_code(s)}/"])
        (self.out / "n").mkdir(exist_ok=True)
        (self.out / "n" / "shops.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def now_table(self) -> None:
        """보낸 화환이 이번 주에도 그대로인지 볼 때 쓰는 표. 쪽이 있는 가게마다 이번 주에 추천한 AI 를 여섯 자리로 적는다."""
        bits = lambda ids: sum(1 << i for i, a in enumerate(AI) if a in ids)  # noqa: E731
        now = {f"w/{self.code(s)}": bits(self.still(s)) for week in self.weeks for s in standing(week)}
        now |= {f"b/{self.star_code(s)}": bits(s["now"]) for s in self.hundred["shops"]}
        table = dict(week=self.week, day=day(self.week), monday=day(self.monday.isoformat()), ais=list(AI.items()), now=now)
        (self.out / "n").mkdir(exist_ok=True)
        (self.out / "n" / "now.json").write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def reminder(self) -> None:
        """월요일 아침 9시 달력 알림(네 번). 새 추천이 올라온 뒤라 보낸 화환이 시들었는지 볼 수 있다."""
        where = f"{self.base}sent/"
        lines = [
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hwahwan//KO", "METHOD:PUBLISH", "BEGIN:VEVENT", "UID:monday@hwahwan",
            f"DTSTAMP:{self.monday:%Y%m%d}T000000Z", f"DTSTART:{self.monday:%Y%m%d}T000000Z", "DURATION:PT10M", "RRULE:FREQ=WEEKLY;COUNT=4",
            "SUMMARY:보낸 화환이 시들었는지 보기", f"DESCRIPTION:새 추천이 올라왔어요. {where}", f"URL:{where}",
            "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:보낸 화환이 시들었는지 보기", "TRIGGER:PT0M", "END:VALARM", "END:VEVENT", "END:VCALENDAR",
        ]  # fmt: skip
        (self.out / "monday.ics").write_bytes("".join(fold(line) + "\r\n" for line in lines).encode("utf-8"))

    def build(self, og: bool = False) -> None:
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        shutil.copytree(HERE / "static", static := self.out / "static")
        (static / "first.css").unlink()
        (static / "style.css").write_text(FIRST_CSS + "\n" + (HERE / "static" / "style.css").read_text(encoding="utf-8"), encoding="utf-8")
        done = set()
        for week in reversed(self.weeks):
            for shop in standing(week):
                if (code := self.code(shop)) not in done:
                    done.add(code)
                    self.shop_page(shop, week["week"])
        self.home_page()
        self.last_page()
        self.sent_page()
        self.star_pages()
        self.town_pages()
        self.kind_pages()
        self.old_page()
        self.mine_page()
        self.finder()
        self.now_table()
        self.reminder()
        self.write(
            "about.html",
            "about/",
            title="화환 왔습니다 만든 방법",
            desc="처음 나온 가게를 찾는 방법, 영업 중인지 확인하는 방법, 꽃이 시드는 기준, 가게를 내리는 방법을 적어 뒀어요.",
            asked=self.now.get("asked", 0),
            rare=self.rare,
        )
        self.write("towns.html", "404.html", title="없는 페이지예요", desc="주소가 바뀌었거나 내린 가게예요. 동네별로 다시 찾아보세요.",
                   h1="없는 페이지예요", lead="주소가 바뀌었거나 사장님 부탁으로 내린 가게예요. 아래에서 동네를 골라 보세요.")  # fmt: skip
        self._for_search()
        print(f"쪽 {len(self.addresses) + 1}개, 처음 불린 가게 {len(done)}곳, 백년가게 {len(self.stars)}곳")
        if og:
            from og import draw

            draw(self)

    def _for_search(self) -> None:
        """검색엔진과 AI 검색이 쪽을 모두 찾게 한다."""
        urls = "".join(f"<url><loc>{a}</loc><lastmod>{self.week}</lastmod></url>" for a in self.addresses)
        (self.out / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
            encoding="utf-8",
        )
        (self.out / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\nSitemap: {self.base}sitemap.xml\n", encoding="utf-8"
        )
        (self.out / ".nojekyll").write_text("")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", nargs="*", help="주간 자료. 안 적으면 data/weeks 의 최근 6주")
    ap.add_argument("--names", default=str(ROOT / "data" / "names"))
    ap.add_argument("--out", default="dist")
    ap.add_argument("--base", default="http://localhost:8123/")
    ap.add_argument("--og", action="store_true", help="공유 그림까지 그린다(크롬이 있어야 함)")
    o = ap.parse_args()
    files = [Path(p) for p in o.data] or sorted((ROOT / "data" / "weeks").glob("*.json"))[-6:]
    if not files:
        raise SystemExit(
            "data/weeks 에 자료가 없습니다. python pipeline/build_data.py 로 받거나 tests/sample/week.json 을 넣어 보세요."
        )
    weeks = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    Site(weeks, Path(o.out), o.base, Path(o.names)).build(o.og)


if __name__ == "__main__":
    main()

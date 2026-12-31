"""data/weeks/*.json → 정적 쪽(dist/). 서버 없이 열리고, 화면 글은 모두 첫 HTML 에 들어 있다.

쓰는 법: python site/build.py [주간 자료 …] [--names 이름표 폴더] [--out dist] [--base https://…/] [--og]

화면 글은 templates/ 에, 화환이 선 그림은 scene.py 에 있다. 여기서는 어느 가게를 어느 쪽에 놓을지만 정한다.
"""

from __future__ import annotations

import argparse
import json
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
from markupsafe import Markup  # noqa: E402

import names  # noqa: E402
import scene as sc  # noqa: E402
from places import LEAVES  # noqa: E402
from words import AI, LISTED, MINE_SAYS, asked, counted_from, day, ribbon_says, soil, span, star_says, when, who, years  # noqa: E402

GEN = "https://www.genrank.com/ko-kr"
REPO = "suk6764584/hwahwan"
STARS = "https://www.data.go.kr/data/15132695/fileData.do"  # 백년가게 명단
SIDO = "서울 경기 인천 강원 대전 세종 충북 충남 대구 경북 부산 울산 경남 광주 전남 전북 제주".split()
KIND_NAME = {leaf: "카페와 빵집" if name == "카페" else name for leaf, (name, _, _) in LEAVES.items()}
MINE_KINDS = ("식당", "카페", "빵집", "미용실", "네일샵", "집")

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


def by_age(shops: list[dict]) -> list[dict]:
    """영업 허가가 이른 순서. 모르는 집은 뒤로."""
    return sorted(shops, key=lambda s: s.get("open") or "9999")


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
        self.later = self._follow()
        aged = [s for s in by_age(self.shops) if s["aged"] and (years(s, self.week) or 0) >= 10]
        self.aged = aged  # 오래된 집이라는 뒷받침이 있는 집
        self.lead = spread([*aged, *(s for s in by_age(self.shops) if not s["aged"])], 12)  # 첫 화면에 세울 집
        self.unknown = spread([s for s in self.hundred["shops"] if not s["month"]], 10)
        past = by_age(self.weeks[-2]["shops"]) if len(self.weeks) > 1 else []
        self.wilted = spread(sorted(past, key=lambda s: (bool(self.after(s)[-1][1]), not s["aged"])), 8)  # 지난주 집은 시든 화환부터
        self.face = self._shopfronts()
        self.env = self._environment()

    def _follow(self) -> dict[str, list[tuple[str, list[str]]]]:
        """화환을 받은 뒤 주마다 어느 AI 가 다시 불렀는지."""
        found = {}
        for i, week in enumerate(self.weeks):
            for shop in week["shops"]:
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
        line_up(self.unknown, self.star_code)
        line_up(self.wilted, self.code)
        for week in reversed(self.weeks):
            line_up(sorted(by_age(week["shops"]), key=lambda s: s["region"]), self.code)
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
            next_day=day(self.monday.isoformat()), root=self.root, base=self.base, gen=GEN, repo=REPO, stars_from=STARS, week=self.week, counted=counted_from(self.now["since"]), preview=self.now.get("preview", False), svg_defs=Markup(sc.DEFS),
            ai=AI, flowers=sc.FLOWERS, day=day, when=when, span=span, years=years, who=who, callers=callers, ask=ask, about=self.about_line,
            town=self.town, link=self.link, after=self.after, picture=self.picture, hundred=self.hundred, star_link=self.star_link, star_picture=self.star_picture, star_asks=self.star_asks, star_looked=self.star_looked,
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

    def about_line(self, shop: dict) -> str:
        since = f", {shop['open'][:4]}년 허가" if shop.get("open") else ""
        return f"{self.town(shop)['name']} {shop.get('leaf_name') or shop['kind']}{since}"

    # ---- 백년가게
    @staticmethod
    def star_code(shop: dict) -> str:
        return names.code("baeknyeon", shop["slug"] + shop["addr"])

    def star_link(self, shop: dict) -> str:
        return f"{self.root}b/{self.star_code(shop)}/"

    def star_picture(self, shop: dict, uid: str, lazy: bool = False) -> Markup:
        """백년가게 앞에 선 화환. 부른 AI 가 없으면 들꽃, 앞선 주에만 불렀으면 시든 꽃을 꽂는다."""
        code = self.star_code(shop)
        svg = sc.scene(
            shop["name"], self.face[code], code, shop["month"], "단골 일동", star_says(shop)[1], gone=[a for a in shop["month"] if a not in shop["now"]], root=self.root, uid=uid,
            title=f"백년가게 {shop['name']} 앞에 놓인 {'축하 화환' if shop['month'] else '들꽃 화환'}",
        )  # fmt: skip
        return Markup(svg.replace("<image ", '<image loading="lazy" ') if lazy else svg)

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
            title = f"{shop['name']}, AI 추천에 없는 백년가게"
            line = f"최근 4주 동안 AI한테 {town['name']} 맛집을 물어봤는데 답변 {looked}개에 한 번도 안 나왔어요."
        elif shop["now"]:
            title = f"{shop['name']}, AI {len(shop['now'])}개가 추천한 백년가게"
            line = f"{day(self.week)}에 {town['name']} 맛집을 물어봤더니 {who(shop['now'])} 추천했어요."
        else:
            title = f"{shop['name']}, 이번 주 AI 추천에서 빠진 백년가게"
            line = f"{who(shop['month'])} 추천한 적 있는데 {day(self.week)}에는 빠졌어요."
        self.write(
            "hundred.html", f"b/{code}/", nav="100", title=title, where=f"{town['name']} {shop['kind']}", desc=f"{line} {town['full']}에 있는 백년가게예요.", og=code,
            data=dict(page="shop", name=shop["name"], say=first, url=f"{self.base}b/{code}/", at=f"b/{code}", had=shop["now"], week=self.week),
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
        return after[-1][1] if after else callers(shop)

    def gone(self, shop: dict) -> list[str]:
        """처음 부른 AI 가운데 가장 최근 답에서는 부르지 않은 곳. 이 꽃이 시든다."""
        after = self.after(shop)
        return [a for a in callers(shop) if a not in after[-1][1]] if after else []

    def opened(self, shop: dict) -> int | None:
        return int(shop["open"][:4]) if shop.get("open") else None

    def seed(self, shop: dict) -> str:
        return shop["region"] + shop["slug"]

    def picture(self, shop: dict, week: str, uid: str, lazy: bool = False) -> Markup:
        """가게 앞에 화환이 선 그림."""
        svg = sc.scene(
            shop["name"], self.face[self.code(shop)], self.seed(shop), callers(shop), "단골 일동", ribbon_says(shop, week)[1],
            gone=self.gone(shop), root=self.root, uid=uid, title=f"{shop['name']} 앞에 놓인 축하 화환. {who(callers(shop), tail=False)} 추천",
        )  # fmt: skip
        return Markup(svg.replace("<image ", '<image loading="lazy" ') if lazy else svg)

    def towns_by_sido(self, only_with_shops: bool) -> list[tuple[str, list[dict]]]:
        groups: dict[str, list[dict]] = {}
        for key, t in self.now["regions"].items():
            if self.count[key] or not only_with_shops:
                groups.setdefault(t["sido"], []).append(dict(key=key, name=t["name"], count=self.count[key]))
        order = sorted(groups, key=lambda g: SIDO.index(g) if g in SIDO else len(SIDO))
        return [(g, sorted(groups[g], key=lambda t: t["name"])) for g in order]

    def qr(self, path: str) -> Markup:
        return Markup(segno.make(self.base + path, error="m", mask=2).svg_inline(scale=4, border=0))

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
        data: dict | None = None,
        where: str = "",
        **ctx,
    ) -> None:
        """where 는 쪽 제목 뒤에만 붙는 동네와 업종. 이름이 같은 가게가 여러 동네에 있어 제목이 겹치지 않게 한다."""
        html = self.env.get_template(template).render(
            path=path, title=title, desc=desc, og=og, nav=nav, data=data, where=where, **ctx
        )
        html = re.sub(r"\n\s*(?=<)", "", html).strip()  # 태그 사이 줄바꿈만 없애 가볍게 한다
        page = self.out / path if path.endswith(".html") else self.out / path / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(html, encoding="utf-8")
        if not path.endswith(".html"):
            self.addresses.append(self.base + path)

    def shop_page(self, shop: dict, week: str) -> None:
        code, town = self.code(shop), self.town(shop)
        says, first = ribbon_says(shop, week)
        topics = [{"식당": "맛집"}.get(g := LEAVES[a["leaf"]][2], g) for a in shop["ais"]]
        line = asked(shop, week, town["name"], list(dict.fromkeys(topics))) + " 전에는 안 나오던 가게예요."
        self.write(
            "shop.html", f"w/{code}/", title=f"{shop['name']} 사장님, 화환 왔습니다", where=f"{town['name']} {shop['leaf_name']}", desc=f"{line} 단골이 보낸 축하 화환이에요.", og=code if week in self.fresh else "home",
            data=dict(page="shop", name=shop["name"], say=first, url=f"{self.base}w/{code}/", at=f"w/{code}", had=self.still(shop), week=self.week),
            s=shop, of=week, says=says, first=first, line=line, hello=line, face=self.face[code], group=LEAVES[shop["leaf"]][2], soils=soil(self.now["reads"], shop["region"], LEAVES[shop["leaf"]][2]),
            wreath=Markup(sc.bare(self.seed(shop), callers(shop), "단골 일동", first, gone=self.gone(shop), root=self.root)),
            qr=self.qr(f"w/{code}/"), qr_got=self.qr(f"w/{code}/#f={quote('단골 일동')}"),
        )  # fmt: skip
        if week in self.fresh:
            self.cards.append((code, shop, week))

    def home_page(self) -> None:
        self.write(
            "home.html", "", title="화환 왔습니다 - AI 추천에 처음 뜬 동네 가게에 화환 보내기",
            desc=f"챗GPT, 네이버 AI가 이번 주에 처음 추천한 동네 가게 {len(self.shops):,}곳. 사장님은 아마 모르실 거예요. 리본에 한마디 적어 화환을 보내 보세요.",
            shops=self.shops, lead=self.lead, old=self.aged[:10], oldest=years(self.aged[0], self.week) if self.aged else 0,
            monday=self.monday, got=self.now.get("questions", 0), asked_all=self.now.get("asked", 0), past=self.last_week(),
            calls=Counter(a for s in self.shops for a in callers(s)), soils={r["id"]: r for r in soil(self.now["reads"], "all")},
            unknown=self.unknown, found=[s for s in by_age(self.shops) if s["hundred"]],
            kitchen=Markup(sc.scene("엄마네 부엌", sc.fronts("집", None)[0], "home", [], "큰아들", "엄마 밥이 1등", root=self.root, uid="m", title="아파트 현관 앞에 놓인 들꽃 화환")),
        )  # fmt: skip

    def last_week(self) -> dict | None:
        """지난주에 세운 화환이 이번 주에 몇 개나 남았는지."""
        if len(self.weeks) < 2:
            return None
        past = self.weeks[-2]
        again = sum(bool(self.after(s)[-1][1]) for s in past["shops"])
        return dict(
            week=past["week"],
            all=len(past["shops"]),
            again=again,
            shops=self.wilted,
        )

    def town_pages(self) -> None:
        when = day(self.week)
        self.write(
            "towns.html", "r/", nav="r", title="동네별로 보기: 이번 주 AI 추천에 처음 나온 가게", desc=f"전국 {len(self.now['regions'])}개 동네에서 이번 주 AI 추천에 처음 나온 가게를 볼 수 있어요.",
            h1="동네별로 보기", lead=f"숫자는 {when}에 처음 나온 가게 수예요.",
        )  # fmt: skip
        for key in self.count:
            here = by_age([s for s in self.shops if s["region"] == key])
            town, first = self.town(here[0]), ", ".join(s["name"] for s in here[:5])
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
                "list.html", f"r/{key}/", nav="r", og=self.code(here[0]), title=f"{town['name']}에서 AI가 새로 추천한 가게 {len(here)}곳", desc=f"{when}에 {town['full']} AI 추천에 처음 나온 가게예요. {first} 등 {len(here)}곳.",
                kick="", h1=f"{town['name']}에서 AI가 새로 추천한 가게 {len(here)}곳", lead=f"{when}에 처음 나왔어요. 아는 가게가 있으면 사장님께 알려 주세요.",
                source=dict(what=f"{town['name']} 지수", href=f"{GEN}/r/{key}"), shops=here[:24], table=here, asks=asks, rows=[], stars=[s for s in self.hundred["shops"] if key in s["towns"]],
            )  # fmt: skip
            for a in asks:
                self.question_page([s for s in here if s["leaf"] == a["leaf"]], town, when)

    def question_page(self, some: list[dict], town: dict, when: str) -> None:
        s = some[0]
        self.write(
            "list.html", f"q/{s['leaf']}--{s['region']}/", nav="r", og=self.code(s), title=f"{s['q']}: 이번 주 새로 나온 가게 {len(some)}곳",
            desc=f"AI한테 「{s['q']}」라고 물었을 때 {when}에 처음 나온 가게예요. {', '.join(x['name'] for x in some[:6])}.",
            kick="AI에 물어본 질문", h1=s["q"], lead=f"최근 4주 동안 {s['names']}곳이 나왔고, 그중 {when}에 처음 나온 가게는 {len(some)}곳이에요.",
            source=dict(what="답변 전체", href=ask(s)), shops=some, table=[], asks=[], rows=[], stars=[],
        )  # fmt: skip

    def kind_pages(self) -> None:
        when = day(self.week)
        for leaf, name in KIND_NAME.items():
            some = by_age([s for s in self.shops if s["leaf"] == leaf])
            if not some:
                continue
            self.write(
                "list.html", f"c/{leaf}/", nav="r", og=self.code(some[0]), title=f"이번 주 AI가 새로 추천한 {name} {len(some):,}곳", desc=f"전국 {name} {len(some):,}곳이 {when}에 처음 나왔어요. {', '.join(s['name'] for s in some[:6])} 등.",
                kick="", h1=f"이번 주 AI가 새로 추천한 {name}", lead=f"전국 {len({s['region'] for s in some})}개 동네에서 {len(some):,}곳이 처음 나왔어요. 오래된 가게부터 보여 드려요.",
                source=dict(what=f"{LEAVES[leaf][0]} 지수", href=f"{GEN}/c/{leaf}"), shops=some[:16], table=[], asks=[], rows=[s for s in some if s.get("open")][:200], stars=[],
            )  # fmt: skip

    def old_page(self) -> None:
        old = [s for s in by_age(self.shops) if s.get("open")]
        if not old:
            return
        self.write(
            "list.html", "old/", nav="r", og=self.code(old[0]), title="오래된 가게부터 보기: 이번 주 AI 추천에 처음 나온 곳",
            desc=f"이번 주 AI 추천에 처음 나온 가게를 오래된 순서로 볼 수 있어요. 가장 오래된 곳은 {old[0]['open'][:4]}년에 영업 허가를 받은 {old[0]['name']}이에요.",
            kick="", h1="오래된 가게부터 보기", lead="영업 허가를 받은 해 순서예요. 이전하거나 주인이 바뀐 가게는 실제로 문 연 해와 다를 수 있어요.",
            source=dict(what="지역 지수", href=f"{GEN}/r"), shops=old[:12], table=[], asks=[], rows=old[:200], stars=[],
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
            how = "이번 주 새로 추천" if week is self.now else f"{day(week['week'])} 처음 추천"
            for s in week["shops"]:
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
        now = {f"w/{self.code(s)}": bits(self.still(s)) for week in self.weeks for s in week["shops"]}
        now |= {f"b/{self.star_code(s)}": bits(s["now"]) for s in self.hundred["shops"]}
        table = dict(week=self.week, monday=day(self.monday.isoformat()), ais=list(AI.items()), now=now)
        (self.out / "n").mkdir(exist_ok=True)
        (self.out / "n" / "now.json").write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def reminder(self) -> None:
        """월요일 아침 9시 달력 알림(네 번). 새 추천이 올라온 뒤라 보낸 화환이 시들었는지 볼 수 있다."""
        where = f"{self.base}#sent"
        lines = [
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hwahwan//KO", "METHOD:PUBLISH", "BEGIN:VEVENT", "UID:monday@hwahwan",
            f"DTSTAMP:{self.monday:%Y%m%d}T000000Z", f"DTSTART:{self.monday:%Y%m%d}T000000Z", "DURATION:PT10M", "RRULE:FREQ=WEEKLY;COUNT=4",
            "SUMMARY:보낸 화환이 시들었는지 보기", f"DESCRIPTION:새 추천이 올라왔어요. {where}", f"URL:{where}",
            "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:보낸 화환이 시들었는지 보기", "TRIGGER:PT0M", "END:VALARM", "END:VEVENT", "END:VCALENDAR",
        ]  # fmt: skip
        (self.out / "monday.ics").write_bytes("".join(fold(line) + "\r\n" for line in lines).encode("utf-8"))

    def script(self) -> None:
        """js/ 의 조각을 번호 차례로 이어 파일 하나로 낸다. 한 번만 받으면 되고 서버가 무엇이든 그대로 돈다."""
        parts = [p.read_text(encoding="utf-8").strip() for p in sorted((HERE / "js").glob("*.js"))]
        (self.out / "static" / "app.js").write_text("(() => {\n" + "\n\n".join(parts) + "\n})();\n", encoding="utf-8")

    def build(self, og: bool = False) -> None:
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        shutil.copytree(HERE / "static", self.out / "static")
        self.script()
        done = set()
        for week in reversed(self.weeks):
            for shop in week["shops"]:
                if (code := self.code(shop)) not in done:
                    done.add(code)
                    self.shop_page(shop, week["week"])
        self.home_page()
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

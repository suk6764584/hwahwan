"""가게 앞에 화환이 선 한 장면(864×1152)을 SVG 로 짠다.

사진 같은 바탕과 화환 그림(static/img)은 Gemini 로 만들었고 간판과 리본은 비워 두었다. 여기서 하는 일은 셋이다.
- 간판과 리본에 글씨를 얹는다.
- 이름을 부른 AI 에 맞는 꽃을 고른다. 여럿이 불렀으면 꽃 자리 78곳(spots.json)을 고르게 나눠 섞어 꽂는다.
- 다음 주 답에서 이름이 빠진 AI 의 꽃은 시든 꽃으로 바꾼다. 네 주 동안 가장 많이 나온 집은 빠진 횟수만큼만 시든 꽃을 꽂는다.
같은 가게는 언제 그려도 같은 장면이다(가게 주소를 씨앗으로 씀).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
from functools import lru_cache
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
W, H, TOP = 864, 1152, 120  # 맨 위 하늘 120은 화면에 쓰지 않는다
FLOWERS = {
    "naver-briefing": "노란 거베라",
    "naver-aitab": "연두 소국",
    "chatgpt": "흰 백합",
    "claude": "주황 카네이션",
    "google-overview": "붉은 장미",
    "gemini": "보랏빛 수국",
}
WILD = "wild"  # 아직 아무 AI 도 부르지 않은 집에 꽂는 들꽃
BOX = (130, 40, 600, 1090)  # 화환 그림이 차지하는 자리(화환 원본 864×1152 기준)
# 리본: 맨 위 가운데 자리, 기울기, 글씨를 쓸 수 있는 길이
RIBBON = {"from": (276, 412, 4.2, 536), "say": (589, 412, -4.45, 536)}
STORES = json.loads((HERE / "stores.json").read_text(encoding="utf-8")) if (HERE / "stores.json").exists() else {}


@lru_cache(None)
def cells() -> list[str]:
    """꽃 자리마다 그 꽃만 덮는 칸. 이웃 꽃과의 가운데 선으로 자른다."""
    spots, out = json.loads((HERE / "spots.json").read_text()), []
    for x, y, t in spots:
        p = [(x + 37 * math.cos(a), y + 34 * math.sin(a)) for a in (i * math.tau / 14 for i in range(14))]
        for u, v, k in spots:
            if k == t and (u, v) != (x, y) and (u - x) ** 2 + (v - y) ** 2 < 76**2:
                nx, ny = u - x, v - y
                c = nx * (x + u) / 2 + ny * (y + v) / 2
                q = []
                for i, a in enumerate(p):
                    b = p[i - 1]
                    da, db = nx * a[0] + ny * a[1] - c, nx * b[0] + ny * b[1] - c
                    if (da <= 0) != (db <= 0):
                        s = db / (db - da)
                        q.append((b[0] + (a[0] - b[0]) * s, b[1] + (a[1] - b[1]) * s))
                    if da <= 0:
                        q.append(a)
                p = q
        out.append("M" + "L".join(f"{a:.0f} {b:.0f}" for a, b in p) + "Z")
    return out


@lru_cache(None)
def _advance(font: str) -> dict:
    from fontTools.ttLib import TTFont

    f = TTFont(HERE / "static" / "fonts" / f"{font}.woff2")
    em, hm = f["head"].unitsPerEm, f["hmtx"]
    return {c: hm[g][0] / em for c, g in f.getBestCmap().items()}


def width(s: str, font: str) -> float:
    a = _advance(font) if font in ("sign", "ribbon") else {}
    return sum(a.get(ord(c), 0.3 if c == " " else 0.55 if ord(c) < 128 else 0.92) for c in s) or 1


def _cells(words: str) -> list[str]:
    """세로쓰기 칸 나누기. 영문과 숫자는 석 자까지 한 칸에 눕혀 둔다(「AI」, 「55」)."""
    return re.findall(r"[A-Za-z0-9]{1,3}|\s+|.", words.strip())


def letters(side: str, words: str) -> str:
    """리본 한 줄의 글씨. 자리 셈은 static/app.js 의 letter() 와 같다."""
    x, y, turn, room = RIBBON[side]
    cs = _cells(words)
    units = sum(0.45 if c.isspace() else 1 for c in cs) or 1
    fs = min(47, room / (units * 1.06))
    step = min(fs * 1.28, room / units)
    at = max(0, (room - units * step) * 0.32) + fs * 0.9
    out, ones = [], []  # 한 글자짜리 칸은 <text> 하나에 자리만 늘어놓아 가볍게 한다
    for c in cs:
        if c.isspace():
            at += step * 0.45
            continue
        if len(c) == 1:
            ones.append((c, at))
        else:
            out.append(f'<text y="{at:.0f}" font-size="{fs * (.94 if len(c) == 2 else .7):.1f}">{escape(c)}</text>')
        at += step
    if ones:
        out.append(f'<text x="{" ".join("0" for _ in ones)}" y="{" ".join(f"{y:.0f}" for _, y in ones)}" font-size="{fs:.1f}">{escape("".join(c for c, _ in ones))}</text>')
    return f'<g data-ribbon="{side}" transform="translate({x} {y})rotate({turn})">{"".join(out)}</g>'


def flowers(seed: str, ais: list[str], gone=(), root: str = "/", uid: str = "", missed: dict[str, int] | None = None) -> str:
    """화환 그림. 첫 AI 의 화환 위에 나머지 AI 의 꽃을 자리마다 덮는다. missed 는 AI 마다 시든 꽃으로 바꿀 송이 수."""
    x, y, w, h = BOX
    pic = lambda k: f"{root}static/img/w-{k}{'-dry' if k in gone else ''}.webp"  # noqa: E731
    kinds = [a for a in FLOWERS if a in ais] or [WILD]
    rnd = random.Random(int(hashlib.sha256(seed.encode()).hexdigest()[:12], 16))
    order = list(range(len(cells())))
    rnd.shuffle(order)
    out = [f'<image href="{pic(kinds[0])}" x="{x}" y="{y}" width="{w}" height="{h}"/>']

    def lay(mark: str, picture: str, spots: list[int]) -> None:
        d = "".join(cells()[k] for k in spots)
        out.append(
            f'<clipPath id="c{uid}{mark}"><path d="{d}"/></clipPath><image href="{picture}" x="{x}" y="{y}" width="{w}" height="{h}" clip-path="url(#c{uid}{mark})"/>'
        )

    for i, a in enumerate(kinds[1:], 1):
        lay(str(i), pic(a), order[i :: len(kinds)])
    for a, n in (missed or {}).items():
        if a in kinds and a not in gone:
            lay(f"x{kinds.index(a)}", pic(a).replace(".webp", "-dry.webp"), sorted(order[kinds.index(a) :: len(kinds)], key=_in_sight)[:n])
    return "".join(out)


def _in_sight(k: int) -> float:
    """맨 위 꽃 무더기 한가운데에서 얼마나 떨어진 자리인지. 시든 꽃 한 송이는 잘 보이는 자리에 둔다."""
    x, y, _ = json.loads((HERE / "spots.json").read_text())[k]
    return math.hypot(x - 431, y - 270)


def fronts(kind: str, year: int | None) -> list[str]:
    """업종과 문 연 해에 맞는 가게 앞 바탕들. 옛집에는 옛 간판, 새 집에는 새 간판을 준다."""
    same = {k: s.get("until", 9999) for k, s in STORES.items() if s["kind"] == kind} or {k: 9999 for k in STORES}
    till = min((u for u in same.values() if u >= (year or 9999)), default=max(same.values()))
    return [k for k, u in same.items() if u == till]


def sign(name: str, key: str) -> str:
    s = STORES[key]
    x, y, w, h = s["sign"]
    fs = min(h * s.get("tall", 0.62), w * 0.9 / width(name, s["font"]))
    face = {"sign": "sign", "ribbon": "ribbon"}.get(s["font"], "Pretendard")
    return (
        f'<text data-sign x="{x + w / 2:.0f}" y="{y + h / 2 + fs * .355:.0f}" font-size="{fs:.1f}" text-anchor="middle" fill="{s["ink"]}" font-family="{face},Pretendard,sans-serif" font-weight="{s.get("weight", 400)}"'
        f'{f""" letter-spacing="{s["gap"]}em" """ if s.get("gap") else ""} style="mix-blend-mode:{s.get("blend", "multiply")}" opacity="{s.get("opacity", .93)}">{escape(name)}</text>'
    )


def scene(
    name: str,
    face: str,
    seed: str,
    ais: list[str],
    left: str,
    right: str,
    *,
    gone=(),
    missed: dict[str, int] | None = None,
    root: str = "/",
    uid: str = "a",
    title: str = "",
    part: tuple[int, int] = (0, W),
) -> str:
    """face 는 가게 앞 바탕(stores.json 의 이름), seed 는 꽃을 섞는 씨앗, gone 은 이제 부르지 않는 AI, missed 는 몇 번 빠뜨린 AI, part 는 보일 부분(왼쪽, 너비)."""
    x, y, k = STORES[face].get("wreath", (258, 320, 0.7))
    return (
        f'<svg class="scene" viewBox="{part[0]} {TOP} {part[1]} {H - TOP}" role="img" aria-label="{escape(title or name + "에 온 축하 화환")}" data-store="{face}">'
        f'<rect y="{TOP}" width="{W}" height="{H - TOP}" fill="#ece8e2"/><image data-front href="{root}static/img/{face}.webp" width="{W}" height="{H}"/>{sign(name, face)}'
        f'<g data-wreath transform="translate({x} {y})scale({k})"><use href="#under"/><g data-flowers>{flowers(seed, ais, gone, root, uid, missed)}</g>'
        f'<g fill="#211018" text-anchor="middle" font-family="ribbon,serif" style="mix-blend-mode:multiply">{letters("from", left)}{letters("say", right)}</g></g></svg>'
    )


def defs(root: str = "/") -> str:
    """장면마다 되풀이되는 그림자. 쪽에 한 번만 두고 scene() 이 가져다 쓴다."""
    return (
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><filter id="soft" x="-20%" y="-150%" width="140%" height="400%"><feGaussianBlur stdDeviation="9"/></filter>'
        f'<g id="under"><image href="{root}static/img/shade.webp" x="-28" y="-24" width="{W + 80}" height="{H + 80}"/><ellipse cx="432" cy="1114" rx="190" ry="13" fill="#17110c" opacity=".42" filter="url(#soft)"/></g></defs></svg>'
    )


def bare(seed, ais, left, right, *, gone=(), missed=None, root="/", uid="p", title="축하 화환") -> str:
    """바탕 없이 화환만(종이로 뽑을 때)."""
    return (
        f'<svg class="bare" viewBox="{BOX[0]} {BOX[1]} {BOX[2]} {BOX[3]}" role="img" aria-label="{escape(title)}"><g data-flowers>{flowers(seed, ais, gone, root, uid, missed)}</g>'
        f'<g fill="#211018" text-anchor="middle" font-family="ribbon,serif">{letters("from", left)}{letters("say", right)}</g></svg>'
    )

"""공유 그림(800×420). 카카오톡에 주소를 붙이면 뜨는 미리보기다.

만든 쪽(dist)에 있는 그림과 글꼴을 그대로 써서 크롬으로 찍는다. 한 번 찍은 그림은 cache/og 에 두고 다시 찍지 않는다.
"""

from __future__ import annotations

import functools
import hashlib
import http.server
import shutil
import threading
from html import escape

import scene as sc

PRETENDARD = (
    "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard-dynamic-subset.min.css"
)
CSS = """
@font-face{font-family:sign;src:url(/static/fonts/sign.woff2)}
@font-face{font-family:ribbon;src:url(/static/fonts/ribbon.woff2)}
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;overflow:hidden;display:grid;grid-template-columns:1fr 527px;background:#fff;color:#161514;
  font:500 27px/1.5 Pretendard,"Noto Sans CJK KR","Malgun Gothic",sans-serif;letter-spacing:-.015em;word-break:keep-all}
.t{padding:0 30px 0 62px;align-self:center}
h1{font:400 71px/1.24 ribbon,serif;letter-spacing:-.045em}
h1.long{font-size:58px}
p{color:#5c5852;margin-top:22px}
.scene{height:630px;width:527px;display:block}
"""
# CSS 를 고치면 모든 그림의 이름표가 바뀌어 수천 장을 다시 그린다. 한 장에만 쓰는 모양은 따로 둔다
BED = """
.bed{height:630px;padding:14px 11px;background:#263120;display:grid;grid-template-columns:repeat(22,23px);align-content:center}
.bed i{width:23px;height:23px;border-radius:46%;background:center/cover}
.bed .n{background:#5c6b4c;scale:.45}
"""


class QuietServer(http.server.ThreadingHTTPServer):
    request_queue_size = 128


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _page(lines: list[str], note: list[str], picture: str) -> str:
    size = ' class="long"' if max(map(len, lines)) > 9 else ""
    title, small = "<br>".join(map(escape, lines)), "<br>".join(map(escape, note))
    return (
        f'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{PRETENDARD}"><style>{CSS}</style>{sc.defs()}'
        f'<div class="t"><h1{size}>{title}</h1><p>{small}</p></div>{picture}'
    )


def _bed(groups: list[tuple[str, int, list[str]]]) -> str:
    """백년가게 하나에 꽃 한 송이씩 심은 꽃밭. 첫 화면의 꽃밭과 같은 자료, 같은 차례다."""
    ids = dict(zip("abcdef", sc.FLOWERS))
    flower = lambda m: "wild" if m == "w" else ids[m[0]] + ("-dry" if m.endswith("x") else "")  # noqa: E731
    dots = "".join('<i class="n"></i>' if m == "n" else f'<i style="background-image:url(/static/img/t-{flower(m)}.webp)"></i>' for _, _, marks in groups for m in marks)
    return f'<style>{BED}</style><div class="bed">{dots}</div>'


def _pages(site) -> list[tuple[str, str]]:
    """(파일 이름, 찍을 쪽) 목록. 가게마다 한 장, 첫 화면과 백년가게, 내 단골집에 한 장씩."""
    local = lambda svg: str(svg).replace(f'href="{site.root}', 'href="/')  # noqa: E731
    pages = [
        (code, _page([s["name"], "사장님,", "화환 왔습니다"], [site.about_line(s), f"AI 추천 {s['asked']}번 중 {s['hits']}번" if "hits" in s else "AI 추천에 처음 나온 가게"], local(site.picture(s, week, "o"))))
        for code, s, week in site.cards
    ]
    for code, s in site.stars:
        note = f"AI {len(s['now'])}개가 추천한 백년가게" if s["now"] else "이번 주 추천에서 빠진 백년가게" if s["month"] else "AI 추천에 없는 백년가게"
        pages.append((code, _page([s["name"], "사장님,", "화환 왔습니다"], [site.about_line(s), note], local(site.star_picture(s, "o")))))
    first = min(site.shops, key=lambda s: (not s["aged"], s.get("open") or "9999"))
    home = ["AI 추천에", "처음 뜬 가게에", "화환 보내기"], ["사장님은 아마 모르실 거예요"]
    pages.append(("home", _page(*home, local(site.picture(first, site.week, "o")))))
    if site.stars:
        says = [f"{site.hundred['all']}곳 중 {site.hundred['never']}곳은", "한 번도 안 나왔어요"]
        pages.append(("100", _page(["우리 동네", "백년가게,", "AI 추천에", "있을까요?"], says, _bed(site.flower_bed()))))
    kitchen = sc.scene("엄마네 부엌", sc.fronts("집", None)[0], "home", [], "큰아들", "엄마 밥이 1등", root="/", uid="o")
    mine = ["단골집에", "화환 보내기"], ["엄마네 부엌도 돼요"]
    return [*pages, ("mine", _page(*mine, kitchen))]


def draw(site) -> None:
    from playwright.sync_api import sync_playwright

    out, kept = site.out / "og", sc.HERE.parent / "cache" / "og"
    out.mkdir(exist_ok=True)
    kept.mkdir(parents=True, exist_ok=True)
    mark = lambda html: hashlib.sha1(f"800 {html}".encode()).hexdigest()  # noqa: E731
    jobs = [(name, html, kept / f"{mark(html)}.jpg") for name, html in _pages(site)]
    fresh = [(html, path) for _, html, path in jobs if not path.exists()]
    if fresh:
        server = QuietServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(site.out)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            tab = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=2 / 3)
            tab.goto(f"http://127.0.0.1:{server.server_port}/robots.txt")
            for html, path in fresh:
                tab.set_content(html, wait_until="load")
                tab.evaluate("document.fonts.ready")
                tab.screenshot(path=str(path), type="jpeg", quality=80)
            browser.close()
        server.shutdown()
    for name, _, path in jobs:
        shutil.copyfile(path, out / f"{name}.jpg")
    print(f"공유 그림 {len(jobs)}장(새로 찍음 {len(fresh)}장)")

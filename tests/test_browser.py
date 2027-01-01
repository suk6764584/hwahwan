"""휴대폰 크기의 크롬으로 정말 눌러 보는 시험. 크롬이나 playwright 가 없으면 건너뛴다.

재는 표만 보려면 python tests/test_browser.py --table [만들어 둔 dist] 를 돌린다(README 「휴대폰 화면」의 표).
"""

import base64, functools, http.server, json, os, re, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = (320, 360, 375, 390, 412, 768, 1440)
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Quiet(http.server.SimpleHTTPRequestHandler):
    """/hwahwan/ 아래에 놓인 것처럼 연다. 깃허브 페이지와 같은 자리다."""

    late = {}  # {파일 이름: 몇 초 늦게 줄지}
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".ics": "text/calendar"}

    def do_GET(self):
        time.sleep(self.late.get(self.path.rsplit("/", 1)[-1], 0))
        super().do_GET()

    def translate_path(self, path):
        return super().translate_path(re.sub(r"^/hwahwan", "", path) or "/")

    def log_message(self, *a):
        pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except ConnectionError:  # 쪽을 옮기면 크롬이 받던 것을 끊는다
            self.close_connection = True


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # 크롬이 한꺼번에 여는 연결을 놓치지 않게


def serve(folder):
    s = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_port}/hwahwan/"


def phone(browser, width=390, height=844, fonts=False):
    c = browser.new_context(viewport=dict(width=width, height=height), is_mobile=width < 800, has_touch=width < 800, locale="ko-KR", permissions=["clipboard-read", "clipboard-write"])
    if not fonts:
        c.route(re.compile(r"cdn\.jsdelivr\.net"), lambda r: r.abort())  # 바깥 글꼴을 못 받아도 넘치지 않아야 한다
    return c


# 쪽마다 넘치는 너비, 가장 낮은 누르는 칸, 가장 작은 입력 글자. 글 속 링크는 뺀다
MEASURE = """() => {
  const seen = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden' };
  const press = [...document.querySelectorAll('button, .btn, input, select, summary, .top a')].filter(seen);
  const write = [...document.querySelectorAll('input, select')].filter(seen);
  const one = e => { const r = document.createRange(); r.selectNodeContents(e); return new Set([...r.getClientRects()].map(x => Math.round(x.top))).size };
  return { over: document.documentElement.scrollWidth - innerWidth,
           head: Math.max(...[...document.querySelectorAll('.top a')].map(one)),
           press: Math.min(...press.map(e => Math.round(e.getBoundingClientRect().height))),
           write: write.length ? Math.min(...write.map(e => parseFloat(getComputedStyle(e).fontSize))) : null }
}"""


def table(browser, base, pages):
    rows = []
    for w in WIDTHS:
        c = phone(browser, w, 844 if w < 700 else 1024 if w < 1000 else 900)
        tab, got = c.new_page(), []
        for path in pages:
            tab.goto(base + path)
            got.append(tab.evaluate(MEASURE))
        rows.append((w, max(g["over"] for g in got), max(g["head"] for g in got), min(g["press"] for g in got), min(g["write"] for g in got if g["write"])))
        c.close()
    return rows


class Chrome(unittest.TestCase):
    """본보기 자료로 누리집 한 벌을 만들어 크롬으로 연다."""

    flags = staticmethod(lambda folder: [])  # 크롬을 띄울 때 더 줄 말

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out, s = Path(cls.tmp.name) / "dist", ROOT / "tests" / "sample"
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "site" / "build.py"), str(s / "week0.json"), str(s / "week.json"), "--names", str(s / "names"), "--out", str(cls.out), "--base", "https://example.org/hwahwan/"], check=True, capture_output=True)
        cls.server, cls.base = serve(cls.out)
        cls.play = sync_playwright().start()
        try:
            cls.browser = cls.play.chromium.launch(channel="chrome", args=cls.flags(Path(cls.tmp.name)))
        except Exception:
            cls.tearDownClass()
            raise unittest.SkipTest("크롬 없음") from None

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "browser", None):
            cls.browser.close()
        cls.play.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        self.context = phone(self.browser)
        self.tab, self.errors = self.context.new_page(), []
        self.tab.on("pageerror", lambda e: self.errors.append(str(e)))

    def tearDown(self):
        self.context.close()
        self.assertEqual(self.errors, [])

    def open(self, path=""):
        self.tab.goto(self.base + path)
        return self.tab

    def page_of(self, name):
        rows = json.loads((self.out / "n" / "shops.json").read_text(encoding="utf-8"))
        return next(path for n, _, path in rows if n == name)

    def wait_text(self, where, words):
        self.tab.wait_for_function("([s, w]) => document.querySelector(s)?.innerText.includes(w)", arg=[where, words], timeout=5000)

    def come_near(self, spot):
        """그 자리가 화면 바로 아래(150px)에 오도록 내린다."""
        self.tab.eval_on_selector(spot, "e => scrollTo({ top: scrollY + e.getBoundingClientRect().top - innerHeight - 150, behavior: 'instant' })")
        self.tab.wait_for_timeout(300)

    def send(self, path):
        t = self.open(path)
        t.evaluate("Object.defineProperty(navigator, 'share', { value: undefined, configurable: true })")
        t.click("[data-send]")
        t.wait_for_selector("[data-after]:not([hidden])")
        return t


@unittest.skipIf(os.environ.get("SKIP_BROWSER"), "자료만 바뀌는 날에는 건너뜀")
@unittest.skipUnless(sync_playwright, "playwright 없음")
class Phone(Chrome):
    # ---- 화면 크기
    def test_nothing_spills_and_everything_is_big_enough_to_press(self):
        for w, over, head, press, write in table(self.browser, self.base, ["", self.page_of("보기수제비"), self.page_of("보기면옥"), "mine/", "100/", "r/seoul-seodaemun/", "last/", "sent/", "about/"]):
            self.assertLessEqual(over, 0, w)
            self.assertEqual(head, 1, w)  # 머리글이 두 줄로 꺾이지 않는다
            self.assertGreaterEqual(press, 44, w)
            self.assertGreaterEqual(write, 16, w)

    def test_wreath_stays_in_sight_while_choosing_words(self):
        """문구를 고르는 동안 화환과 리본이 위에 남아 있고, 내려도 보내기 단추가 화면 아래에 있다."""
        t = self.open(self.page_of("보기수제비"))
        bottom = "() => { const r = document.querySelector('[data-send]').getBoundingClientRect(); return innerHeight - r.bottom }"
        t.wait_for_function("b => { const x = eval(b)(); return x >= 0 && x <= 24 }", arg=bottom, timeout=3000)
        t.locator("[data-say]").last.scroll_into_view_if_needed()
        t.locator("#from").scroll_into_view_if_needed()
        t.evaluate("scrollBy(0, 200)")
        view = t.evaluate("() => { const r = document.querySelector('.view').getBoundingClientRect(), a = document.querySelector('.view [data-ribbon=say]').getBoundingClientRect(); return [r.top, r.bottom, a.top, a.bottom] }")
        self.assertGreaterEqual(view[2], 0)  # 리본 첫 글자가 잘리지 않는다
        self.assertLess(view[1], 844 * 0.5)  # 고르는 단추가 놓일 자리가 절반 넘게 남는다
        t.click("[data-say='돈 세다 잠드소서']")
        self.assertEqual(t.eval_on_selector_all(".view [data-ribbon=say] text", "e => e.map(x => x.textContent).join('')"), "돈세다잠드소서")
        t.wait_for_timeout(200)
        seen = t.evaluate("() => { const r = document.querySelector('[data-send]').getBoundingClientRect(), v = document.querySelector('.view').getBoundingClientRect(); return [r.top - Math.max(0, v.bottom), innerHeight - r.bottom] }")
        self.assertGreaterEqual(min(seen), 0)  # 문구를 고른 뒤에도 단추가 화환에 가리지 않고 다 보인다

    def test_send_button_never_covers_the_next_field(self):
        """처음 뜬 화면에서 보내기 단추가 「직접 입력」 칸을 가리지 않는다. 화면을 통째로 찍어도 겹친 곳이 없다."""
        hit = """() => { const s = document.querySelector('[data-send]').parentElement.getBoundingClientRect();
          return [...document.querySelectorAll('.make label, .make input, .make legend, .make .extra .btn, .picks')].filter(e => { const r = e.getBoundingClientRect(); return r.height && r.top < s.bottom - 1 && r.bottom > s.top + 1 }).map(e => e.id || e.className || e.textContent) }"""
        for name in ("보기수제비", "보기면옥"):
            t = self.open(self.page_of(name))
            t.add_style_tag(content=".preview { display: none }")  # 보기 자료에만 붙는 띠
            t.evaluate("document.fonts.ready.then(() => 1)")
            t.wait_for_timeout(500)
            self.assertEqual(t.evaluate(hit), [], name)
            box = t.evaluate("() => { const r = document.querySelector('[data-send]').getBoundingClientRect(); return [r.top, innerHeight - r.bottom] }")
            self.assertGreaterEqual(min(box), 0, name)  # 그러면서도 처음부터 다 보인다
        t.evaluate("scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' })")
        t.wait_for_function("() => { const b = innerHeight - document.querySelector('[data-send]').getBoundingClientRect().bottom; return b >= 0 && b <= 24 }", timeout=3000)

    def test_first_view_of_a_shop_is_whole(self):
        """휴대폰(390×844)에서 가게 쪽을 열면 간판, 화환, 리본 문구, 보내기 단추가 내리지 않아도 다 보인다."""
        for name in ("보기수제비", "보기반점", "보기면옥"):
            t = self.open(self.page_of(name))
            t.add_style_tag(content=".preview { display: none }")
            t.evaluate("document.fonts.ready.then(() => 1)")
            t.wait_for_timeout(500)
            ends = t.evaluate("['.view', '.picks', '[data-send]'].map(s => document.querySelector(s).getBoundingClientRect().bottom)")
            self.assertEqual(ends, sorted(ends), name)
            self.assertLessEqual(max(ends), 844, name)

    def test_send_button_is_on_the_first_screen(self):
        """첫 화면을 열면 내리지 않아도 첫 가게의 간판, 화환, 이름, 출처와 「화환 보내기」가 다 보인다."""
        for w, h in ((390, 844), (412, 892), (1440, 900)):
            c = phone(self.browser, w, h)
            t = c.new_page()
            t.goto(self.base)
            t.evaluate("document.querySelector('.preview').remove()")  # 본보기에만 있는 알림 줄
            ends = t.evaluate("['.pic', 'h3', 'p a:last-of-type', '.btn'].map(s => document.querySelector('.street .shop ' + s).getBoundingClientRect().bottom)")
            c.close()
            self.assertEqual(ends, sorted(ends), w)
            self.assertLessEqual(ends[-1], h, w)

    SPOTS = "() => ['h1', '.lead', '.go', '.shop .pic', '.shop .say', '.shop h3', '.shop p', '.shop .btn', '.turn'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [s, r.x, r.y, r.width, r.height].map(v => v.toFixed ? +v.toFixed(1) : v) })"

    def test_first_screen_does_not_wait_for_the_stylesheet(self):
        """첫 화면 모양은 HTML 안에 있다. style.css 가 늦어도 먼저 그려지고, 온 뒤에도 자리가 움직이지 않는다."""
        for w, h in ((390, 844), (1440, 900)):
            Quiet.late = {"style.css": 2.5}
            self.addCleanup(Quiet.late.clear)
            c = phone(self.browser, w, h)
            t = c.new_page()
            t.goto(self.base, wait_until="commit")
            t.wait_for_function("performance.getEntriesByName('first-contentful-paint').length", timeout=2000)
            self.assertEqual(t.evaluate("document.styleSheets.length"), 1, "style.css 가 오기 전이어야 한다")
            t.evaluate("document.fonts.ready")
            before = t.evaluate(self.SPOTS)
            t.wait_for_load_state("load")
            self.assertGreater(t.evaluate("document.styleSheets.length"), 1)
            self.assertEqual(t.evaluate(self.SPOTS), before)
            c.close()

    def test_first_screen_stays_still_for_those_who_asked(self):
        """움직임을 줄인 사람에게는 모양 파일이 오기 전에도 화환이 날아오지 않는다."""
        Quiet.late = {"style.css": 2.0}
        self.addCleanup(Quiet.late.clear)
        for asked, moves in (("reduce", 0), ("no-preference", 1)):
            c = self.browser.new_context(viewport=dict(width=390, height=844), reduced_motion=asked)
            t = c.new_page()
            t.goto(self.base, wait_until="commit")
            t.wait_for_function("performance.getEntriesByName('first-contentful-paint').length", timeout=3000)
            self.assertEqual(t.evaluate("document.styleSheets.length"), 1, "style.css 가 오기 전이어야 한다")
            self.assertEqual(t.evaluate("document.querySelector('.shop [data-wreath]').getAnimations().length"), moves, asked)
            c.close()

    def test_late_fonts_do_not_move_the_first_screen(self):
        """글꼴이 늦게 와서 글자 모양이 바뀌어도 제목에서 가게 이름까지는 줄 수와 자리가 그대로다."""
        Quiet.late = {n: 1.5 for n in ("ribbon.woff2", "sign.woff2", "body-400.woff2", "body-700.woff2")}
        self.addCleanup(Quiet.late.clear)
        for w, h in ((390, 844), (1440, 900)):
            c = phone(self.browser, w, h)
            t = c.new_page()
            t.goto(self.base, wait_until="commit")
            t.wait_for_function("performance.getEntriesByName('first-contentful-paint').length", timeout=3000)
            self.assertFalse(t.evaluate("document.fonts.check('17px body')"), "글꼴이 오기 전이어야 한다")
            ys = lambda: [[s, y, high] for s, _, y, _, high in t.evaluate(self.SPOTS)[:6]]  # noqa: B023
            before = ys()
            t.evaluate("document.fonts.ready.then(() => document.fonts.load('17px body'))")
            t.wait_for_load_state("load")
            self.assertTrue(t.evaluate("document.fonts.check('17px body')"))
            self.assertEqual(ys(), before, w)
            c.close()

    def test_first_screen_holds_without_the_stylesheet(self):
        """style.css 를 아예 못 받아도 첫 화면은 제 모양이고 옆으로 넘치지 않는다."""
        t = self.tab
        t.goto(self.base)
        whole = t.evaluate(self.SPOTS)
        t.route("**/style.css", lambda r: r.abort())
        t.goto(self.base)
        self.assertEqual(t.evaluate(self.SPOTS), whole)
        self.assertLessEqual(t.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)

    def test_long_names_do_not_leave_one_letter_behind(self):
        """목록에서 긴 가게 이름이 한 글자만 다음 줄로 넘어가지 않는다. 지금까지 나온 이름은 띄어쓰기 없이 열 글자가 가장 길다."""
        c = phone(self.browser, 360, 800, fonts=True)
        self.addCleanup(c.close)
        t = c.new_page()
        t.goto(self.base + "r/seoul-seodaemun/", wait_until="networkidle")
        lines = """w => [...document.querySelectorAll('table.list td:first-child a, .years strong')].map(e => { e.textContent = w; const r = document.createRange(), tops = {};
          [...w].forEach((_, i) => { r.setStart(e.firstChild, i); r.setEnd(e.firstChild, i + 1); const y = Math.round(r.getBoundingClientRect().top); tops[y] = (tops[y] || 0) + 1 }); return Math.min(...Object.values(tops)) })"""
        shortest = t.evaluate(lines, "우리한우된장샤브샤브")
        self.assertTrue(shortest)
        self.assertGreater(min(shortest), 1, shortest)
        t.goto(self.base + self.page_of("보기반점"), wait_until="networkidle")  # 출석표의 AI 이름(제미나이)과 상장의 빠진 날
        heads = """() => [...document.querySelectorAll('.days thead th:not(:first-child)')].map(e => { const w = e.textContent, r = document.createRange(), tops = {};
          [...w].forEach((_, i) => { r.setStart(e.firstChild, i); r.setEnd(e.firstChild, i + 1); const y = Math.round(r.getBoundingClientRect().top); tops[y] = (tops[y] || 0) + 1 }); return Math.min(...Object.values(tops)) })"""
        self.assertGreaterEqual(min(t.evaluate(heads)), 2)

    def test_ribbon_words_stay_inside_their_card(self):
        """가장 좁은 휴대폰에서도 가게 그림 위 리본 문구가 옆 가게로 넘어가지 않는다."""
        c = phone(self.browser, 320, 640, fonts=True)
        self.addCleanup(c.close)
        t = c.new_page()
        t.goto(self.base, wait_until="networkidle")
        longest = max(("웨이팅 생기면 섭섭해요", "유명해져도 아는 척해요"), key=len)
        t.eval_on_selector(".shop .say", "(e, w) => e.textContent = w", longest)
        over = t.evaluate("() => { const s = document.querySelector('.shop .say').getBoundingClientRect(), c = document.querySelector('.shop').getBoundingClientRect(); return [s.left - c.left, c.right - s.right, document.querySelector('.shop .say').scrollWidth - document.querySelector('.shop .say').clientWidth] }")
        self.assertGreaterEqual(min(over[:2]), 0, over)
        self.assertLessEqual(over[2], 0, over)

    def test_focus_ring_is_never_cut_off(self):
        """자판으로 옮겨 다닐 때 리본 모양 단추에서도 초점 테두리가 보인다. clip-path 로 자른 단추는 테두리도 같이 잘린다."""
        cut = "() => [...document.querySelectorAll('a, button, input, select, summary')].filter(e => getComputedStyle(e).clipPath !== 'none').map(e => e.outerHTML.slice(0, 90))"
        for path in ("", "mine/", self.page_of("보기반점")):
            self.assertEqual(self.open(path).evaluate(cut), [], path)
        self.tab.focus(".picks [aria-pressed=true]")
        self.tab.keyboard.press("Tab")
        self.tab.keyboard.press("Shift+Tab")
        ring = self.tab.evaluate("() => { const e = document.activeElement, s = getComputedStyle(e); return [e.ariaPressed, s.outlineStyle, parseFloat(s.outlineWidth)] }")
        self.assertEqual(ring, ["true", "solid", 2])

    def test_flowers_never_cover_the_name(self):
        """백년가게 목록에서 여섯 AI 가 모두 추천해 꽃이 여섯 송이여도 이름을 덮지 않는다. 휴대폰과 넓은 화면 모두."""
        for w, h in ((360, 800), (1440, 900)):
            c = phone(self.browser, w, h)
            self.addCleanup(c.close)
            t = c.new_page()
            t.goto(self.base + "100/")
            gaps = """() => { document.querySelectorAll('details').forEach(d => d.open = true);
              return [...document.querySelectorAll('.stars .row')].slice(0, 2).flatMap(row => { const b = row.querySelector('b'), name = row.querySelector('strong');
                return [1, 2, 3, 4, 5, 6].map(n => { const one = b.querySelector('img').cloneNode(); b.replaceChildren(...Array.from({ length: n }, () => one.cloneNode())); return Math.round(name.getBoundingClientRect().left - b.lastChild.getBoundingClientRect().right) }) }) }"""
            found = t.evaluate(gaps)
            self.assertGreaterEqual(len(found), 6)
            self.assertGreaterEqual(min(found), 8, (w, found))

    def test_quotes_do_not_end_with_one_word(self):
        """가게 쪽에 옮긴 AI 답변의 마지막 줄에 「있습니다.」 하나만 남지 않는다. <q> 의 따옴표 상자가 남아 있으면 크롬이 text-wrap: pretty 를 건너뛴다."""
        t = self.open(self.page_of("보기반점"))
        last = """w => { const q = document.querySelector('.said q'); q.textContent = w; q.style.width = '278px'; const n = q.firstChild, r = document.createRange(), rows = {};
          for (const m of w.matchAll(/\\S+/g)) { r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); const y = Math.round(r.getBoundingClientRect().top); (rows[y] ??= []).push(m[0]) } return Object.values(rows) }"""
        rows = t.evaluate(last, "목화반점: 40년 전통의 이 중식당은 아산 시민들의 사랑을 한 몸에 받고 있습니다.")
        self.assertGreater(len(rows), 1)
        self.assertGreater(len(rows[-1]), 1, rows)

    def test_shops_run_to_the_edge_of_a_wide_window(self):
        """넓은 화면에서 첫 가게는 제목과 나란히 서고 마지막 가게는 창 끝에서 잘린다. 넘길 것이 없는 쪽의 단추는 꺼진다."""
        desk = phone(self.browser, 1440, 900)
        self.addCleanup(desk.close)
        t = desk.new_page()
        t.goto(self.base)
        gaps = "() => { const row = document.querySelector('.street').getBoundingClientRect(), left = s => document.querySelector(s).getBoundingClientRect().left; return [document.documentElement.clientWidth - row.right, left('.shop') - left('h1')].map(Math.round) }"
        self.assertEqual(t.evaluate(gaps), [0, 0])
        shops, off = t.locator(".street .shop").count(), lambda: t.eval_on_selector_all(".turn .btn", "e => e.map(x => x.ariaDisabled)")
        self.assertGreater(shops, 4)
        self.assertEqual((t.inner_text("[data-count]"), off()), (f"1~4 / {shops}", ["true", "false"]))
        t.click("[data-next]")
        t.wait_for_function("document.querySelector('[data-next]').ariaDisabled === 'true'")
        self.assertEqual((t.inner_text("[data-count]"), off()), (f"{shops - 3}~{shops} / {shops}", ["false", "true"]))

    def test_wreath_sits_on_the_phone_in_the_picture(self):
        """계산대와 가게 앞 사진 속 휴대폰의 빈 화면(293~571, 293~899 / 864×1152)에 화면이 딱 맞게 얹힌다."""
        for w in (320, 390, 820, 1440):
            c = phone(self.browser, w, 900)
            self.addCleanup(c.close)
            t = c.new_page()
            t.goto(self.base)
            for scene in ("[data-story] figure > .s2", "#real figure > img"):
                i, s = (t.locator(q).bounding_box() for q in (scene, scene.split(" ")[0] + " .screen"))
                k = i["width"] / 864
                for got, want in ((s["x"] - i["x"], 293), (s["y"] - i["y"], 293), (s["width"], 278), (s["height"], 606)):
                    self.assertAlmostEqual(got / k, want, delta=4, msg=(scene, w))

    def test_counter_picture_plays_once_then_stays(self):
        """계산대 사진은 눈에 들어올 때 문구 적기, 세우기, 사장님 차례로 한 번 넘어가고 누른 장면에 머문다. 움직임을 끈 기기에서는 넘어가지 않는다."""
        t = self.open()
        at = lambda tab: tab.get_attribute("[data-story]", "data-at")
        self.assertEqual(at(t), "2")
        self.come_near("[data-story] figure")
        t.wait_for_selector("[data-story][data-at='1']", timeout=3000)
        t.locator("[data-story] figure").scroll_into_view_if_needed()
        for n in ("2", "3"):
            t.wait_for_selector(f"[data-story][data-at='{n}']", timeout=6000)
        shown = "(n) => [...document.querySelectorAll('[data-story] figure > img')].filter(e => getComputedStyle(e).visibility === 'visible' && e.naturalWidth).some(e => e.classList.contains('s' + n))"
        t.click("[data-step='1']")
        t.wait_for_function(shown, arg="1")
        self.assertIn("화환 보내기", t.inner_text("[data-story] .screen"))
        t.wait_for_timeout(3600)  # 저절로 넘어가던 것은 누르면 그친다
        self.assertEqual((at(t), t.get_attribute("[data-step='1']", "aria-pressed")), ("1", "true"))
        c = self.browser.new_context(viewport=dict(width=390, height=844), reduced_motion="reduce")
        self.addCleanup(c.close)
        still = c.new_page()
        still.goto(self.base)
        still.locator("[data-story] figure").scroll_into_view_if_needed()
        still.wait_for_timeout(2500)
        self.assertEqual(at(still), "2")

    def test_wreaths_wilt_as_they_come_into_view(self):
        """화환 열 개는 눈에 들어올 때 차례로 시든다. 움직임을 끈 기기에서는 처음부터 시들어 있다."""
        t = self.open()
        left = "() => [...document.querySelectorAll('.ten .was')].map(e => +getComputedStyle(e).opacity)"
        dry = t.locator(".ten img[src*='-dry']").count()
        self.assertGreater(dry, 0)
        self.assertEqual(t.evaluate(left), [])  # 멀리 있을 때는 시든 모습이라 쪽을 통째로 찍어도 뜻이 맞는다
        self.come_near(".ten")
        self.assertEqual(t.evaluate(left), [1] * dry)
        t.locator(".ten").scroll_into_view_if_needed()
        t.wait_for_function(f"({left})().every(x => x === 0)", timeout=8000)
        c = self.browser.new_context(viewport=dict(width=390, height=844), reduced_motion="reduce")
        self.addCleanup(c.close)
        still = c.new_page()
        still.goto(self.base)
        self.assertEqual(still.evaluate(left), [])

    def test_only_pictures_in_sight_are_fetched(self):
        """첫 화면은 보이는 가게의 그림만 작은 판으로 먼저 받는다. 화면이 뜨면 나머지도 바로 받아서, 내려 보지 않고 통째로 찍어도 빈 자리가 없다."""
        t, got = self.tab, []
        t.on("request", lambda r: got.append(r.url.rsplit("/", 1)[-1]) if re.search(r"/static/img/(s\d|w-)", r.url) else None)
        t.add_init_script("addEventListener('load', () => { window.left = document.querySelectorAll('.shop image[data-href]').length })")
        t.goto(self.base, wait_until="networkidle")
        self.assertGreater(t.locator(".shop").count(), 3)
        self.assertGreater(t.evaluate("window.left"), 0)  # 화면이 뜰 때까지는 안 보이는 가게를 받지 않았다
        self.assertEqual(t.locator("[data-href], [data-src]").count(), 0)
        self.assertEqual(t.evaluate("[...document.images].filter(i => !i.complete || !i.naturalWidth).length"), 0)
        self.assertTrue(all(name.endswith("-c.webp") for name in got), got)
        self.assertEqual(t.locator(".shop").first.locator("image[href]").count(), t.locator(".shop").first.locator("image").count())
        t.click("[data-where]")
        t.click("[data-towns] [data-town='seoul-seodaemun']")
        self.wait_text("[data-lead]", "신촌 가게 ")
        t.wait_for_function("!document.querySelector('.shop image[data-href]') || document.querySelectorAll('.shop').length > 2")
        self.assertEqual(t.locator(".shop").first.locator("image[data-href]").count(), 0)

    # ---- 첫 화면에서 동네 고르기
    def test_picking_a_town_changes_the_shops(self):
        """동네를 고르면 첫 화면의 가게가 바뀌고, 다시 열어도 그 동네다. 전국으로 돌아올 수도 있다."""
        page = (self.out / "r" / "seoul-seodaemun" / "index.html").read_text(encoding="utf-8")
        less = re.sub(r'<article class="shop">.*?</article>', "", page, count=2, flags=re.S)  # 보기 자료에는 동네가 하나뿐이라 그 동네 쪽의 가게를 둘 줄여 전국과 다르게 한다
        t = self.open()
        t.route("**/r/seoul-seodaemun/", lambda r: r.fulfill(body=less, content_type="text/html; charset=utf-8"))
        names = lambda: t.eval_on_selector_all(".shop h3", "e => e.map(x => x.textContent)")
        everywhere = names()
        t.click("[data-where]")
        t.click("[data-towns] [data-town='seoul-seodaemun']")
        self.wait_text("[data-lead]", "신촌 가게 ")
        self.assertTrue(t.locator("[data-towns]").is_hidden())
        here = names()
        self.assertEqual(len(here), len(everywhere) - 2)
        self.assertEqual(t.inner_text("[data-count]"), f"1 / {len(here)}")
        t.click("[data-next]")  # 옮겨 온 줄에서도 넘기기가 된다
        t.wait_for_function("document.querySelector('.street').scrollLeft > 50")
        t.reload()
        self.wait_text("[data-lead]", "신촌 가게 ")
        self.assertEqual(t.inner_text("[data-where]"), "신촌")
        t.click("[data-where]")
        t.click("[data-towns] .all")
        self.assertEqual(names(), everywhere)

    def test_picking_a_town_when_it_fails(self):
        t = self.open()
        t.route("**/r/seoul-seodaemun/", lambda r: r.abort())
        t.click("[data-where]")
        t.click("[data-towns] [data-town='seoul-seodaemun']")
        self.wait_text("[data-town-state]", "신촌 가게를 못 불러왔어요")
        t.unroute("**/r/seoul-seodaemun/")
        t.click("[data-town-state] button")
        self.wait_text("[data-lead]", "신촌 가게 ")

    # ---- 첫 화면에서 찾기
    def test_finding_a_shop_says_what_is_going_on(self):
        Quiet.late = {"shops.json": 3.6}  # 안내는 0.9초 뒤부터 다 받을 때까지만 뜬다. 1.8초로 두면 컴퓨터가 바쁠 때 그 사이를 놓친다
        self.addCleanup(Quiet.late.clear)
        t = self.open()
        t.fill("[data-go] input", "보기수제")
        self.wait_text("[data-go] [data-state]", "불러오고 있어요")
        self.wait_text("[data-hits]", "신촌 한식당")
        t.fill("[data-go] input", "세상에없는집")
        self.wait_text("[data-go] [data-state]", "명단에 없는 이름이에요")
        self.wait_text("[data-hits]", "직접 만들기")

    def test_finding_a_shop_when_the_list_fails(self):
        t, failed = self.open(), []
        t.route("**/n/shops.json", lambda r: (failed.append(1), r.fulfill(status=503)))
        t.fill("[data-go] input", "보기수제비")
        self.wait_text("[data-go] [data-state]", "못 불러왔어요")
        t.press("[data-go] input", "Enter")
        for _ in range(60):  # 누르면 한 번 더 받아 본다. 그것도 실패한 뒤에 이어 간다
            if len(failed) > 1:
                break
            t.wait_for_timeout(50)
        self.wait_text("[data-go] [data-state]", "못 불러왔어요")
        t.wait_for_timeout(200)
        self.assertTrue(t.url.endswith("/hwahwan/"))  # 못 불러왔는데 다른 쪽으로 보내지 않는다
        t.unroute("**/n/shops.json")
        t.click("[data-go] [data-state] button")
        self.wait_text("[data-hits]", "신촌 한식당")
        t.press("[data-go] input", "Enter")
        t.wait_for_url("**/" + self.page_of("보기수제비"))

    def test_finding_a_shop_without_the_internet(self):
        t = self.open()
        self.context.set_offline(True)
        t.fill("[data-go] input", "보기수제비")
        self.wait_text("[data-go] [data-state]", "인터넷이 끊겨서")
        self.context.set_offline(False)
        self.wait_text("[data-hits]", "신촌 한식당")  # 다시 이어지면 스스로 찾는다

    # ---- 보내고 받기
    def test_sent_link_opens_as_a_wreath_from_me(self):
        t = self.open(path := self.page_of("보기수제비"))
        t.evaluate("Object.defineProperty(navigator, 'share', { value: undefined, configurable: true })")
        t.fill("#say", "국물이 끝내줘요")
        t.fill("#from", "3년 단골 민지")
        t.click("[data-send]")
        t.wait_for_selector("[data-after]:not([hidden])")
        words = t.evaluate("navigator.clipboard.readText()")
        self.assertIn("보기수제비 사장님, 화환 왔습니다 - 3년 단골 민지", words)
        link = words.split("\n")[1].replace("https://example.org/hwahwan/", self.base)
        t.goto(link)  # 같은 탭에서 열어도(주소의 # 뒤만 다름) 받은 화면으로 바뀐다
        self.wait_text(".name", "보기수제비 사장님")
        self.assertIn("3년 단골 민지 님이 보냈어요", t.inner_text(".name"))
        t.click('a[href="#said"]')
        t.reload()
        self.wait_text(".name", "보기수제비 사장님")  # 답변을 보고 새로 고쳐도 받은 화환이 남는다
        self.assertEqual(path, link.split("#")[0].removeprefix(self.base))

    def test_wreath_becomes_a_photo_with_my_words(self):
        """리본 문구가 적힌 화환을 사진 한 장으로 만든다. 컴퓨터에서는 파일로 저장하고, 공유 창이 없는 휴대폰(카톡 안의 브라우저)에서는 길게 눌러 저장할 수 있게 띄운다."""
        nothing = "Object.defineProperty(navigator, 'canShare', { value: undefined, configurable: true })"
        c = self.browser.new_context(viewport=dict(width=1280, height=900), locale="ko-KR", accept_downloads=True)
        self.addCleanup(c.close)
        desk = c.new_page()
        desk.goto(self.base + self.page_of("보기수제비"))
        desk.evaluate(nothing)
        desk.fill("#say", "국물이 끝내줘요")
        with desk.expect_download() as got:
            desk.click(".make [data-photo]")
        self.assertEqual(got.value.suggested_filename, "보기수제비_화환.jpg")
        self.assertGreater(len(Path(got.value.path()).read_bytes()), 90_000)  # 흰 종이가 아니다
        self.assertIn("사진을 저장했어요", desk.inner_text("[data-after]"))
        t = self.open(self.page_of("보기수제비") + "#r=%EA%B5%AD%EB%AC%BC&f=%EB%AF%BC%EC%A7%80")  # 사장님이 받은 화면
        t.evaluate(nothing)
        t.click(".more [data-photo]")
        t.wait_for_function("document.querySelector('[data-photo-box] img')?.naturalWidth === 1080", timeout=8000)
        self.assertEqual(t.evaluate("document.querySelector('[data-photo-box] img').naturalHeight"), 1440)
        self.assertIn("길게 눌러", t.inner_text("[data-photo-box]"))
        t.click("[data-photo-box] button")
        self.assertTrue(t.locator("[data-photo-box]").is_hidden())

    def test_script_that_fails_is_fetched_again(self):
        """동작 파일을 못 받으면 한 번 더 받고, 그래도 안 되면 새로 고치라고 알린다. 안 그러면 받은 화환이 안 보인다."""
        link = self.page_of("보기수제비") + "#r=%EA%B5%AD%EB%AC%BC&f=%EB%AF%BC%EC%A7%80"
        for fails, want in ((1, True), (9, False)):
            with self.subTest(fails=fails):
                t, left = self.context.new_page(), [fails]

                def answer(r):
                    left[0] -= 1
                    r.abort() if left[0] >= 0 else r.continue_()

                t.route("**/static/app.js*", answer)
                t.goto(self.base + link)
                if want:
                    t.wait_for_selector("body.is-got", timeout=5000)
                else:
                    t.wait_for_selector("[data-broken] button", timeout=5000)
                    self.assertLess(t.locator("[data-broken]").bounding_box()["y"], t.locator("main").bounding_box()["y"])

    def test_wreaths_i_sent_are_checked_every_week(self):
        """보낸 화환은 한데 모이고, 새 주가 되면 그대로인지 시들었는지 달라진다. 첫 화면 맨 위에도 소식이 뜬다."""
        t = self.open()
        self.assertTrue(t.locator("[data-strip]").is_hidden())
        self.send(self.page_of("보기수제비"))
        self.send(self.page_of("보기면옥"))
        self.open()
        self.wait_text("[data-strip]", "꽃은 아직 그대로예요")
        t = self.open("sent/")
        self.wait_text("[data-list]", "보기수제비")
        said = t.inner_text("[data-list]")
        self.assertIn("네이버 AI탭이 추천했어요.", said)
        self.assertIn("아직 추천에 없는 가게예요.", said)
        self.assertEqual(said.count("1월 4일 월요일에 다시 확인"), 2)
        links = t.eval_on_selector_all("[data-list] .do a", "e => e.map(a => [a.href, a.textContent])")
        self.assertEqual((said.count("12월 27일 측정"), [x[1] for x in links]), (2, ["GenRank.com 답변"] * 2))  # 추천됐는지 말하는 줄마다 그 답변이 있는 GenRank.com 쪽으로 간다
        self.assertTrue(all(x[0].startswith("https://www.genrank.com/ko-kr/q/places-dining") for x in links), links)
        table = json.loads((self.out / "n" / "now.json").read_text(encoding="utf-8"))
        table |= dict(week="2027-01-03", monday="1월 11일")
        table["now"] |= {self.page_of("보기수제비").strip("/"): 0, self.page_of("보기면옥").strip("/"): 0b1100}
        t.route("**/n/now.json", lambda r: r.fulfill(json=table))
        self.open()
        self.wait_text("[data-strip]", "보기수제비 꽃이 시들었어요")
        self.open("sent/")
        self.wait_text("[data-list]", "꽃이 시들었어요")
        self.assertIn("드디어 챗GPT와 클로드가 추천했어요!", t.inner_text("[data-list]"))
        self.assertIn("naver-aitab-dry", t.inner_html("[data-list]"))
        t.locator("[data-list] li", has_text="보기면옥").get_by_text("지우기").click()
        self.assertNotIn("보기면옥", t.inner_text("[data-list]"))
        t.route("**/n/now.json", lambda r: r.abort())
        t.reload()
        self.wait_text("[data-sent] [data-state]", "확인하지 못했어요")
        self.assertIn("보기수제비", t.inner_text("[data-list]"))

    def test_shop_not_on_the_list(self):
        t = self.open("mine/#n=" + "보기떡볶이")
        t.select_option("#town", label="신촌")
        self.wait_text("[data-found]", "곳에는 없어요")
        t.route("**/n/seoul-seodaemun.json", lambda r: r.abort())
        t.reload()
        t.select_option("#town", label="신촌")
        self.wait_text("[data-found]", "불러오지 못했어요")
        t.unroute("**/n/seoul-seodaemun.json")
        t.click("[data-found] button")
        self.wait_text("[data-found]", "곳에는 없어요")

    def test_stand_up_and_officials_are_refused(self):
        t = self.open(self.page_of("보기수제비"))
        t.click("[data-stand]")
        t.click("[data-up]")
        self.wait_text("[data-tell]", "화환 왔습니다")
        t.click("[data-close]")
        self.open(self.page_of("보기수제비") + "#stand")  # 첫 화면의 「세워 보기」로 들어오면 바로 열린다
        t.wait_for_selector("[data-standbox][open]")
        t.click("[data-close]")
        t.fill("#from", "청와대 경호실장")
        t.click("[data-send]")
        self.wait_text("[data-warn]", "막아 뒀어요")
        self.assertTrue(t.locator("[data-after]").is_hidden())


def one_color(path, y, u, v, w=320, h=240):
    """가짜 카메라에 비칠 한 색짜리 영상(y4m)."""
    frame = b"FRAME\n" + bytes([y]) * (w * h) + bytes([u]) * (w * h // 4) + bytes([v]) * (w * h // 4)
    path.write_bytes(f"YUV4MPEG2 W{w} H{h} F10:1 Ip A1:1 C420jpeg\n".encode() + frame * 2)
    return path


# 화환을 얹은 캔버스의 평균 밝기. 비어 있는 곳과 그림자는 뺀다
WREATH_LIGHT = """() => {
  const c = document.querySelector('[data-put]'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  let sum = 0, n = 0;
  for (let i = 0; i < d.length; i += 44) if (d[i + 3] === 255) { sum += (d[i] + d[i + 1] + d[i + 2]) / 3; n++ }
  return n > 1000 ? sum / n : -1
}"""


@unittest.skipIf(os.environ.get("SKIP_BROWSER"), "자료만 바뀌는 날에는 건너뜀")
@unittest.skipUnless(sync_playwright, "playwright 없음")
class Camera(Chrome):
    """진짜 가게 앞에 세우기. 파란 한 색만 비치는 가짜 카메라로 켜고, 옮기고, 찍고, 저장해 본다."""

    @staticmethod
    def flags(folder):
        return ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-video-capture={one_color(folder / 'blue.y4m', 90, 190, 90)}"]

    def picture(self, color, w=600, h=800):
        """한 색짜리 사진 파일. 찍어 둔 가게 사진을 대신한다."""
        url = self.tab.evaluate("([c, w, h]) => { const p = Object.assign(document.createElement('canvas'), { width: w, height: h }), x = p.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, w, h); return p.toDataURL() }", [color, w, h])
        return dict(name="shop.png", mimeType="image/png", buffer=base64.b64decode(url.split(",")[1]))

    def at(self, state):
        self.tab.wait_for_selector(f'[data-snap][open][data-at="{state}"]', timeout=8000)

    def where(self):
        return self.tab.locator("[data-put]").bounding_box()

    def test_wreath_stands_in_what_the_camera_sees(self):
        t = self.open(self.page_of("보기수제비"))
        t.evaluate("Object.defineProperty(navigator, 'canShare', { value: undefined, configurable: true })")
        t.fill("#say", "국물이 끝내줘요")
        t.click("[data-camera]")
        self.at("live")
        self.assertGreaterEqual(min(t.eval_on_selector_all("[data-snap] button, [data-snap] input[type=range]", "e => e.map(x => x.getBoundingClientRect().height).filter(Boolean)")), 44)
        first = self.where()
        x, y = first["x"] + first["width"] / 2, first["y"] + first["height"] / 2
        t.mouse.move(x, y)
        t.mouse.down()
        t.mouse.move(x - 60, y - 40, steps=4)
        t.mouse.up()
        moved = self.where()
        self.assertEqual((round(moved["x"] - first["x"]), round(moved["y"] - first["y"])), (-60, -40))
        t.locator("[data-size]").fill("80")
        self.assertGreater(self.where()["height"], moved["height"] * 1.1)
        t.evaluate("seen = document.querySelector('[data-snap] video').srcObject.getTracks()")
        t.click("[data-shoot]")
        self.at("still")
        self.assertEqual(t.evaluate("seen.map(x => x.readyState)"), ["ended"])  # 찍은 뒤에는 카메라를 끈다
        t.click("[data-keep]")
        t.wait_for_function("document.querySelector('[data-photo-box] img')?.naturalWidth === 1080", timeout=8000)
        spots = t.evaluate("""() => {
          const i = document.querySelector('[data-photo-box] img'), c = Object.assign(document.createElement('canvas'), { width: i.naturalWidth, height: i.naturalHeight }), x = c.getContext('2d');
          x.drawImage(i, 0, 0);
          const of = (a, b) => [...x.getImageData(a, b, 1, 1).data].slice(0, 3);
          const row = x.getImageData(0, Math.round(i.naturalHeight * 0.55), i.naturalWidth, 1).data, sky = of(8, 8);
          let other = 0;
          for (let k = 0; k < row.length; k += 4) other += Math.abs(row[k] - sky[0]) + Math.abs(row[k + 1] - sky[1]) + Math.abs(row[k + 2] - sky[2]) > 60;
          return { sky, paper: of(i.naturalWidth - 6, i.naturalHeight - 6), other: other / i.naturalWidth }
        }""")
        self.assertGreater(spots["sky"][2], spots["sky"][0] + 60)  # 위쪽은 카메라에 비친 파랑
        self.assertGreater(min(spots["paper"]), 245)  # 아래에는 흰 띠
        self.assertGreater(spots["other"], 0.15)  # 가운데에는 화환이 서 있다
        t.click("[data-photo-box] button")
        self.assertTrue(t.locator("[data-snap]").is_hidden())

    def test_without_a_camera_a_photo_will_do(self):
        """권한을 막은 휴대폰, 카메라가 없는 컴퓨터, 카톡 안의 브라우저에서는 찍어 둔 사진을 골라 세운다."""
        self.context.add_init_script("navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('no', 'NotAllowedError'))")
        t = self.open(self.page_of("보기수제비"))
        t.click("[data-camera]")
        self.at("ask")
        self.wait_text("[data-snap]", "카메라를 켤 수 없어요")
        t.set_input_files("[data-snap] input[type=file]", dict(name="a.txt", mimeType="text/plain", buffer=b"hello"))
        self.wait_text("[data-snap]", "열 수 없는 사진이에요")
        t.set_input_files("[data-snap] input[type=file]", self.picture("#d8d2c4", 900, 600))
        self.at("still")
        frame = t.locator("[data-frame]").bounding_box()
        self.assertAlmostEqual(frame["width"] / frame["height"], 1.5, places=1)  # 가로 사진은 가로 그대로
        self.assertLessEqual(frame["width"], 390)

    def test_wreath_is_dim_in_the_evening(self):
        self.context.add_init_script("navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('no', 'NotFoundError'))")
        t, light = self.open(self.page_of("보기수제비")), {}
        t.click("[data-camera]")
        self.at("ask")
        for name, color in (("낮", "#cfd2d4"), ("저녁", "#1d2230")):
            t.set_input_files("[data-snap] input[type=file]", self.picture(color))
            self.at("still")
            t.wait_for_timeout(300)
            light[name] = t.evaluate(WREATH_LIGHT)
        self.assertGreater(light["저녁"], 0)
        self.assertLess(light["저녁"], light["낮"] * 0.75, light)

    def test_camera_says_what_is_going_on(self):
        """카메라 코드가 늦게 오면 준비하고 있다고, 못 받으면 못 불러왔다고 알린다. 끄는 법을 알려 준 안내 글은 화환을 끌고 나면 사라진다."""
        t = self.open(self.page_of("보기수제비"))
        t.route("**/snap.js*", lambda r: (time.sleep(1.4), r.continue_()))
        t.click("[data-camera]")
        self.wait_text("[data-toast]", "카메라를 준비하고 있어요")
        self.at("live")
        self.assertIn("문 옆에 놓아 보세요", t.inner_text(".snap .hint"))
        m = self.where()
        t.mouse.move(m["x"] + 100, m["y"] + 200)
        t.mouse.down()
        t.mouse.move(m["x"] + 130, m["y"] + 200, steps=3)
        t.mouse.up()
        self.assertFalse(t.locator(".snap .hint").is_visible())
        c = phone(self.browser)
        self.addCleanup(c.close)
        other = c.new_page()
        other.goto(self.base + self.page_of("보기수제비"))
        other.route("**/snap.js*", lambda r: r.abort())
        other.click("[data-camera]")
        other.wait_for_function("document.querySelector('[data-toast]').innerText.includes('카메라 화면을 못 불러왔어요')", timeout=5000)
        self.assertTrue(other.locator("[data-snap]").is_hidden())

    def test_closing_turns_the_camera_off(self):
        t = self.open(self.page_of("보기수제비") + "#snap")  # 첫 화면에서 들어오면 먼저 무엇을 할지 묻는다
        self.at("ask")
        t.click("[data-cam]")
        self.at("live")
        t.evaluate("seen = document.querySelector('[data-snap] video').srcObject.getTracks()")
        t.click("[data-snap-close]")
        self.assertEqual(t.evaluate("seen.map(x => x.readyState)"), ["ended"])
        self.assertTrue(t.locator("[data-snap]").is_hidden())
        self.assertNotIn("#", t.url)


if __name__ == "__main__":
    if "--table" in sys.argv:
        folder = Path(sys.argv[-1]) if not sys.argv[-1].startswith("--") else ROOT / "dist"
        server, base = serve(folder)
        rows = json.loads((folder / "n" / "shops.json").read_text(encoding="utf-8"))
        pages = ["", rows[0][2], next(p for _, _, p in rows if p[0] == "b"), "mine/", "100/", "r/", "about/"]
        with sync_playwright() as play:
            chrome = play.chromium.launch(channel="chrome")
            print("| 화면 너비 | 옆으로 넘침 | 머리글 | 가장 낮은 누르는 칸 | 가장 작은 입력 글자 |\n|---|---|---|---|---|")
            for w, over, head, press, write in table(chrome, base, pages):
                print(f"| {w}px | {max(over, 0)}px | {head}줄 | {press}px | {write:g}px |")
            print("\n| 390×844 화면에서 | 제목 | 이름 칸 | 화환 그림 | 보내기 단추 |\n|---|---|---|---|---|")
            tab = phone(chrome, fonts=True).new_page()
            for name, path, spots in (("첫 화면", "", ("h1", "[data-go] input", ".shop .pic", ".shop .btn")), ("가게 페이지", rows[0][2], ("h1", "", ".view", "[data-send]"))):
                tab.goto(base + path, wait_until="networkidle")
                at = [tab.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return `${Math.round(r.top)}~${Math.round(r.bottom)}` }", s) if s else "" for s in spots]
                print(f"| {name} | " + " | ".join(at) + " |")
    else:
        unittest.main()

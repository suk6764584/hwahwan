"""만든 쪽이 지켜야 할 것. 보기 자료(tests/sample)로 한 벌 만들어 쪽마다 센다. 「보기…」「지난…」 가게는 지어낸 이름이다."""

import json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "dist"
        s = ROOT / "tests" / "sample"
        subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(ROOT / "site" / "build.py"),
                str(s / "week0.json"),
                str(s / "week.json"),
                "--names",
                str(s / "names"),
                "--out",
                str(cls.out),
                "--base",
                "https://example.org/hwahwan/",
            ],
            check=True,
            capture_output=True,
        )
        cls.pages = {
            str(p.relative_to(cls.out)).replace("\\", "/"): p.read_text(encoding="utf-8").replace("\u00a0", " ")
            for p in cls.out.rglob("*.html")
        }

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_page_can_be_found_and_shared(self):
        titles = [re.search(r"<title>(.+?)</title>", h)[1] for h in self.pages.values()]
        self.assertEqual(len(titles), len(set(titles)))
        for n, h in self.pages.items():
            self.assertNotIn("noindex", h, n)
            self.assertRegex(h, r'<meta name="description" content=".{15,}?"', n)
            self.assertRegex(h, r'og:image" content="https://example\.org/hwahwan/og/\w+\.jpg"', n)
            self.assertRegex(h, r'<link rel="canonical" href="https://example\.org/hwahwan/', n)
        self.assertNotIn("Disallow", (self.out / "robots.txt").read_text())
        self.assertEqual((self.out / "sitemap.xml").read_text().count("<loc>"), len(self.pages) - 1)

    def test_deployed_pages_are_opened_kind_by_kind(self):
        """배포한 뒤 갈래마다 몇 쪽씩 열어 보는 도구(tests/deployed.py). 제목이나 공유 그림이 빠지거나 겹치면 잡아낸다."""
        sys.path[:0] = [str(ROOT / "tests")]
        import deployed

        base = "https://example.org/hwahwan/"
        site = {base + n.removesuffix("index.html"): h for n, h in self.pages.items()} | {base + "sitemap.xml": (self.out / "sitemap.xml").read_text(encoding="utf-8")}
        read = lambda url: (200, site[url]) if url in site else (200, "") if "/og/" in url else (404, "")
        rows, bad = deployed.check(base, read, each=3)
        self.assertEqual(bad, [])
        self.assertEqual({r[0] for r in rows}, {"첫 화면", "가게", "백년가게", "질문", "동네", "업종", "그 밖"})
        here = base + next(n for n in self.pages if n.startswith("w/")).removesuffix("index.html")
        rows, bad = deployed.check(base, read, each=1, also=[here, here + "#f=x", base + "w/00000000/", "https://example.com/"])
        self.assertEqual([r[1] for r in rows].count(here), 1)
        self.assertIn((base + "w/00000000/", "안 열림"), bad)  # 설명서에 적은 주소가 없어지면 알아챈다
        self.assertFalse(any("example.com" in r[1] for r in rows))
        for url, change, want in (
            (base + "100/", lambda h: re.sub(r'<meta property="og:image" .*?>', "", h), "공유 그림"),
            (base, lambda h: h.replace("<title>", "<title></title><x>", 1), "제목"),
            (base + "about/", lambda h: h.replace("출처: ", ""), "출처"),
        ):
            broken = {**site, url: change(site[url])}
            _, bad = deployed.check(base, lambda u: (200, broken[u]) if u in broken else (200, "") if "/og/" in u else (404, ""), each=3)
            self.assertTrue(any(want in why for _, why in bad), (url, want, bad))
        _, bad = deployed.check(base, lambda u: (404, "") if "/og/" in u else read(u), each=1)
        self.assertTrue(bad and all("공유 그림" in why for _, why in bad))

    def test_same_name_in_another_town_has_its_own_title(self):
        """이름이 같은 가게가 여러 동네에 있다. 쪽 제목에는 동네와 업종을 붙이고, 카톡에 뜨는 제목은 짧게 둔다."""
        h = next(h for n, h in self.pages.items() if n.startswith("w/") and "<h1>보기수제비" in h)
        self.assertIn("<title>보기수제비 사장님, 화환 왔습니다 (신촌 한식당)</title>", h)
        self.assertIn('og:title" content="보기수제비 사장님, 화환 왔습니다"', h)

    def test_source_and_week_on_every_page(self):
        for n, h in self.pages.items():
            text = re.sub(r"<[^>]+>", "", h)
            self.assertIn("출처: GenRank.com", text, n)
            self.assertIn("12월 27일 측정", text, n)

    def test_every_card_leads_to_the_answer(self):
        for n, h in self.pages.items():
            for card in re.findall(r'<article class="shop">.*?</article>', h, re.S):
                body = re.sub(r"<svg.*?</svg>", "", card, flags=re.S)
                self.assertRegex(body, r'href="https://www\.genrank\.com/ko-kr/q/[\w-]+--[\w-]+"', n)
                self.assertRegex(re.sub(r"<[^>]+>", "", body), r"\d+월 (\d+일~(\d+월 )?)?\d+일 측정", n)

    def test_links_to_genrank_say_where_they_go(self):
        """답변 쪽으로 가는 링크는 누르는 글자에 GenRank.com 이 적혀 있다. 「클로드 추천」만 적어 두면 글로 읽는 사람은 어디로 가는지 모른다."""
        seen = 0
        for n, h in self.pages.items():
            for text in re.findall(r'<a [^>]*href="https://www\.genrank\.com/ko-kr/q/[^"]+"[^>]*>(.*?)</a>', re.sub(r"<table.*?</table>", "", h)):
                seen += 1
                self.assertIn("GenRank.com", re.sub(r"<[^>]+>", "", text), n)  # 표에서는 머리 칸에 적는다
            for table in (t for t in re.findall(r"<table.*?</table>", h) if "genrank.com/ko-kr/q/" in t):
                self.assertIn("GenRank.com", re.search(r"<thead>.*?</thead>", table)[0], n)
            for part in re.findall(r'<section id="soil">.*?</section>', h):  # AI 가 단 출처의 몫도 GenRank.com 답변에서 센 것이다
                self.assertRegex(part, r"출처: <a href=\"https://www\.genrank\.com/ko-kr/q/[^>]+>GenRank\.com .+?</a>, <span class=\"nb\">12월 27일 측정", n)
        self.assertGreater(seen, 20)

    def test_every_row_of_a_list_leads_to_the_answer(self):
        """글로 늘어놓은 목록에서도 줄마다 그 이름을 찾은 GenRank.com 질문 쪽으로 갈 수 있다."""
        for n, h in self.pages.items():
            for box in re.findall(r'<ul class="years[^"]*">.*?</ul>', h, re.S):
                for row in re.findall(r"<li>.*?</li>", box, re.S):
                    self.assertRegex(row, r'href="https://www\.genrank\.com/ko-kr/q/[\w-]+--[\w-]+"', n)

    def test_shop_page_says_it_all_before_scripts_run(self):
        h = next(h for n, h in self.pages.items() if n.startswith("w/") and "고미정" in h)
        t = re.sub(r"\s+", " ", re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", " ", h, flags=re.S))
        for want in (
            "고미정 연희본점 사장님, 화환 왔습니다",
            "이천쌀밥정식은 20,000원이고",
            "2015년 허가",
            "이전 3주 신촌 추천에 나온 적 없음",
            "신촌 한식 맛집 추천해 줘",
        ):
            self.assertIn(want, t)

    def plain(self, name):
        """그 가게 쪽의 글. 태그와 그림을 뺀 것."""
        h = next(h for n, h in self.pages.items() if n.startswith(("w/", "b/")) and f"<h1>{name}" in h)
        return re.sub(r"\s+", " ", re.sub(r"<(script|style|svg)\b.*?</\1>|<[^>]+>", " ", h, flags=re.S))

    def test_years_are_claimed_only_with_proof(self):
        """허가만 물려받고 이름을 바꾼 집이 있다. 답이나 명단이 오래된 집이라고 말한 집만 「55년 만에」라고 쓴다."""
        self.assertIn("55년 만에 들킴", self.plain("보기수제비"))
        shop = self.plain("보기과자점")
        self.assertNotIn("43년 만에", shop)
        self.assertIn("1983년 허가", shop)
        for n, h in self.pages.items():
            self.assertNotIn("43년 만에", h, n)

    def test_hundred_year_shop_no_ai_knows(self):
        h = next(h for n, h in self.pages.items() if n.startswith("b/") and "<h1>보기면옥" in h)
        self.assertIn("w-wild.webp", h)
        self.assertIn("보기면옥, AI 추천에 없는 백년가게", h)
        t = self.plain("보기면옥")
        self.assertIn("AI 추천에는 아직 없지만 단골은 알고 있어요", re.search(r'<div class="got">.*?</div>', h, re.S)[0])      # 사장님께 가는 첫마디
        for want in ("GenRank.com 답변 48개", "한 번도 안 나왔어요. 그래서 들꽃이에요", "신촌 한식 맛집 추천해 줘", "신촌 맛집 추천해 줘", "신촌 카페 추천해 줘", "다이닝코드", "소상공인시장진흥공단"):
            self.assertIn(want, t)
        self.assertIn('href="https://www.genrank.com/ko-kr/q/places-dining-korean--seoul-seodaemun"', h)

    def test_hundred_year_shop_some_ai_knows(self):
        h = next(h for n, h in self.pages.items() if n.startswith("b/") and "<h1>보기설렁탕" in h)
        self.assertIn("w-naver-aitab.webp", h)
        self.assertIn("w-chatgpt-dry.webp", h)      # 앞선 주에만 부른 AI 의 꽃은 시들어 있다
        self.assertNotIn("추천에 없는", re.search(r"<title>(.*?)</title>", h)[1])

    def test_all_hundred_year_shops_are_listed(self):
        text = lambda n: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", self.pages[n]))
        for want in ("보기면옥", "보기제과", "보기설렁탕", "보기국밥"):
            self.assertIn(want, text("100/index.html"))
            self.assertIn(want, text("r/seoul-seodaemun/index.html"))
        self.assertIn("4곳 중 2곳 없음", text("100/index.html"))
        self.assertIn("백년가게도 5곳 중 2곳이 한 번도 안 나왔어요", text("index.html"))
        self.assertIn('href="/hwahwan/100/"', self.pages["index.html"])

    def test_why_a_first_mention_is_worth_a_wreath(self):
        """식당 100곳 중 몇 곳이 AI 추천에 안 나오는지 첫 줄에서 말하고 아래에서 센 수를 보여 준다. 안 나온 쪽은 적게 어림한다(1,000곳 중 38곳이면 96곳). 세지 못한 주에는 말하지 않는다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        plain = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h)).strip()
        home = self.pages["index.html"]
        self.assertIn("식당 100곳 중 96곳은 4주 내내 안 나왔어요", plain(re.search(r'<p class="lead" data-lead>.*?</p>', home, re.S)[0]))
        self.assertIn("식당 100곳 중 96곳", re.search(r'<meta name="description" content="(.*?)"', home)[1])
        part = plain(re.search(r'<section id="never">.*?</section>', home, re.S)[0])
        for want in ("식당 100곳 중 96곳은 AI 추천에 안 나와요", "영업 중인 식당 1,000곳", "많아야 38곳", "출처: GenRank.com", "12월 6일~27일 측정", "인허가 자료"):
            self.assertIn(want, part)
        week = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))
        for rare, want in ((dict(open=1000, named=41), "100곳 중 95곳"), (None, "")):
            with tempfile.TemporaryDirectory() as d:
                site = build.Site([{**week, "rare": rare}], Path(d), "https://example.org/hwahwan/")
                site.home_page()
                said = plain((Path(d) / "index.html").read_text(encoding="utf-8"))
            self.assertEqual(re.findall(r"식당 (100곳 중 \d+곳)", said), [want] * said.count("식당 100곳"))
            self.assertEqual("식당 100곳" in said, bool(want))
            self.assertIn("백년가게", said)

    def test_camera_is_on_every_wreath_page(self):
        """화환이 놓인 쪽마다 진짜 가게 앞에 세우는 단추와 카메라 화면이 하나씩 있다. 첫 화면의 사진에는 그 카메라 화면을 얹고, 단추는 그 가게의 카메라로 간다."""
        for n, h in self.pages.items():
            has = n.startswith(("w/", "b/", "mine/"))
            self.assertEqual((h.count("data-camera"), h.count("<dialog class=\"snap\"")), (has, has), n)
        self.assertTrue((self.out / "static" / "snap.js").exists())
        part = re.search(r'<section id="real">.*?</section>', self.pages["index.html"], re.S)[0]
        self.assertIn("/static/img/front.webp", part)
        self.assertIn('data-store="s9"', part)
        path = re.search(r'href="/hwahwan/(w/\w+/)#snap"', part)[1]
        name = re.search(r"data-sign.*?>(.*?)</text>", part, re.S)[1]
        self.assertIn(f"<h1>{name}에", self.pages[path + "index.html"])

    def test_nobody_wins_the_perfect_attendance_prize(self):
        """네 주 동안 가장 많이 나온 집. 물은 횟수만큼 꽃을 늘어놓고 빠진 자리에만 시든 꽃을 둔다. 그 집 화환에도 빠진 횟수만큼만 시든 꽃을 꽂는다."""
        text = lambda h: re.sub(r"\s+", " ", re.sub(r"<(script|style|svg)\b.*?</\1>|<[^>]+>", " ", h, flags=re.S))
        part = re.search(r'<section id="most">.*?</section>', self.pages["index.html"], re.S)[0]
        for want in ("개근상 받을 가게가 없어요", "나온 이름 120개 중 24번 다 나온 가게는 없고", "23번", "보기반점", "12월 27일 네이버 AI탭에서 빠짐", "출처: GenRank.com", "12월 6일~27일 측정"):
            self.assertIn(want, text(part))
        marks = re.findall(r'<i class="fl (\w+)">', re.search(r'<a class="stamps".*?</a>', part, re.S)[0])
        self.assertEqual(marks, list("abcdef") * 3 + ["a", "bx", "c", "d", "e", "f"])
        self.assertIn('href="https://www.genrank.com/ko-kr/q/places-dining-korean--seoul-seodaemun">GenRank.com', part)
        h = next(h for n, h in self.pages.items() if n.startswith("w/") and "<h1>보기반점" in h)
        self.assertIn("<title>보기반점 사장님, 화환 왔습니다 (신촌 한식당)</title>", h)
        view = re.search(r'<div class="view">.*?</svg>', h, re.S)[0]
        dry = re.findall(r'<clipPath id="(\w+)"><path d="([^"]+)"/></clipPath><image href="[^"]*w-([\w-]+)-dry\.webp"', view)
        self.assertEqual([(ai, d.count("M")) for _, d, ai in dry], [("naver-aitab", 1)])
        for ai in ("naver-briefing", "naver-aitab", "chatgpt", "claude", "google-overview", "gemini"):
            self.assertIn(f"/w-{ai}.webp", view)
        for want in ("아깝다 개근상", "4주 GenRank.com 답변 24개 중 23개에 나왔어요", "12월 27일 네이버 AI탭만 빠졌어요", "이번 주 답변에는 없었어요", "1992년"):
            self.assertIn(want, text(h))
        self.assertNotIn("처음 추천", text(h))
        table = re.search(r'<table class="days">.*?</table>', h, re.S)[0]
        self.assertEqual((table.count('alt="나옴"'), table.count('alt="빠짐"')), (23, 1))
        rows = {name: (what, path) for name, what, path in json.loads((self.out / "n" / "shops.json").read_text(encoding="utf-8"))}
        self.assertEqual(rows["보기반점"][0], "신촌 한식당, 24번 중 23번 추천")

    def test_perfect_attendance_is_celebrated(self):
        """빠짐없이 나온 집이 생기면 첫 화면의 말과 리본이 함께 바뀐다. 어느 주에 빠졌는지 모를 때는 날짜를 지어내지 않는다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        def home(**change):
            week = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))
            week["most"]["shops"][0].update(change.pop("shop"))
            week["most"].update(change)
            with tempfile.TemporaryDirectory() as d:
                site = build.Site([week], Path(d), "https://example.org/hwahwan/")
                site.home_page()
                site.shop_page(week["most"]["shops"][0], week["week"])
                html = (Path(d) / "index.html").read_text(encoding="utf-8")
                shop = next(Path(d).glob("w/*/index.html")).read_text(encoding="utf-8")
            return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.search(r'<section id="most">.*?</section>', html, re.S)[0])), html, shop

        six = [a["id"] for a in json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))["most"]["shops"][0]["ais"]]
        said, html, shop = home(top=24, full=1, at_top=1, shop=dict(hits=24, missed={}, now=six, days=[dict(week=w, ais=six) for w in ("2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27")]))
        self.assertIn("개근상 받을 가게는 1곳이에요", said)
        self.assertNotIn("빠짐", said)
        self.assertNotIn("시든", said)
        self.assertIn('data-say="AI 추천 개근상" aria-pressed="true"', shop)
        said, html, shop = home(shop=dict(days=[]))
        self.assertIn("네이버 AI탭에서 한 번 빠짐", said)
        self.assertNotIn("12월 27일 네이버", said)
        self.assertNotIn('<table class="days">', shop)
        marks = re.findall(r'<i class="fl (\w+)">', re.search(r'<a class="stamps".*?</a>', html, re.S)[0])
        self.assertEqual((len(marks), marks.count("bx")), (24, 1))

    def test_answers_that_cite_genrank(self):
        """AI 가 GenRank.com 을 출처로 달기 시작했다. 주마다 센 수와 답에 적힌 문장, 그 질문으로 가는 링크를 함께 보여 준다."""
        part = re.search(r'<section id="echo">.*?</section>', self.pages["index.html"], re.S)[0]
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", part))
        for want in ("미용실 답변 73개 중 39개", "11월 29일에는 하나도 없었어요", "네이버 AI 브리핑", "보기헤어가 가장 높은 점수를 기록했습니다", "12월 27일 측정"):
            self.assertIn(want, text)
        self.assertIn('href="https://www.genrank.com/ko-kr/q/services-beauty-hair--seoul-seodaemun"', part)
        self.assertIn('href="https://www.genrank.com/ko-kr/c/services-beauty-hair"', part)
        self.assertEqual(re.findall(r"<dt>(.*?)</dt><dd>(\d+)", part), [("11월 29일", "0"), ("12월 20일", "30"), ("12월 27일", "39")])

    def test_first_screen_finds_a_shop_by_name(self):
        """첫 화면에 이름을 적으면 바로 그 집 화환으로 간다. 자바스크립트가 없으면 내 단골집 쪽으로 넘어간다."""
        home = self.pages["index.html"]
        self.assertRegex(home, r'<form class="go" action="/hwahwan/mine/" data-go>')
        rows = json.loads((self.out / "n" / "shops.json").read_text(encoding="utf-8"))
        by = {name: (what, path) for name, what, path in rows}
        self.assertEqual(by["보기수제비"][0], "신촌 한식당, 이번 주 새로 추천")
        self.assertEqual(by["보기면옥"][0], "신촌 식당, 백년가게")
        for _, path in by.values():
            self.assertTrue((self.out / path / "index.html").is_file(), path)
        self.assertEqual(by["지난분식"][0], "신촌 한식당, 12월 20일 처음 추천")      # 새 주가 올라와도 지난 가게를 이름으로 찾아간다
        self.assertLess([r[0] for r in rows].index("보기수제비"), [r[0] for r in rows].index("지난분식"))

    def test_one_shop_is_found_once(self):
        """처음 추천된 집이 백년가게이기도 하면 가게 쪽 하나로만 안내한다. 다른 동네의 같은 이름은 따로 둔다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        weeks = [json.loads((ROOT / "tests" / "sample" / n).read_text(encoding="utf-8")) for n in ("week0.json", "week.json")]
        star = weeks[1]["hundred"]["shops"][0]
        weeks[1]["hundred"]["shops"] += [{**star, "name": n, "slug": n, "towns": t} for n, t in (("보기 수제비", ["seoul-seodaemun"]), ("보기다방", ["busan"]))]
        with tempfile.TemporaryDirectory() as d:
            build.Site(weeks, Path(d), "https://example.org/hwahwan/").finder()
            rows = json.loads((Path(d) / "n" / "shops.json").read_text(encoding="utf-8"))
        kinds = lambda *n: [path[:1] for name, _, path in rows if name in n]
        self.assertEqual((kinds("보기수제비", "보기 수제비"), kinds("보기다방")), (["w"], ["w", "b"]))

    def test_mine_has_another_first_say_for_a_listed_shop(self):
        """추천에 이미 있는 가게에 「AI야 여기도 있다」는 맞지 않는다. 이름을 찾은 뒤 바꿔 쓸 문구를 함께 건넨다."""
        data = json.loads(re.search(r'id="data">(.*?)</script>', self.pages["mine/index.html"], re.S)[1])
        self.assertEqual((data["say"], data["listed"]), ("AI야 여기도 있다", "유명해져도 아는 척해요"))
        self.assertIn("data.listed", (self.out / "static" / "app.js").read_text(encoding="utf-8"))

    def test_sent_wreaths_can_be_checked_every_monday(self):
        """보낸 화환이 시들었는지 다시 본다. 쪽이 있는 모든 가게의 이번 주 상태표와 월요일 달력 알림을 함께 낸다."""
        now = json.loads((self.out / "n" / "now.json").read_text(encoding="utf-8"))
        pages = {n.removesuffix("/index.html") for n in self.pages if n[:2] in ("w/", "b/")}
        self.assertEqual(set(now["now"]), pages)
        ids = [i for i, _ in now["ais"]]
        path = lambda name: next(n for n, h in self.pages.items() if n[:2] in ("w/", "b/") and f"<h1>{name}" in h).removesuffix("/index.html")
        called = lambda name: [a for i, a in enumerate(ids) if now["now"][path(name)] >> i & 1]
        self.assertEqual(called("보기수제비"), ["naver-aitab"])
        self.assertEqual(called("지난국밥"), [])  # 지난주에 나왔다가 이번 주에 빠진 집
        self.assertEqual((called("보기설렁탕"), called("보기면옥")), (["naver-aitab"], []))
        self.assertEqual((now["week"], now["monday"]), ("2026-12-27", "1월 4일"))
        self.assertRegex(self.pages["sent/index.html"], r"data-sent>.*월요일마다")
        self.assertIn('href="/hwahwan/monday.ics">1월 4일 새 추천 알림 받기</a>', self.pages["index.html"])
        self.assertIn('href="/hwahwan/sent/" hidden data-strip', self.pages["index.html"])      # 보낸 것이 있으면 첫 화면 맨 위에 소식이 뜬다
        event = (self.out / "monday.ics").read_bytes().decode("utf-8")
        for want in ("DTSTART:20270104T000000Z\r\n", "RRULE:FREQ=WEEKLY;COUNT=4\r\n", "https://example.org/hwahwan/sent/"):
            self.assertIn(want, event.replace("\r\n ", ""))
        self.assertLessEqual(max(len(line.encode()) for line in event.split("\r\n")), 75)

    def test_says_when_only_part_of_the_answers_came(self):
        """하루 API 몫이 모자라 일부만 받은 주에는 몇 개까지 받았는지 첫 화면에 적는다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        week = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))
        for got, want in ((week["asked"], False), (week["asked"] - 2, True)):
            with tempfile.TemporaryDirectory() as d:
                site = build.Site([{**week, "questions": got}], Path(d), "https://example.org/hwahwan/")
                site.home_page()
                home = (Path(d) / "index.html").read_text(encoding="utf-8")
            self.assertEqual(f"질문 {week['asked']}개 중 {got}개까지 받았어요" in home, want)

    def test_first_means_since_when(self):
        """「처음」이 언제부터 셈한 처음인지 첫 화면과 설명 쪽에 적는다."""
        for n in ("index.html", "about/index.html"):
            self.assertIn("식당은 12월 6일부터, 카페는 10월 25일부터", re.sub(r"<[^>]+>", "", self.pages[n]).replace("\u00a0", " "), n)

    def test_first_screen_can_change_to_any_town(self):
        """첫 화면의 동네 창에는 이번 주 가게가 있는 동네가 모두 있고, 그 동네 쪽마다 옮겨 올 첫 줄과 가게 줄이 있다."""
        sheet = re.search(r"<dialog.*?</dialog>", self.pages["index.html"], re.S)[0]
        towns = set(re.findall(r'href="/hwahwan/(r/[\w-]+/)" data-town=', sheet))
        self.assertEqual(towns, {n.removesuffix("index.html") for n in self.pages if n.startswith("r/") and n != "r/index.html"})
        for n in ("index.html", *(t + "index.html" for t in towns)):
            self.assertRegex(self.pages[n], r'<p class="lead" data-lead><a href="https://www\.genrank\.com/ko-kr/r', n)
            self.assertRegex(self.pages[n], r"<div data-town-street>.*?<article", n)

    def test_pictures_are_ready_when_the_page_is_captured(self):
        """decoding="async" 를 달면 다 받은 그림도 한 박자 늦게 그려져, 쪽을 통째로 찍을 때 빈칸으로 남는 일이 있다(여섯 번에 한 번)."""
        for n, h in self.pages.items():
            self.assertNotIn('decoding="async"', h, n)

    def test_first_source_link_comes_early(self):
        """검색 로봇이나 읽어 주는 기기가 그림보다 자료와 출처 링크를 먼저 만난다."""
        home = self.pages["index.html"]
        self.assertLess(home.index("https://www.genrank.com/ko-kr/r"), home.index("<svg"))
        card = re.search(r'<article class="shop">.*?</article>', home, re.S)[0]
        self.assertLess(card.index("https://www.genrank.com/ko-kr/q/"), card.index("<svg"))

    def test_failure_words_are_made_only_when_it_fails(self):
        """동작 파일을 못 받았다는 말은 정말 못 받았을 때 만든다. 숨겨만 두면 글만 읽는 도구에는 제목보다 먼저 나온다."""
        for n, h in self.pages.items():
            words = re.sub(r"<(script|style)\b.*?</\1>", "", h, flags=re.S)
            self.assertNotIn("불러오지 못했어요", words, n)
            self.assertNotRegex(words, r"onerror=", n)

    def test_dates_stay_on_one_line(self):
        """본문에서는 「12월」과 「27일」 사이가 안 끊기는 빈칸이다. 링크 미리보기에 쓰는 머리와 스크립트가 읽는 자료는 보통 빈칸 그대로다."""
        home = (self.out / "index.html").read_text(encoding="utf-8")
        head, body = home.split("<body>")
        words = re.sub(r"<(script|svg|dt)\b.*?</\1>", "", body, flags=re.S)
        self.assertIn("12월\u00a027일", words)
        self.assertNotRegex(re.sub(r"<[^>]*>", "|", words), r"\d월 \d+일")
        self.assertIn("추천해\u00a0줘", words)
        self.assertNotIn("\u00a0", head + "".join(re.findall(r'<script type="application/json".*?</script>', body, re.S)))

    def test_decades_add_up(self):
        """십 년씩 묶은 목록은 중간에 끊지 않는다. 적어 둔 숫자와 줄 수가 같고, 업종 쪽에는 허가 연도를 아는 가게가 모두 있다."""
        week = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))
        for n, h in self.pages.items():
            folds = re.findall(r"<summary><b>(.*?)</b><span>(\d+)곳</span></summary>(.*?)</details>", h, re.S)
            for name, count, rows in folds:
                self.assertEqual(int(count), len(re.findall(r"<li>", rows)), (n, name))
            if n.startswith("c/"):
                leaf = n.split("/")[1]
                self.assertEqual(sum(int(c) for _, c, _ in folds), sum(s["leaf"] == leaf and bool(s.get("open")) for s in week["shops"]), n)

    def test_one_flower_for_each_hundred_year_shop(self):
        """꽃밭의 꽃 수는 명단의 가게 수와 같고, 흰 들꽃은 한 번도 안 나온 가게 수와 같다."""
        week = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))["hundred"]
        bed = re.search(r'<a class="field".*?</a>', self.pages["index.html"], re.S)[0]
        marks = re.findall(r'<i class="fl (\w+)">', bed)
        self.assertEqual((len(marks), marks.count("w"), marks.count("n")), (week["all"], week["never"], week["near"]))

    def test_how_long_each_flower_lasts(self):
        """지난주에 처음 추천한 가게를 같은 AI 가 이번 주에도 추천한 몫. 손으로 센 것과 같아야 한다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        weeks = [json.loads((ROOT / "tests" / "sample" / n).read_text(encoding="utf-8")) for n in ("week0.json", "week.json")]
        first, still = {}, {}
        for s in weeks[0]["shops"]:
            for a in s["ais"]:
                first[a["id"]] = first.get(a["id"], 0) + 1
                still[a["id"]] = still.get(a["id"], 0) + (a["id"] in weeks[1]["still"].get(build.Site.code(s), []))
        with tempfile.TemporaryDirectory() as d:
            life = build.Site(weeks, Path(d), "https://example.org/hwahwan/").bloom_life()
        self.assertEqual({r["id"]: (r["first"], r["still"]) for r in life}, {a: (n, still[a]) for a, n in first.items()})
        self.assertEqual([r["share"] for r in life], sorted((r["share"] for r in life), reverse=True))

    def test_nothing_stays_dark_after_a_tap(self):
        """손가락으로 누르면 :hover 가 남아 단추가 검게 굳는다. 마우스가 있을 때만 쓰고, 누를 때 번쩍이는 색도 끈다."""
        css = (self.out / "static" / "style.css").read_text(encoding="utf-8")
        mouse = css[(i := css.index("@media (hover: hover) and (pointer: fine) {")) : css.index("\n}", i)]
        self.assertEqual(css.count(":hover"), mouse.count(":hover"))
        for want in ("-webkit-tap-highlight-color: transparent", "touch-action: manipulation", "env(safe-area-inset-bottom)"):
            self.assertIn(want, css)
        self.assertIn("viewport-fit=cover", self.pages["index.html"])

    def test_every_question_keeps_its_page(self):
        """이번 주에 새로 나온 가게가 없는 질문도 쪽이 있어 지난주에 받은 링크가 열린다. 그 쪽에는 앞서 처음 나온 가게를 보여 준다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        weeks = [json.loads((ROOT / "tests" / "sample" / n).read_text(encoding="utf-8")) for n in ("week0.json", "week.json")]
        weeks[1]["asks"] |= {"places-dining-japanese--seoul-seodaemun": "신촌 일식 맛집 추천해 줘"}  # 한 번도 새 가게가 없던 질문
        weeks[1]["shops"] = [s for s in weeks[1]["shops"] if s["leaf"] != "places-dining-korean"]  # 이번 주에만 새 가게가 없는 질문
        with tempfile.TemporaryDirectory() as d:
            site = build.Site(weeks, Path(d), "https://example.org/hwahwan/")
            site.town_pages()
            page = lambda slug: (Path(d) / "q" / slug / "index.html").read_text(encoding="utf-8")
            for slug in weeks[1]["asks"]:
                self.assertIn(f"{weeks[1]['asks'][slug]}: 이번 주 새로 나온 가게", page(slug))
            quiet, never = page("places-dining-korean--seoul-seodaemun"), page("places-dining-japanese--seoul-seodaemun")
        self.assertIn("<title>신촌 한식 맛집 추천해 줘: 이번 주 새로 나온 가게 없음</title>", quiet)
        self.assertIn("12월 27일 GenRank.com 답변에는 새로 나온 가게가 없었어요. 아래는 12월 20일에 처음 나온 가게 4곳이에요.", re.sub(r"<[^>]+>", "", quiet).replace("\u00a0", " "))
        self.assertIn('class="shop"', quiet)
        self.assertIn("앞서 처음 나온 가게: 지난국밥, ", quiet)
        self.assertNotIn('class="shop"', never)
        self.assertNotIn("앞서 처음 나온 가게", never)
        self.assertIn('<a class="btn main" href="/hwahwan/r/seoul-seodaemun/">신촌 가게 보기</a>', never)
        self.assertIn('href="https://www.genrank.com/ko-kr/q/places-dining-japanese--seoul-seodaemun"', never)

    def test_heads_say_what_each_page_is(self):
        """제목, 설명, 공유 그림은 heads.py 한 곳에서 나온다. 갈래가 달라도 주소와 제목이 겹치지 않는다."""
        sys.path[:0] = [str(ROOT / "site")]
        import heads

        town, when = dict(name="신촌", full="서울특별시 서대문구"), "12월 27일"
        s = dict(name="가미분식", leaf="places-dining", region="seoul-seodaemun", leaf_name="식당", kind="식당", q="신촌 맛집 추천해 줘", month=[], now=[])
        made = [
            heads.shop(s, "0a448707", town, "12월 27일에 물었더니 추천했어요.", True),
            heads.star(s, "3e7279ce", town, "한 번도 안 나왔어요."),
            heads.question("places-dining--seoul-seodaemun", s["q"], [s], [], when, "0a448707"),
            heads.town("seoul-seodaemun", town, [s], when, "0a448707"),
            heads.kind("places-dining", "식당", [s], when, "0a448707"),
        ]
        for k in ("path", "title", "desc"):
            self.assertEqual(len({m[k] for m in made}), 5, k)
        self.assertEqual([m["path"][:2] for m in made], ["w/", "b/", "q/", "r/", "c/"])
        self.assertTrue(all("가미분식" in m["title"] + m["desc"] for m in made))

    def test_first_screen_styles_are_in_the_html(self):
        """첫 화면 모양은 첫 HTML 안에 있고, 나머지는 가게 줄 다음에 받는다. 다른 쪽은 머리에서 style.css 하나로 받는다."""
        home, shop = self.pages["index.html"], next(h for n, h in self.pages.items() if n.startswith("w/"))
        inside = re.search(r"<style>(.*?)</style>", home, re.S)[1]
        for want in ("--t1:clamp(28px, 7.7vw, 56px)", ".street{display:flex", "@media (min-width: 900px){", "url(/hwahwan/static/fonts/ribbon.woff2)"):
            self.assertIn(want, inside)
        self.assertNotIn("/*", inside)
        self.assertRegex(home, r'<link rel="stylesheet"[^>]*><script> </script>')  # 파이어폭스도 모양이 온 뒤에 아래쪽을 그린다
        self.assertIn("다음 추천은 1월 4일 월요일에 올라와요.</span> 보낸 화환이 시들었는지도 그날 알 수 있어요.", home)
        self.assertLess(home.index('class="street"'), home.index('rel="stylesheet"'))
        self.assertLess(shop.index('rel="stylesheet"'), shop.index("<body"))
        self.assertNotIn("<style>", shop)
        css = (self.out / "static" / "style.css").read_text(encoding="utf-8")
        self.assertLess(css.index(".street {"), css.index(".view {"))  # 다른 쪽이 받는 파일에는 둘이 이어져 있다

    def test_each_answer_links_to_its_own_question(self):
        """AI마다 다른 질문에서 말했으면 답변도 그 질문으로 이어진다. 첫머리에는 질문을 그대로 옮기지 않고 무엇을 물었는지만 적는다."""
        h = next(h for n, h in self.pages.items() if n.startswith("w/") and "<h1>보기과자점" in h)
        said = re.search(r'<ul class="said">.*?</ul>', h, re.S)[0]
        self.assertEqual(re.findall(r"/q/([\w-]+)--", said), ["places-dining", "places-cafes", "places-cafes"])
        self.assertIn("12월 27일에 신촌 맛집과 카페를 물었더니 네이버 AI 브리핑, 챗GPT, 구글 AI 개요가 추천했어요", h)
        self.assertIn("12월 27일에 「신촌 한식 맛집 추천해 줘」라고 물었더니 네이버 AI탭이 추천했어요", next(h for n, h in self.pages.items() if n.startswith("w/") and "<h1>보기수제비" in h))

    def test_wilted_when_no_longer_named(self):
        gone = next(h for n, h in self.pages.items() if n.startswith("w/") and "지난국밥 사장님" in h)
        self.assertIn("w-naver-aitab-dry.webp", gone)
        self.assertIn("12월 27일에는 빠져서 꽃이 시들었어요", gone)
        first = re.search(r'<article class="shop">.*?</article>', self.pages["last/index.html"], re.S)[0]
        self.assertIn("-dry-c.webp", first)      # 빠졌다는 말 바로 아래에는 시든 화환부터 세운다
        half = next(h for n, h in self.pages.items() if n.startswith("w/") and "지난냉면 사장님" in h)
        self.assertIn("w-naver-briefing-dry.webp", half)
        self.assertIn("w-google-overview.webp", half)

    def test_links_stay_inside_and_no_key_leaks(self):
        have = {"/hwahwan/" + n.removesuffix("index.html") for n in self.pages}
        for n, h in self.pages.items():
            self.assertNotIn("grk_", h, n)
            for u in re.findall(r'(?:href|src)="(/hwahwan/[^"#]*)', h):
                self.assertTrue(u in have or (self.out / u.removeprefix("/hwahwan/")).is_file(), (n, u))

    def test_neighbours_have_different_shopfronts(self):
        """비슷한 때 문 연 식당이 나란히 서도 가게 앞 모습이 바로 되풀이되지 않는다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        week = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))
        one = next(s for s in week["shops"] if s["kind"] == "식당")
        week["shops"] = [{**one, "slug": f"집{i}", "name": f"집{i}", "open": f"{1975 + i}-01-01"} for i in range(9)]
        site = build.Site([week], self.out, "https://example.org/hwahwan/")
        row = [site.face[site.code(s)] for s in build.by_age(week["shops"])]
        self.assertTrue(all(a != b for a, b in zip(row, row[1:])), row)
        # 첫 화면은 오래된 집부터 골라 세우므로 나이순과 다르다. 그 줄에서도 되풀이되지 않는다
        week["shops"] = [{**s, "aged": i % 2 == 0, "region": f"r{i}"} for i, s in enumerate(week["shops"])]
        week["regions"] = {f"r{i}": dict(name=f"동네{i}", full="서울", sido="서울") for i in range(9)}
        site = build.Site([week], self.out, "https://example.org/hwahwan/")
        row = [site.face[site.code(s)] for s in site.lead]
        self.assertEqual(len(row), 8)
        self.assertTrue(all(a != b for a, b in zip(row, row[1:])), row)

    def test_share_pictures_find_their_images(self):
        """공유 그림을 찍는 쪽은 만든 폴더의 맨 위에서 열린다. 그림 주소가 모두 그 아래 실제 파일이어야 한다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build
        import og

        weeks = [json.loads((ROOT / "tests" / "sample" / f).read_text(encoding="utf-8")) for f in ("week0.json", "week.json")]
        site = build.Site(weeks, self.out, "https://example.org/hwahwan/")
        site.cards = [(site.code(s), s, w["week"]) for w in weeks for s in [*w["shops"], *w.get("most", {}).get("shops", [])]]
        site.stars = [(site.star_code(s), s) for s in site.now["hundred"]["shops"]]
        pages = og._pages(site)
        self.assertEqual(len(pages), 20)      # 가게 13곳, 백년가게 4곳, 첫 화면, 백년가게, 내 단골집
        for name, html in pages:
            found = re.findall(r'<image[^>]*href="(/[^"]+)"', html) + re.findall(r"url\((/static/img/[^)]+)\)", html)
            self.assertGreaterEqual(len(found), 3, name)
            for u in found:
                self.assertTrue((self.out / u[1:]).is_file(), (name, u))

    def test_only_recent_weeks_get_their_own_share_picture(self):
        """가게가 한 주에 이천 곳이 넘는다. 공유 그림은 최근 두 주만 따로 그리고 더 지난 집은 첫 화면 그림을 쓴다."""
        sys.path[:0] = [str(ROOT / "site"), str(ROOT / "pipeline")]
        import build

        last = json.loads((ROOT / "tests" / "sample" / "week.json").read_text(encoding="utf-8"))
        old = [{**last, "week": w, "shops": [{**last["shops"][0], "slug": w, "name": w}], "still": {}} for w in ("2026-12-13", "2026-12-20")]
        with tempfile.TemporaryDirectory() as d:
            site = build.Site([*old, last], Path(d) / "x", "https://example.org/hwahwan/")
            site.build()
            self.assertEqual({w for _, _, w in site.cards}, {"2026-12-20", "2026-12-27"})
            for shop, want in ((old[0]["shops"][0], "home"), (old[1]["shops"][0], site.code(old[1]["shops"][0]))):
                self.assertIn(f"/og/{want}.jpg", (Path(d) / "x" / "w" / site.code(shop) / "index.html").read_text(encoding="utf-8"))

    def test_same_letters_in_python_and_browser(self):
        """리본 글씨 자리는 파이썬(첫 HTML)과 브라우저(고쳐 쓸 때)가 같은 식으로 셈해야 글씨가 튀지 않는다."""
        squeeze = lambda p: re.sub(r"\s+|\b0(?=\.)", "", (ROOT / p).read_text(encoding="utf-8"))
        js, py = squeeze("site/static/app.js").replace("ROOM", "room"), squeeze("site/scene.py")
        for rule in ("47,room/(units*1.06)", "fs*1.28,room/units", "(room-units*step)*.32"):
            self.assertIn(rule, js)
            self.assertIn(rule, py)


if __name__ == "__main__":
    unittest.main()

"""한 주치 자료를 만드는 순서 시험. 가짜 API 가 문서(api/v2/docs.md)와 같은 꼴로 답한다."""

import contextlib, gzip, io, json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import build_data as bd, genrank, ledger, names, places

WEEK, LAST = "2026-12-27", "2026-12-20"
MODELS = [{"model_id": "openai/gpt-5.6-luna", "name": "ChatGPT"}, {"model_id": "serpapi/naver-ai-mode", "name": "Naver AI Tab"}]


def ans(slug, text, called, cells, week=WEEK):
    """called: {모델: [(id, 이름)]}, cells: {id: {모델: 4주 언급 수}}"""
    return {
        "question": {"slug": slug, "text": text},
        "week_start": week,
        "models": MODELS,
        "entities": [{"id": i, "slug": i, "name": n} for i, n in {i: n for es in called.values() for i, n in es}.items()],
        "responses": [
            {
                "model_id": m,
                "status": "ok",
                "week_start": week,
                "response_text": "\n".join(f"- {n}: 점심에 붐비는 집입니다." for _, n in es),
                "entities": [
                    {"id": i, "slug": i, "name": n, "rank": k + 1, "role": "answer"} for k, (i, n) in enumerate(es)
                ],
                "citations": [],
            }
            for m, es in called.items()
        ],
        "cells_4w": {
            "from_week": "2026-12-06",
            "to_week": week,
            "cells": [
                {"entity_id": i, "model_id": m, "trials": 4, "mentions": v}
                for i, by in cells.items()
                for m, v in by.items()
            ],
        },
    }


GPT, TAB = "openai/gpt-5.6-luna", "serpapi/naver-ai-mode"
KOR, DIN = "places-dining-korean--seoul-seodaemun", "places-dining--seoul-seodaemun"
A = {
    KOR: ans(
        KOR,
        "신촌 한식 맛집 추천해 줘",
        {GPT: [("a", "먼동"), ("b", "신촌수제비"), ("z", "없는집")], TAB: [("a", "먼동"), ("c", "고삼이")]},
        {"a": {GPT: 1, TAB: 1}, "b": {GPT: 1, TAB: 0}, "c": {GPT: 0, TAB: 4}, "z": {GPT: 1, TAB: 0}},
    ),
    DIN: ans(DIN, "신촌 맛집 추천해 줘", {GPT: [("b", "신촌수제비")], TAB: []}, {"b": {GPT: 3, TAB: 0}}),
}
ROWS = [
    dict(업종="식당", 키=names.norm(n), 사업장명=n, 인허가일자=d, 주소="서울특별시 서대문구 연세로 " + str(i))
    for i, (n, d) in enumerate((("먼동", "1988-03-02"), ("신촌수제비", "1971-08-01"), ("고삼이", "2009-01-01")))
]


def first(answers, week=WEEK):
    """장부를 새로 만들어 이번 주 처음 나온 이름을 고른다."""
    known = ledger.Ledger(Path(tempfile.mkdtemp()))
    known.learn({s: {week: a} for s, a in answers.items()})
    return bd.first(answers, known)


class Fake:
    """경로와 물음에 맞는 답을 내고 부른 횟수만큼 몫을 줄인다."""

    calls = property(lambda self: len(self.log))

    def __init__(self, answers, left=1000, region="seoul-seodaemun"):
        self.a, self.left, self.log, self.month, self.region = answers, left, [], None, region

    def get(self, path, **q):
        n = len(q["slugs"].split(",")) if "slugs" in q else 1
        self.log.append((path, q))
        if n > self.left:
            raise genrank.QuotaExceeded("몫이 모자랍니다")
        self.left -= n
        if path == "/runs":
            return {
                "runs": [
                    {"week_start": WEEK, "status": "completed", "scope": "regional"},
                    {"week_start": LAST, "status": "completed", "scope": "regional"},
                ]
            }
        if path == "/regions":
            return {
                "regions": [
                    {
                        "slug": self.region,
                        "leaves": [{"key": k.split("--")[0], "published": True, "weeks_measured": 9} for k in self.a],
                    }
                ]
            }
        if path == "/questions/results":
            return {
                "results": [self.a[s] for s in q["slugs"].split(",") if s in self.a],
                "missing": [],
                "unchanged": [],
            }
        if path.endswith("/results"):  # 지난 주의 답. 재지 않은 주로 친다
            return None
        raise AssertionError(path)


class Pick(unittest.TestCase):
    def test_model_names(self):
        """2026-12-27 주에 실제로 온 이름표. 네이버 브리핑의 주소에도 overview 가 들어 있어 네이버부터 가른다."""
        for model_id, name, want in (
            ("anthropic/claude-haiku-5.5", "Claude Haiku 5.5", "claude"),
            ("google/gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite", "gemini"),
            ("openai/gpt-6-luna", "GPT-6 Luna", "chatgpt"),
            ("serpapi/google-ai-overview", "Google AI Overviews", "google-overview"),
            ("serpapi/naver-ai-mode", "Naver AI Tab", "naver-aitab"),
            ("serpapi/naver-ai-overview", "Naver AI Briefing", "naver-briefing"),
            ("x/none", "모르는 모델", None),
        ):
            self.assertEqual(bd.ai_id({"model_id": model_id, "name": name}), want)

    def test_name_known_in_another_question_is_not_first(self):
        got = {s["slug"]: s for s in first(A)}
        self.assertIn("a", got)
        self.assertNotIn("b", got)  # 신촌수제비는 「맛집」 질문에 지난주에도 나왔다
        self.assertNotIn("c", got)
        self.assertEqual([x["id"] for x in got["a"]["ais"]], ["naver-aitab", "chatgpt"])
        self.assertEqual(got["a"]["before_weeks"], 3)
        self.assertIn("점심에 붐비는", got["a"]["ais"][0]["quote"])

    def test_unlicensed_names_are_dropped(self):
        shops = bd.confirm(first(A), names.Book(ROWS), [])
        self.assertEqual(
            [(s["name"], s["open"], s["kind"], s["leaf_name"]) for s in shops],
            [("먼동", "1988-03-02", "식당", "한식당")],
        )

    def test_bakery_licence_makes_it_a_bakery(self):
        """「맛집」 질문에 나온 고려당은 제과점으로 허가받은 빵집이다. 같은 이름의 식당이 있으면 식당으로 본다."""
        a = {DIN: ans(DIN, "신촌 맛집 추천해 줘", {GPT: [("g", "고려당")]}, {"g": {GPT: 1}})}
        bakery = dict(업종="빵집", 키="고려당", 사업장명="고려당", 인허가일자="1959-10-23", 주소="서울특별시 서대문구 1")
        diner = {**bakery, "업종": "식당", "인허가일자": "2001-01-01"}
        kinds = lambda rows: [(s["kind"], s["leaf_name"], s["open"][:4]) for s in bd.confirm(first(a), names.Book(rows), [])]
        self.assertEqual(kinds([bakery]), [("빵집", "빵집", "1959")])
        self.assertEqual(kinds([bakery, diner]), [("식당", "식당", "2001")])

    def test_cafe_with_a_restaurant_licence_is_still_a_cafe(self):
        """카페도 일반음식점으로 허가받은 곳이 많다. 카페를 물은 답변에 나왔으면 카페, 제과점 허가면 빵집으로 적는다."""
        cafe = "places-cafes--seoul-seodaemun"
        a = {cafe: ans(cafe, "신촌 카페 추천해 줘", {GPT: [("m", "먼동"), ("g", "고려당")]}, {"m": {GPT: 1}, "g": {GPT: 1}})}
        rows = [*ROWS, dict(업종="빵집", 키="고려당", 사업장명="고려당", 인허가일자="1959-10-23", 주소="서울특별시 서대문구 1")]
        self.assertEqual({s["name"]: (s["kind"], s["leaf_name"]) for s in bd.confirm(first(a), names.Book(rows), [])}, {"먼동": ("카페", "카페"), "고려당": ("빵집", "빵집")})

    def test_each_ai_keeps_its_own_question(self):
        """챗GPT 는 「맛집」, 네이버 AI탭은 「한식 맛집」 답변에서 말했을 수 있다. AI 마다 어느 질문이었는지 따로 적는다."""
        a = {
            KOR: ans(KOR, "신촌 한식 맛집 추천해 줘", {TAB: [("a", "먼동")]}, {"a": {TAB: 1}}),
            DIN: ans(DIN, "신촌 맛집 추천해 줘", {GPT: [("a", "먼동")]}, {"a": {GPT: 1}}),
        }
        self.assertEqual({x["id"]: x["leaf"] for x in first(a)[0]["ais"]}, {"naver-aitab": "places-dining-korean", "chatgpt": "places-dining"})

    def test_answer_that_says_old_is_marked(self):
        """허가만 물려받고 이름을 바꾼 집이 있어, 답이 오래된 집이라고 말한 집만 「N년 만에」라고 쓴다."""
        a = {KOR: ans(KOR, "신촌 한식 맛집 추천해 줘", {GPT: [("a", "먼동"), ("d", "노포집")], TAB: [("d", "노포집")]}, {"a": {GPT: 1}, "d": {GPT: 1, TAB: 1}})}
        a[KOR]["responses"][1]["response_text"] = "- 노포집: 3대째 이어 온 국밥집입니다."
        self.assertEqual({s["name"]: s["aged"] for s in first(a)}, {"먼동": False, "노포집": True})

    def test_removed_shop_stays_removed(self):
        self.assertEqual(
            bd.confirm(first(A), names.Book(ROWS), [{"name": "먼동", "region": "seoul-seodaemun"}]), []
        )

    def test_hair_salon_never_matches_a_restaurant(self):
        slug = "services-beauty-hair--seoul-seodaemun"
        a = {slug: ans(slug, "신촌 미용실 추천해 줘", {GPT: [("m", "먼동")]}, {"m": {GPT: 1}})}
        self.assertEqual(bd.confirm(first(a), names.Book(ROWS), []), [])

    def test_same_shop_in_city_and_district_keeps_the_district(self):
        r = [
            dict(
                업종="식당",
                키="밀면집",
                사업장명="밀면집",
                인허가일자="1980-01-01",
                주소="부산광역시 부산진구 서면로 1",
            )
        ]
        both = {}
        for region in ("busan", "busan-seomyeon"):
            slug = f"places-dining-korean--{region}"
            both[slug] = ans(slug, "맛집", {GPT: [(region, "밀면집")]}, {region: {GPT: 1}})
        self.assertEqual([s["region"] for s in bd.confirm(first(both), names.Book(r), [])], ["busan-seomyeon"])


class Week(unittest.TestCase):
    def run_week(self, api, **k):
        d = Path(tempfile.mkdtemp())
        return d, bd.make(api, names.Book(ROWS), d / "data", d / "cache", **k)

    def test_whole_week(self):
        api = Fake(A)
        d, w = self.run_week(api)
        self.assertEqual((w["week"], w["questions"], len(w["shops"])), (WEEK, 2, 1))
        self.assertEqual(w["since"], {"식당": "2026-12-06"})
        self.assertEqual(
            w["regions"]["seoul-seodaemun"], {"name": "신촌", "full": "서울특별시 서대문구", "sido": "서울"}
        )
        self.assertEqual(
            json.loads((d / "data/weeks" / f"{WEEK}.json").read_text(encoding="utf-8"))["shops"][0]["name"], "먼동"
        )
        book = json.loads((d / "data/names" / WEEK / "seoul-seodaemun.json").read_text(encoding="utf-8"))["k"]["식당"]
        self.assertEqual(book["h"][names.short("고삼이")], 1 << bd.ORDER.index("naver-aitab"))
        self.assertEqual(book["n"], 4)
        self.assertNotIn("고삼이", json.dumps(book, ensure_ascii=False))  # 이름을 그대로 싣지 않는다

    def test_hundred_year_shops(self):
        """나라가 뽑은 백년가게: 이번 주 처음 불린 집에는 표시를 달고, 4주 동안 안 불린 집은 따로 모은다."""
        rows = [{**r, "주소": r["주소"].replace("서대문구", "마포구")} for r in ROWS]
        rows += [dict(업종="식당", 키="이화국수", 사업장명="이화국수", 인허가일자="1979-01-01", 주소="서울특별시 마포구 토정로 1")]
        listed = [("먼동", "서울 마포구 연세로 0"), ("이화국수", "서울 마포구 토정로 1"), ("고삼이", "부산 해운대구 1")]
        mapo = json.loads(json.dumps(A).replace("seoul-seodaemun", "seoul-mapo"))
        d = Path(tempfile.mkdtemp())
        w = bd.make(Fake(mapo, region="seoul-mapo"), names.Book(rows), d / "data", d / "cache", listed=listed)
        self.assertEqual([(s["name"], s["hundred"], s["aged"]) for s in w["shops"]], [("먼동", True, True)])
        self.assertEqual((w["hundred"]["all"], w["hundred"]["never"]), (2, 1))
        self.assertEqual([(s["name"], s["open"], s["now"]) for s in w["hundred"]["shops"]], [("이화국수", "1979-01-01", []), ("먼동", "1988-03-02", ["naver-aitab", "chatgpt"])])
        self.assertEqual(w["asks"]["places-dining-korean--seoul-mapo"], "신촌 한식 맛집 추천해 줘")

    def test_past_week_does_not_borrow_later_counts(self):
        """최근 4주 언급 수는 늘 지금 기준이다. 지난 주를 나중에 만들 때 쓰면 그 주에 알 수 없던 것이 섞인다."""
        late = {k: json.loads(json.dumps(v)) for k, v in A.items()}
        for a in late.values():
            a["cells_4w"]["to_week"] = "2027-01-03"
        d = Path(tempfile.mkdtemp())
        w = bd.make(Fake(late), names.Book(ROWS), d / "data", d / "cache", listed=[("먼동", "서울 서대문구 연세로 0")])
        self.assertNotIn("hundred", w)
        self.assertNotIn("most", w)

    def test_most_named_shops_and_answers_that_cite_genrank(self):
        """한 주 자료에는 네 주 동안 가장 많이 나온 집과, GenRank.com 을 출처로 단 답의 수가 함께 들어간다. 수는 data/echo.json 에 주마다 남는다."""
        a, d = json.loads(json.dumps(A)), Path(tempfile.mkdtemp())
        a[DIN]["responses"][0]["citations"] = [{"url": f"https://www.genrank.com/ko-kr/q/{DIN}"}]
        (d / "data").mkdir()
        (d / "data/open.json").write_text('{"식당": 40}', encoding="utf-8")
        (d / "data/echo.json").write_text(json.dumps({LAST: {"places-dining": {"chatgpt": [1, 0]}}, "2027-01-03": {}}), encoding="utf-8")
        w = bd.make(Fake(a), names.Book(ROWS), d / "data", d / "cache")
        self.assertEqual({k: w["most"][k] for k in ("asked", "names", "top", "full")}, dict(asked=8, names=4, top=4, full=0))
        self.assertEqual([(s["name"], s["hits"], s["missed"]) for s in w["most"]["shops"]], [("고삼이", 4, {"chatgpt": 4})])
        self.assertEqual(w["rare"], dict(open=40, named=4))
        self.assertEqual(w["echo"]["weeks"][LAST], {"places-dining": {"chatgpt": [1, 0]}})
        self.assertEqual(w["echo"]["weeks"][WEEK]["places-dining"], {"naver-aitab": [1, 0], "chatgpt": [1, 1]})
        self.assertNotIn("2027-01-03", w["echo"]["weeks"])      # 나중 주를 미리 알 수는 없다
        self.assertEqual(list(json.loads((d / "data/echo.json").read_text(encoding="utf-8"))), [LAST, WEEK, "2027-01-03"])

    def test_where_each_ai_reads(self):
        """답에 단 출처를 동네와 AI 마다 센다. 네이버 지도와 플레이스는 한 곳으로, 모르는 곳은 주소 그대로."""
        a = {KOR: ans(KOR, "신촌 한식 맛집 추천해 줘", {GPT: [("a", "먼동")], TAB: [("a", "먼동")]}, {})}
        link = lambda *urls: [{"url": u, "domain": "", "title": ""} for u in urls]
        a[KOR]["responses"][0]["citations"] = link("https://www.diningcode.com/a", "https://www.diningcode.com/b", "https://some.kr/x")
        a[KOR]["responses"][1]["citations"] = link("https://map.naver.com/1", "https://m.place.naver.com/1", "https://m.blog.naver.com/x")
        got = bd.reads(a)
        self.assertEqual(got["seoul-seodaemun"]["식당"], {"chatgpt": [3, [["다이닝코드", 2], ["some.kr", 1]]], "naver-aitab": [3, [["네이버 플레이스", 2], ["네이버 블로그", 1]]]})
        self.assertEqual(got["all"]["식당"]["chatgpt"], [3, [["다이닝코드", 2], ["some.kr", 1]]])

    def test_ledger_drops_names_seen_long_ago(self):
        """4주보다 더 전에 나온 이름도 장부에 있으면 처음이 아니다. 앞서 살펴본 주의 수는 장부가 센다."""
        for name, want in (("먼동", []), ("다른집", ["먼동"])):
            d = Path(tempfile.mkdtemp())
            (d / "data/known").mkdir(parents=True)
            kept = {"since": {"places-dining-korean": "2026-10-25"}, "names": {"2026-11-01": [names.short(name)]}}
            (d / "data/known/seoul-seodaemun.json").write_text(json.dumps(kept), encoding="utf-8")
            w = bd.make(Fake(A), names.Book(ROWS), d / "data", d / "cache")
            self.assertEqual([s["name"] for s in w["shops"]], want)
            self.assertTrue(all(s["before_weeks"] == 9 for s in w["shops"]))
            self.assertIn(names.short("먼동"), (d / "data/known/seoul-seodaemun.json").read_text(encoding="utf-8"))

    def test_only_this_weeks_answers_are_asked(self):
        """가게마다 이력을 따로 묻지 않는다. 질문 하나에 한 건, 회차와 지역 목록 두 건이고, 가장 많이 나온 집의 질문만 지난 세 주를 더 읽는다. 한 주라도 없으면 거기서 그만 묻는다."""
        api = Fake(A)
        self.run_week(api)
        self.assertEqual([p for p, _ in api.log], ["/runs", "/regions", "/questions/results", f"/questions/{KOR}/results"])
        self.assertEqual(api.log[3][1], {"week": "2026-12-06"})

    def test_question_measured_for_the_first_time_has_no_first_names(self):
        """그 주에 처음 잰 질문에서는 무엇이 처음인지 알 수 없다."""
        a = {KOR: ans(KOR, "신촌 한식 맛집 추천해 줘", {GPT: [("a", "먼동")]}, {"a": {GPT: 1}})}
        for c in a[KOR]["cells_4w"]["cells"]:
            c["trials"] = 1
        self.assertEqual(first(a), [])

    def test_quota_runs_out_then_continues(self):
        d = Path(tempfile.mkdtemp())
        api = Fake(A, left=3)
        w = bd.make(api, names.Book(ROWS), d / "data", d / "cache", chunk=1)
        self.assertEqual((w["questions"], w["asked"]), (1, 2))  # 회차 1, 지역 1, 질문 1 에서 몫이 끝난다
        self.assertNotIn("most", w)  # 일부만 받고 「전국에 한 곳도 없다」고 하지 않는다
        api = Fake(A, left=1000)
        w = bd.make(api, names.Book(ROWS), d / "data", d / "cache", chunk=1)
        self.assertEqual(w["questions"], 2)
        self.assertIn("most", w)
        self.assertEqual(sum(p == "/questions/results" for p, _ in api.log), 1)  # 받은 질문은 다시 부르지 않는다

    def test_finished_week_is_not_read_again(self):
        """다 받은 주는 보관함이 비어 있어도 회차와 지역 목록 두 건으로 끝낸다. redo 를 주면 다시 만든다."""
        d = Path(tempfile.mkdtemp())
        whole = bd.make(Fake(A), names.Book(ROWS), d / "data", d / "cache")
        for redo, want in ((False, ["/runs", "/regions"]), (True, ["/runs", "/regions", "/questions/results", f"/questions/{KOR}/results"])):
            api = Fake(A)
            w = bd.make(api, names.Book(ROWS), d / "data", Path(tempfile.mkdtemp()), redo=redo)
            self.assertEqual([p for p, _ in api.log], want)
            self.assertEqual((w["week"], w["shops"]), (whole["week"], whole["shops"]))

    def test_question_not_measured_that_week_is_asked_only_once(self):
        """지난 주를 받을 때 그 주에 재지 않은 질문은 없다는 답이 온다. 적어 두고 다시 묻지 않는다."""

        class Past(Fake):
            def get(self, path, **q):
                if path.endswith("/results") and path != "/questions/results":
                    self.log.append((path, q))
                    return {**self.a[KOR], "week_start": LAST} if KOR in path else None
                return super().get(path, **q)

        d, api = Path(tempfile.mkdtemp()), Past(A)
        for _ in range(2):
            got = bd.read(api, [KOR, DIN], LAST, WEEK, d)
            self.assertEqual(list(got), [KOR])
        self.assertEqual(len(api.log), 2)

    def test_older_wreaths_are_checked_again(self):
        d = Path(tempfile.mkdtemp())
        (d / "data/weeks").mkdir(parents=True)
        old = dict(
            slug="c", name="고삼이", region="seoul-seodaemun", ais=[dict(id="chatgpt"), dict(id="naver-aitab")]
        )
        gone = dict(slug="y", name="사라진집", region="seoul-seodaemun", ais=[dict(id="chatgpt")])
        top = dict(slug="a", name="먼동", region="seoul-seodaemun", ais=[dict(id="chatgpt")], hits=7)  # 가장 많이 나온 집에 세운 화환도 다시 본다
        (d / "data/weeks" / f"{LAST}.json").write_text(
            json.dumps({"week": LAST, "before_weeks": 3, "regions": {}, "shops": [old, gone], "most": {"shops": [top]}}), encoding="utf-8"
        )
        w = bd.make(Fake(A), names.Book(ROWS), d / "data", d / "cache")
        self.assertEqual(w["still"], {names.code("seoul-seodaemun", "c"): ["naver-aitab"], names.code("seoul-seodaemun", "a"): ["naver-aitab", "chatgpt"]})


class Main(unittest.TestCase):
    """매주 자동으로 도는 작업이 부르는 입구."""

    def run_main(self, api):
        root, said = Path(tempfile.mkdtemp()), io.StringIO()
        (root / "data").mkdir()
        with gzip.open(root / "data" / "book.tsv.gz", "wt", encoding="utf-8") as f:
            f.write("식당\t먼동\t1988-03-02\t서울특별시 서대문구 연세로 0\n")
        with contextlib.redirect_stdout(said):
            bd.main([], api=api, root=root)
        return root / "data", said.getvalue()

    def test_writes_the_week_and_says_how_many(self):
        data, said = self.run_main(Fake(A))
        self.assertTrue((data / "weeks" / f"{WEEK}.json").is_file())
        self.assertIn("질문 2/2개", said)

    def test_no_quota_left_keeps_the_old_data(self):
        """하루 몫이 바닥나 회차도 못 물은 날은 오류로 멈추지 않는다. 지난 자료를 그대로 두고 다음 날 다시 한다."""
        data, said = self.run_main(Fake(A, left=0))
        self.assertIn("몫이 모자랍니다", said)
        self.assertEqual([p.name for p in data.iterdir()], ["book.tsv.gz"])


class Small(unittest.TestCase):
    def test_small_key_reads_only_three_kinds_of_shop(self):
        """공모전이 끝나면 키 한도가 한 달 1,000건으로 돌아간다. 그때는 한식당, 식당, 카페만 받아도 한 달을 버틴다."""
        a = {
            f"{leaf}--seoul-seodaemun": ans(f"{leaf}--seoul-seodaemun", "질문", {GPT: []}, {})
            for leaf in places.LEAVES
        }
        big = Fake(a)
        big.month = 10000
        self.assertEqual(len(bd.questions(big)), len(places.LEAVES))
        small = Fake(a)
        small.month = 1000
        self.assertEqual(
            [bd.split(s)[0] for s in bd.questions(small)], ["places-dining-korean", "places-dining", "places-cafes"]
        )


class Places(unittest.TestCase):
    def test_75_regions(self):
        self.assertEqual(len(places.REGIONS), 75)
        self.assertEqual(" ".join(sorted(places.REGIONS[k]["name"] for k in places.SPOT)), "가산 건대 다산 동탄 둔산 목동 사당 산본 상무지구 서면 성수 송도 수유 신림 신촌 을지로 일산 청량리 평촌")
        self.assertEqual(places.full("gwangju"), "광주광역시")
        self.assertEqual(places.full("gwangju-sangmu"), "광주광역시 서구")
        self.assertEqual(places.full("mokpo"), "전라남도 목포시")
        self.assertEqual(places.full("gg-bundang"), "경기도 성남시 분당구")


if __name__ == "__main__":
    unittest.main()

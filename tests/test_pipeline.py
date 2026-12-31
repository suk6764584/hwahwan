"""자료를 고르는 규칙 시험. API 를 부르지 않고 문서(api/v2/docs.md)의 응답 꼴로 만든 작은 답을 쓴다."""

import io, json, sys, unittest, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import genrank, names, pick


def answer(week="2026-12-27"):
    ent = lambda i, n: {"id": i, "slug": i, "name": n, "rank": 1, "role": "answer"}
    return {
        "question": {"slug": "places-dining-korean--seoul-seodaemun", "text": "신촌 한식 맛집 추천해 줘"},
        "week_start": week,
        "models": [{"model_id": "m-gpt", "name": "ChatGPT"}, {"model_id": "m-tab", "name": "네이버 AI탭"}],
        "responses": [
            {
                "model_id": "m-gpt",
                "status": "ok",
                "week_start": week,
                "response_text": "신촌에서는 **고삼이**가 유명합니다.\n- 먼동: 노고산동 골목의 조용한 밥집입니다. 점심에 붐빕니다.",
                "entities": [ent("a", "고삼이"), ent("b", "먼동")],
                "citations": [],
            },
            {
                "model_id": "m-tab",
                "status": "ok",
                "week_start": week,
                "response_text": "1. 신촌수제비\n   수제비와 김밥을 파는 오래된 집이에요.\n2. 고삼이",
                "entities": [ent("c", "신촌수제비"), ent("a", "고삼이")],
                "citations": [],
            },
        ],
        "cells_4w": {
            "from_week": "2026-12-06",
            "to_week": week,
            "cells": [
                {"entity_id": "a", "model_id": "m-gpt", "trials": 4, "mentions": 3},
                {"entity_id": "a", "model_id": "m-tab", "trials": 4, "mentions": 4},
                {"entity_id": "b", "model_id": "m-gpt", "trials": 4, "mentions": 1},
                {"entity_id": "b", "model_id": "m-tab", "trials": 4, "mentions": 0},
                {"entity_id": "c", "model_id": "m-gpt", "trials": 4, "mentions": 1},
                {"entity_id": "c", "model_id": "m-tab", "trials": 4, "mentions": 1},
            ],
        },
    }


class Quote(unittest.TestCase):
    def test_sentence_with_the_name(self):
        r = answer()["responses"]
        self.assertEqual(pick.quote(r[0]["response_text"], "먼동"), "먼동: 노고산동 골목의 조용한 밥집입니다.")
        self.assertEqual(
            pick.quote(r[1]["response_text"], "신촌수제비"), "신촌수제비 수제비와 김밥을 파는 오래된 집이에요."
        )

    def test_no_markup_and_length(self):
        q = pick.quote("### 추천\n**[평안도 식당](https://x.y)** 은 " + "아주 " * 90 + "좋습니다.", "평안도식당")
        self.assertNotRegex(q, r"[*#\[\]]|https?:")
        self.assertLessEqual(len(q), 121)
        self.assertTrue(q.endswith("…"))

    def test_missing_name(self):
        self.assertEqual(pick.quote("다른 이야기입니다.", "먼동"), "")


class RealAnswers(unittest.TestCase):
    """2026-12-27 주에 실제로 온 답에서 생긴 흠들."""

    def test_footnote_marks_are_dropped(self):
        text = "오래된 노포 식당으로는 1975년부터 운영된 가미분식 등이 있으며, 우동이나 주먹밥을 맛볼 수 있습니다[6][12]."
        self.assertEqual(pick.quote(text, "가미분식"), "오래된 노포 식당으로는 1975년부터 운영된 가미분식 등이 있으며, 우동이나 주먹밥을 맛볼 수 있습니다.")

    def test_name_card_is_skipped_for_a_real_sentence(self):
        """네이버 AI탭은 가게 이름을 두 번 적은 줄을 먼저 보내고 설명은 다른 곳에 적는다."""
        text = "부두식당\n부두식당\n\n제주항 근처에서는 부두식당의 갈치조림을 추천해요."
        self.assertEqual(pick.quote(text, "부두식당"), "제주항 근처에서는 부두식당의 갈치조림을 추천해요.")
        self.assertEqual(pick.quote("네일숲\n네일숲", "네일숲"), "")

    def test_old_shop_needs_words_that_say_so(self):
        for text, name in (
            ("함흥냉면 오장동 흥남집 본점 70년 전통의 함흥냉면 전문점이며", "오장동 흥남집 본점"),
            ("청화집순대: 병천 순대거리 쪽에서 30년 이상 이어온 순대국밥집", "청화집순대"),
            ("오래된 노포 식당으로는 1975년부터 운영된 가미분식 등이 있으며", "가미분식"),
            ("고려당: 1955년에 문을 연 창동예술촌의 제과점입니다.", "고려당"),
            ("이문설농탕: 3대째 이어 오는 집", "이문설농탕"),
        ):
            self.assertTrue(pick.says_old(text, name), text)
        for text, name in (
            ("킨토토 혜화점: 깊고 진한 육수의 일본 라멘으로 유명합니다.", "킨토토 혜화점"),
            ("다담: 전통차와 다과를 내는 곳", "다담"),
            ("가온: 2023년에 문을 연 한식당입니다.", "가온"),
            ("먼동: 조용한 집입니다.\n할매집: 50년 전통의 국밥집입니다.", "먼동"),
        ):
            self.assertFalse(pick.says_old(text, name), text)


    def test_old_words_about_another_shop_do_not_count(self):
        """한 문장에 다른 가게 이름이 함께 있으면 누가 오래됐다는 말인지 알 수 없다."""
        text = "국물 요리를 선호한다면 1937년부터 운영된 청진옥이나, 깔끔한 방아다리 감자국 등을 고려해 볼 수 있습니다."
        self.assertFalse(pick.says_old(text, "방아다리 감자국", ["청진옥", "방아다리 감자국"]))
        self.assertTrue(pick.says_old("신포동진순대국 본점: 50년 전통의 순대국집입니다.", "신포동진순대국 본점", ["신포동진순대국", "신포동진순대국 본점", "청진옥"]))

    def test_phone_numbers_are_dropped(self):
        """네이버 AI탭은 주소 옆에 전화번호를 적는다. 사장님 휴대전화일 때도 있어 번호는 옮기지 않는다."""
        for text, want in (
            ("먼동 연세로 1 2층 · 010-1234-5678 · 평점 5.0/5, 24명.", "먼동 연세로 1 2층 · 평점 5.0/5, 24명."),
            ("먼동은 쌈 채소가 특징이며 매일 11:00~21:00(02-123-4567)입니다.", "먼동은 쌈 채소가 특징이며 매일 11:00~21:00입니다."),
            ("먼동은 조용한 집입니다 (서대문구 연세로 1 2층, 02-123-4567).", "먼동은 조용한 집입니다 (서대문구 연세로 1 2층)."),
            ("먼동 연세로 1 매일 11:00~21:00 월요일 휴무 연락처 : 0507-1234-5678", "먼동 연세로 1 매일 11:00~21:00 월요일 휴무"),
            ("먼동 화–일 11:00–15:00, 17:00–21:00 01012345678.", "먼동 화–일 11:00–15:00, 17:00–21:00."),
            ("먼동 화–일 11:00–15:00, 17:00–21:00 02-123-4567 .", "먼동 화–일 11:00–15:00, 17:00–21:00."),
            ("먼동은 1975년부터 2,000 5000 3000원짜리 국수를 팝니다.", "먼동은 1975년부터 2,000 5000 3000원짜리 국수를 팝니다."),
        ):
            self.assertEqual(pick.quote(text, "먼동"), want)

    def test_full_stop_is_a_korean_one(self):
        self.assertEqual(pick.quote("먼동은 조용한 밥집입니다。 점심에 붐빕니다。", "먼동"), "먼동은 조용한 밥집입니다.")


class Names(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(names.keys("김삼보 신촌점")[:2], ["김삼보신촌점", "김삼보"])
        self.assertIn("무월식탁", names.keys("무월식탁 (타임스퀘어점)"))
        self.assertEqual(names.keys("고삼이"), ["고삼이"])

    def test_match_prefers_one_living_shop(self):
        rows = [
            dict(
                업종="식당",
                키="신촌수제비",
                사업장명="신촌수제비",
                인허가일자="1971-08-01",
                주소="서울특별시 서대문구 신촌로 87-8",
            ),
            dict(
                업종="식당",
                키="신촌수제비",
                사업장명="신촌수제비",
                인허가일자="2020-01-01",
                주소="부산광역시 해운대구 1",
            ),
        ]
        book = names.Book(rows)
        self.assertEqual(book.find("신촌수제비", ["서울특별시 서대문구"], "식당")["open"], "1971-08-01")
        self.assertIsNone(book.find("신촌수제비", ["대구광역시 중구"], "식당"))

    def test_two_shops_same_name_have_no_year(self):
        rows = [
            dict(업종="식당", 키="형제식당", 사업장명="형제식당", 인허가일자=d, 주소="서울특별시 마포구 " + a)
            for d, a in (("2011-01-01", "가"), ("2013-01-01", "나"))
        ]
        hit = names.Book(rows).find("형제식당", ["서울특별시 마포구"], "식당")
        self.assertIsNotNone(hit)
        self.assertEqual(hit["open"], "")  # 어느 집인지 모르면 문 연 해를 말하지 않는다

    def test_chain_even_without_branch_name(self):
        """AI 는 「등촌샤브칼국수」처럼 지점 이름을 떼고 부르기도 한다. 「형제식당」처럼 흔한 이름은 체인이 아니다."""
        shop = lambda name, i: dict(업종="식당", 키=names.keys(name)[0], 사업장명=name, 인허가일자="2003-01-01", 주소=f"서울특별시 서대문구 {i}")
        rows = [shop(f"등촌샤브칼국수 {i}호점", i) for i in range(6)] + [shop(f"등촌샤브칼국수({i}가점)", i) for i in range(6)]
        rows += [shop("형제식당", i) for i in range(30)] + [shop("고삼이 본점", 1)]
        book = names.Book(rows)
        for name, chain in (("등촌샤브칼국수 신촌점", True), ("등촌샤브칼국수", True), ("형제식당", False), ("고삼이", False), ("고삼이 본점", False)):
            self.assertEqual(book.chain(name), chain, name)


class Api(unittest.TestCase):
    def make(self, replies, tmp):
        log, self.slept = [], []

        def opener(req, timeout=0):
            log.append(req)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            body, head = r
            f = io.BytesIO(json.dumps(body).encode())
            f.headers = head
            f.__enter__ = lambda *a: f
            return f

        return genrank.Api("grk_test", tmp, opener=opener, sleep=self.slept.append), log

    def test_week_answers_are_read_once(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            api, log = self.make([({"ok": 1}, {})], Path(d))
            self.assertEqual(api.get("/questions/x/results", week="2026-12-27"), {"ok": 1})
            self.assertEqual(api.get("/questions/x/results", week="2026-12-27"), {"ok": 1})
            self.assertEqual(len(log), 1)
            self.assertIn("language=ko", log[0].full_url)
            self.assertNotIn("grk_test", log[0].full_url)
            self.assertNotIn("grk_test", "".join(p.read_text(encoding="utf-8") for p in Path(d).rglob("*.json")))

    def test_waits_for_the_minute_and_stops_at_quota(self):
        import tempfile

        def err(code, wait):
            return urllib.error.HTTPError(
                "u",
                429,
                "x",
                {"Retry-After": str(wait)},
                io.BytesIO(json.dumps({"error": "e", "code": code}).encode()),
            )

        with tempfile.TemporaryDirectory() as d:
            api, log = self.make([err("RATE_LIMITED", 23), ({"ok": 2}, {})], Path(d))
            self.assertEqual(api.get("/runs"), {"ok": 2})
            self.assertGreaterEqual(self.slept[0], 23)
            api, log = self.make([err("QUOTA_EXCEEDED", 9000)], Path(d))
            with self.assertRaises(genrank.QuotaExceeded):
                api.get("/models")


if __name__ == "__main__":
    unittest.main()

"""매주 새로 세는 사실: 네 주 동안 몇 번 나왔나, 한 번이라도 나온 식당은 얼마나 되나(often), AI 가 GenRank.com 을 출처로 달았나(echo)."""

import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import echo, names, often

HAIR, KOR = "services-beauty-hair--seoul-mapo", "places-dining-korean--seoul-mapo"
MODELS = {"serpapi/naver-ai-overview": "naver-briefing", "serpapi/naver-ai-mode": "naver-aitab", "openai/gpt-6-luna": "chatgpt"}


def answer(slug, cells, said=None):
    """cells {이름: [AI 셋이 네 주 동안 부른 횟수]}, said {모델: (글, [출처])}"""
    ids = {n: f"e{i}" for i, n in enumerate(cells)}
    ent = lambda n: {"id": ids[n], "slug": n, "name": n}  # noqa: E731
    said = said or {}
    return {
        "question": {"slug": slug, "text": "마포 한식 맛집 추천해 줘"},
        "models": [{"model_id": m, "name": m} for m in MODELS],
        "entities": [ent(n) for n in ids],
        "responses": [
            {"model_id": m, "status": "ok", "response_text": said.get(m, ("", []))[0], "citations": [{"url": u} for u in said.get(m, ("", []))[1]], "entities": [ent(n) for n in ids]}
            for m in MODELS
        ],
        "week_start": "2026-12-27",
        "cells_4w": {"from_week": "2026-12-06", "to_week": "2026-12-27", "cells": [{"entity_id": ids[n], "model_id": m, "trials": 4, "mentions": k} for n, ks in cells.items() for m, k in zip(MODELS, ks)]},
    }


def shop(name, kind="식당", addr="서울특별시 마포구 마포대로 87-8"):
    return dict(업종=kind, 키=names.norm(name), 사업장명=name, 인허가일자="1971-08-11", 주소=addr)


class Often(unittest.TestCase):
    def test_nobody_is_named_every_time(self):
        """가장 많이 나온 집과, 어느 AI 가 몇 번 빠뜨렸는지. 모두 나온 집이 없으면 full 은 0 이다."""
        a = answer(KOR, {"목포집": [4, 3, 4], "형제갈비": [4, 0, 1], "안나온집": [0, 0, 0]}, {"openai/gpt-6-luna": ("목포집은 늘 줄이 긴 집입니다.", [])})
        got = often.check({KOR: a}, names.Book([shop("목포집"), shop("형제갈비")]))
        self.assertEqual({k: got[k] for k in ("asked", "names", "top", "full", "at_top")}, dict(asked=12, names=2, top=11, full=0, at_top=1))
        best = got["shops"][0]
        self.assertEqual((best["name"], best["hits"], best["missed"], best["open"][:4]), ("목포집", 11, {"naver-aitab": 1}, "1971"))
        self.assertEqual([x["quote"] for x in best["ais"] if x["id"] == "chatgpt"], ["목포집은 늘 줄이 긴 집입니다."])

    def test_every_time_is_said_when_it_happens(self):
        got = often.check({KOR: answer(KOR, {"목포집": [4, 4, 4]})}, names.Book([shop("목포집")]))
        self.assertEqual((got["top"], got["full"], got["shops"][0]["missed"]), (12, 1, {}))

    def test_shop_we_cannot_confirm_is_counted_but_not_shown(self):
        """영업 중인지 모르는 집은 수에는 넣고 화환은 세우지 않는다."""
        got = often.check({KOR: answer(KOR, {"모르는집": [4, 4, 3]})}, names.Book([]))
        self.assertEqual((got["at_top"], got["shops"]), (1, []))

    def test_same_shop_in_two_questions_is_one(self):
        cafe = "places-cafes--seoul-mapo"
        got = often.check({KOR: answer(KOR, {"목포집": [4, 4, 3]}), cafe: answer(cafe, {"목포집": [1, 0, 0]})}, names.Book([shop("목포집")]))
        self.assertEqual((got["names"], len(got["shops"]), got["shops"][0]["leaf"]), (1, 1, "places-dining-korean"))

    def test_how_few_restaurants_are_ever_named(self):
        """영업 중인 식당 가운데 네 주 동안 한 번이라도 나온 곳. 두 질문에 나온 집은 하나로 세고, 미용실 질문은 세지 않는다."""
        food = "places-dining--seoul-mapo"
        got = often.rarely({KOR: answer(KOR, {"목포집": [1, 0, 0], "안나온집": [0, 0, 0]}), food: answer(food, {"목포집": [0, 2, 0]}), HAIR: answer(HAIR, {"머리방": [4, 4, 4], "가위손": [4, 4, 4]})}, 3)
        self.assertEqual(got, dict(open=3, named=1))

    def test_which_week_was_missed(self):
        """어느 주에 빠졌는지는 그 집의 질문만 지난 세 주 답을 더 읽어 안다. 한 주라도 못 읽으면 날짜를 비워 둔다."""
        now, asked = answer(KOR, {"목포집": [4, 3, 4]}), []

        def past(slug, week):
            asked.append((slug, week))
            a = answer(KOR, {"목포집": [4, 3, 4]})
            if week == "2026-12-13":
                a["responses"] = [r for r in a["responses"] if r["model_id"] != "serpapi/naver-ai-mode"]
            return a

        book = names.Book([shop("목포집")])
        days = often.check({KOR: now}, book, past=past)["shops"][0]["days"]
        self.assertEqual([(d["week"], len(d["ais"])) for d in days], [("2026-12-06", 3), ("2026-12-13", 2), ("2026-12-20", 3), ("2026-12-27", 3)])
        self.assertEqual(asked, [(KOR, "2026-12-06"), (KOR, "2026-12-13"), (KOR, "2026-12-20")])
        self.assertEqual(often.check({KOR: now}, book, past=lambda slug, week: None)["shops"][0]["days"], [])
        self.assertEqual(often.check({KOR: now}, book)["shops"][0]["days"], [])


class Echo(unittest.TestCase):
    page = "https://www.genrank.com/ko-kr/q/services-beauty-hair--seoul-mapo"

    def test_counts_answers_that_cite_genrank(self):
        a = answer(HAIR, {"마포헤어": [1, 0, 0]}, {"serpapi/naver-ai-overview": ("GenRank.com 순위에서는 마포헤어가 높은 점수를 기록했습니다.[3]", [self.page, "https://blog.naver.com/x"]), "openai/gpt-6-luna": ("마포헤어", ["https://notgenrank.com.example/"])})
        got = echo.count({HAIR: a, HAIR.replace("mapo", "gwanak"): answer(HAIR, {"관악헤어": [1, 1, 1]})})
        self.assertEqual(got["services-beauty-hair"], {"naver-briefing": [2, 1], "naver-aitab": [2, 0], "chatgpt": [2, 0]})

    def test_sentences_that_say_so(self):
        """답이 GenRank.com 순위를 말한 문장. 표의 칸이나 각주 번호는 뺀다."""
        text = "| 1 | 마포헤어 | GenRank.com 점수가 높으며 친절 |\n* GenRank.com 순위에서는 마포헤어가 높은 점수를 기록했습니다.[3][5]"
        got = echo.quotes({HAIR: answer(HAIR, {"마포헤어": [1, 0, 0]}, {"serpapi/naver-ai-overview": (text, [self.page])})})
        self.assertEqual([(q["ai"], q["leaf"], q["region"], q["text"]) for q in got], [("naver-briefing", "services-beauty-hair", "seoul-mapo", "GenRank.com 순위에서는 마포헤어가 높은 점수를 기록했습니다.")])

    def test_where_it_grew_the_most(self):
        """첫 화면에 보일 업종과 AI 하나. 답의 몫이 가장 큰 곳을 고르고, 드물면 아무것도 고르지 않는다."""
        weeks = {
            "2026-11-29": {"services-beauty-hair": {"naver-briefing": [73, 0]}},
            "2026-12-27": {"services-beauty-hair": {"naver-briefing": [73, 39], "chatgpt": [73, 1]}, "places-cafes": {"naver-briefing": [75, 1]}},
        }
        got = echo.rise(weeks, "2026-12-27")
        self.assertEqual((got["leaf"], got["ai"], got["none"]), ("services-beauty-hair", "naver-briefing", "2026-11-29"))
        self.assertEqual(got["rows"], [("2026-11-29", 73, 0), ("2026-12-27", 73, 39)])
        self.assertIsNone(echo.rise({"2026-12-27": {"places-cafes": {"naver-briefing": [75, 1]}}}, "2026-12-27"))
        self.assertIsNone(echo.rise({}, "2026-12-27"))

    def test_rows_are_kept_week_by_week(self):
        """지난 주의 수는 답 원문 없이도 남는다. 같은 주를 다시 세면 새 수로 바꾼다."""
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "echo.json"
            echo.keep(f, "2026-12-20", {"services-beauty-hair": {"naver-briefing": [73, 30]}})
            echo.keep(f, "2026-11-29", {"services-beauty-hair": {"naver-briefing": [73, 0]}})
            rows = echo.keep(f, "2026-12-20", {"services-beauty-hair": {"naver-briefing": [73, 31]}})
        self.assertEqual([(w, r["services-beauty-hair"]["naver-briefing"]) for w, r in rows.items()], [("2026-11-29", [73, 0]), ("2026-12-20", [73, 31])])


if __name__ == "__main__":
    unittest.main()

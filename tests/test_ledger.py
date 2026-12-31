"""「처음」을 가리는 장부 시험. 한 번이라도 나온 이름은 다시 처음이 될 수 없다."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import ledger
import names

T, H, CAFE, KOR = "seoul-seodaemun", "places-dining--seoul-seodaemun", "places-cafes--seoul-seodaemun", "places-dining-korean--seoul-seodaemun"


def ans(week, called, cells=None, start="2026-12-06", end="2026-12-27", trials=4):
    """called 그 주에 부른 이름, cells {이름: 최근 4주 언급 수}. 언급 수의 기간은 늘 가장 최근 4주다."""
    cells = cells or {}
    ids = {n: "e" + names.short(n) for n in [*called, *cells]}
    return {
        "week_start": week,
        "entities": [{"id": i, "slug": n, "name": n} for n, i in ids.items()],
        "responses": [{"model_id": "openai/gpt-6-luna", "status": "ok", "entities": [{"id": ids[n], "slug": n, "name": n} for n in called]}],
        "cells_4w": {"from_week": start, "to_week": end, "cells": [{"entity_id": ids[n], "model_id": "openai/gpt-6-luna", "trials": trials, "mentions": m} for n, m in cells.items()]},
    }


class Ledger(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.book = ledger.Ledger(self.dir)

    def test_first_week_of_each_name(self):
        """12월 27일 답의 4주 언급 수에는 12월 20일 것도 들어 있다. 두 주의 답을 빼고도 남으면 그 전에 나온 이름이다."""
        self.book.learn({H: {
            "2026-12-20": ans("2026-12-20", ["먼동", "고삼이"], {"먼동": 2, "고삼이": 2, "신촌수제비": 1}),
            "2026-12-27": ans("2026-12-27", ["먼동", "신촌수제비"], {"먼동": 2, "고삼이": 2, "신촌수제비": 1}),
        }})
        at = lambda n: self.book.first_week(T, n)
        self.assertEqual((at("먼동"), at("고삼이"), at("신촌수제비"), at("처음듣는집")), ("2026-12-20", "2026-12-06", "2026-12-27", None))

    def test_branch_or_bracket_does_not_make_it_new(self):
        """지난주에 「고삼이」로 불린 집이 이번 주에 「고삼이 본점」으로 불려도 처음이 아니다."""
        self.book.learn({H: {"2026-12-20": ans("2026-12-20", ["고삼이"]), "2026-12-27": ans("2026-12-27", ["고삼이 본점", "먼동 (신촌)"], {"고삼이": 1, "고삼이 본점": 1, "먼동 (신촌)": 1})}})
        self.assertEqual(self.book.first_week(T, "고삼이 본점"), "2026-12-20")
        self.assertEqual(self.book.first_week(T, "먼동"), "2026-12-27")

    def test_seen_in_another_question_of_the_same_town(self):
        self.book.learn({H: {"2026-12-27": ans("2026-12-27", ["먼동"], {"먼동": 1})}, KOR: {"2026-12-20": ans("2026-12-20", ["먼동"])}})
        self.assertEqual(self.book.first_week(T, "먼동"), "2026-12-20")

    def test_later_weeks_never_move_a_first_week(self):
        """다음 주에 이어서 배워도 이미 적힌 주는 바뀌지 않는다. 4주 언급 수가 지난 주 것을 다시 말해도 같다."""
        self.book.learn({H: {"2026-12-27": ans("2026-12-27", ["먼동"], {"먼동": 1})}})
        self.book.save()
        again = ledger.Ledger(self.dir)
        again.learn({H: {"2027-01-03": ans("2027-01-03", ["먼동", "새집"], {"먼동": 2, "새집": 1}, "2026-12-13", "2027-01-03")}})
        self.assertEqual((again.first_week(T, "먼동"), again.first_week(T, "새집")), ("2026-12-27", "2027-01-03"))

    def test_how_many_weeks_we_looked_back(self):
        """맛집 질문은 12월 6일부터 쟀고, 카페 질문은 그 전 답까지 받아 두었다. 그 주에 재지 않은 질문은 null 로 온다."""
        self.book.learn({
            H: {"2026-12-27": ans("2026-12-27", ["먼동"], {"먼동": 1}), "2026-11-29": None},
            CAFE: {w: ans(w, ["미네르바"], {"미네르바": 1}) for w in ("2026-12-27", "2026-11-29", "2026-11-22")} | {"2026-11-08": ans("2026-11-08", [])},
        })
        self.assertEqual(self.book.weeks_before(H, "2026-12-27"), 3)
        self.assertEqual(self.book.weeks_before(H, "2026-12-20"), 2)
        self.assertEqual(self.book.weeks_before(CAFE, "2026-12-27"), 5)      # 11월 15일 답을 못 받아 11월 22일까지만 센다

    def test_no_names_in_the_file(self):
        self.book.learn({H: {"2026-12-27": ans("2026-12-27", ["먼동"], {"먼동": 1})}})
        self.book.save()
        text = (self.dir / f"{T}.json").read_text(encoding="utf-8")
        self.assertNotIn("먼동", text)
        self.assertEqual(json.loads(text), {"since": {"places-dining": "2026-12-06"}, "names": {"2026-12-27": [names.short("먼동")]}})


if __name__ == "__main__":
    unittest.main()

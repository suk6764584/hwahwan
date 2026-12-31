"""백년가게 명단과 AI 답을 맞대는 규칙. 모른다고 잘못 말하지 않는 쪽으로 엄하게 본다."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import hundred
import names

KOR, CAFE = "places-dining-korean--seoul-mapo", "places-cafes--seoul-mapo"
GPT, TAB = "openai/gpt-6-luna", "serpapi/naver-ai-mode"


def answer(called, cells):
    """called {모델: [이번 주 부른 이름]}, cells {이름: {모델: 4주 언급 수}}"""
    ids = {n: f"e{i}" for i, n in enumerate(dict.fromkeys([*sum(called.values(), []), *cells]))}
    ent = lambda n: {"id": ids[n], "slug": n, "name": n}
    return {
        "question": {"slug": KOR, "text": "마포 한식 맛집 추천해 줘"},
        "models": [{"model_id": GPT, "name": "GPT-6 Luna"}, {"model_id": TAB, "name": "Naver AI Tab"}],
        "entities": [ent(n) for n in ids],
        "responses": [{"model_id": m, "status": "ok", "entities": [ent(n) for n in ns]} for m, ns in called.items()],
        "cells_4w": {"cells": [{"entity_id": ids[n], "model_id": m, "trials": 4, "mentions": v} for n, by in cells.items() for m, v in by.items()]},
    }


def shop(name, kind="식당", day="1971-08-11", addr="서울특별시 마포구 마포대로 87-8"):
    return dict(업종=kind, 키=names.norm(name), 사업장명=name, 인허가일자=day, 주소=addr)


class Hundred(unittest.TestCase):
    def test_short_addresses_find_their_town(self):
        self.assertEqual(hundred.towns_of("서울 마포구 마포대로 87-8"), ["seoul-mapo"])
        self.assertEqual(hundred.towns_of("서울특별시 마포구 마포대로 87-8"), ["seoul-mapo"])
        self.assertEqual(hundred.towns_of("부산 해운대구 윗반송로 21"), ["busan-haeundae", "busan"])      # 좁은 동네가 먼저
        self.assertEqual(hundred.towns_of("전남 목포시 만호동 1"), ["mokpo"])
        self.assertEqual(hundred.towns_of("제주특별자치도 서귀포시 부두로 43"), ["jeju"])
        self.assertEqual(hundred.towns_of("경기도 양평군 옥천면 1"), [])

    def test_a_narrow_town_name_does_not_stand_for_the_whole_district(self):
        """「을지로 맛집」을 물었는데 서소문 가게가 안 나왔다고 AI 가 모른다고 할 수는 없다. 이름이 행정구역보다 좁은 동네는 뺀다."""
        self.assertEqual(hundred.towns_of("서울 중구 세종대로11길 26"), [])
        self.assertEqual(hundred.towns_of("광주 서구 상무대로 1"), ["gwangju"])      # 상무지구는 빼고 광주 전체 질문만
        self.assertEqual(hundred.towns_of("경기 고양시 덕양구 1"), [])

    def test_who_knows_each_shop(self):
        """부른 AI 를 이번 주와 최근 4주로 나눠 적고, 한 번도 안 나온 집을 센다."""
        names_ = ["마포수제비", "형제갈비", "대동관"]
        listed = [(n, f"서울 마포구 명물길 {i}") for i, n in enumerate(names_)]
        got = hundred.check({KOR: answer({GPT: ["형제갈비"], TAB: []}, {"형제갈비": {GPT: 1, TAB: 2}, "대동관 본점": {TAB: 1}, "다른집": {GPT: 0}})}, listed, names.Book([shop(n) for n in names_]))
        self.assertEqual((got["all"], got["never"], got["near"]), (3, 1, 0))
        self.assertEqual(got["looked"], {"seoul-mapo": 8})      # 질문 하나를 AI 2곳이 4주 동안 답했다
        sinchon = {KOR.replace("seoul-mapo", "seoul-seodaemun"): answer({GPT: ["형제갈비"]}, {"형제갈비": {GPT: 1}})}
        self.assertEqual(hundred.check(sinchon, listed, names.Book([]))["looked"], {})      # 판단하지 않는 동네의 답은 세지 않는다
        self.assertEqual({s["name"]: (s["now"], s["month"]) for s in got["shops"]}, {"마포수제비": ([], []), "형제갈비": (["chatgpt"], ["naver-aitab", "chatgpt"]), "대동관": ([], ["naver-aitab"])})
        self.assertEqual({k: got["shops"][0][k] for k in ("kind", "region", "towns", "open")}, {"kind": "식당", "region": "seoul-mapo", "towns": ["seoul-mapo"], "open": "1971-08-11"})

    def test_similar_name_is_neither_known_nor_unknown(self):
        """「만포면옥 본점」이 불렸다고 「새만포면옥」이 불린 것은 아니고, 안 불렸다고 말할 수도 없다."""
        got = hundred.check({KOR: answer({GPT: ["만포면옥 본점"]}, {})}, [("새만포면옥", "서울 마포구 명물길 1")], names.Book([shop("새만포면옥")]))
        self.assertEqual((got["all"], got["never"], got["near"], got["shops"]), (1, 0, 1, []))

    def test_company_words_are_not_part_of_the_name(self):
        for raw, name in (("주식회사 화월당", "화월당"), ("(주)첨지", "첨지"), ("송도갈매기주식회사", "송도갈매기"), ("㈜ 평안옥", "평안옥"), ("고려당", "고려당")):
            self.assertEqual(hundred.plain(raw), name)

    def test_shops_we_cannot_check_are_not_counted(self):
        """식당, 카페, 빵집이 아니거나 영업 중인지 확인되지 않은 집은 세지 않는다. 묻지 않은 동네도 뺀다."""
        listed = [("고려서점", "서울 마포구 명물길 9"), ("마포수제비", "서울 마포구 마포대로 87-8"), ("해운대집", "부산 해운대구 1")]
        book = names.Book([shop("마포수제비"), shop("해운대집", addr="부산광역시 해운대구 1")])
        got = hundred.check({KOR: answer({GPT: []}, {})}, listed, book)
        self.assertEqual((got["all"], [s["name"] for s in got["shops"]]), (1, ["마포수제비"]))


if __name__ == "__main__":
    unittest.main()

"""화면에 쓰는 말. AI 이름과 조사, 날짜, 리본 문구가 여기 있다."""

from __future__ import annotations

from datetime import date, timedelta

AI = {
    "naver-briefing": "네이버 AI 브리핑",
    "naver-aitab": "네이버 AI탭",
    "chatgpt": "챗GPT",
    "claude": "클로드",
    "google-overview": "구글 AI 개요",
    "gemini": "제미나이",
}
ENDS_IN_VOWEL = {"챗GPT", "클로드", "구글 AI 개요", "제미나이"}
FIRST = "축 AI 데뷔"
SAYS = ["돈 세다 잠드소서", "유명해져도 아는 척해요", "웨이팅 생기면 섭섭해요", "서비스는 계속 주세요", "소문은 제가 냈어요"]
LISTED = "유명해져도 아는 척해요"  # 추천에 이미 있는 단골집에 처음 골라 둘 문구
MINE_SAYS = ["AI야 여기도 있다", "나만 알고 싶은 집", "내 마음속 1등", "돈 세다 잠드소서", "번창하세요", "늘 고맙습니다"]


def day(week: str) -> str:
    return f"{int(week[5:7])}월 {int(week[8:10])}일"


def when(week: str) -> str:
    """「12월 27일 측정」. 줄 끝에서 꺾이지 않게 붙임 빈칸을 쓴다."""
    return f"{day(week)} 측정".replace(" ", "\u00a0")


def span(week: str) -> str:
    """최근 4주. 「12월 6일~27일 측정」."""
    end = date.fromisoformat(week)
    start = end - timedelta(weeks=3)
    last = f"{end.day}일" if start.month == end.month else f"{end.month}월 {end.day}일"
    return f"{start.month}월 {start.day}일~{last} 측정".replace(" ", "\u00a0")


def years(shop: dict, week: str) -> int | None:
    """영업 허가를 받은 지 몇 년째인지. 허가일을 모르면 None."""
    return int(week[:4]) - int(shop["open"][:4]) if shop.get("open") else None


def who(ids: list[str], tail: bool = True) -> str:
    """「네이버 AI탭과 챗GPT가」처럼 조사까지 붙인다. 셋이 넘으면 쉼표로만 잇는다."""
    found = [AI[a] for a in AI if a in ids]
    if len(found) == len(AI):
        return "AI 6개가 모두" if tail else "AI 6개 모두"
    last = found[-1]
    text = ", ".join(found)
    if len(found) == 2:
        text = f"{found[0]}{'와' if found[0] in ENDS_IN_VOWEL else '과'} {last}"
    return text + (("가" if last in ENDS_IN_VOWEL else "이") if tail else "")


def _closed(word: str) -> bool:
    """받침으로 끝나는 말인가."""
    return bool((ord(word[-1]) - 0xAC00) % 28)


def is_(word: str) -> str:
    """「장미예요」「수국이에요」."""
    return word + ("이에요" if _closed(word) else "예요")


def topic(word: str) -> str:
    """「장미는」「수국은」."""
    return word + ("은" if _closed(word) else "는")


def asked(shop: dict, week: str, town: str, topics: list[str]) -> str:
    """무엇을 물었을 때 누가 추천했는지 한 문장. topics 는 AI 들이 답한 질문의 주제(맛집, 카페 …)."""
    ids = [a["id"] for a in shop["ais"]]
    if all(a["leaf"] == shop["leaf"] for a in shop["ais"]):
        what = f"「{shop['q']}」라고"
    else:
        what = f"{town} " + ("".join(f"{t}{'과 ' if _closed(t) else '와 '}" for t in topics[:-1]) + topics[-1]) + ("을" if _closed(topics[-1]) else "를")
    return f"{day(week)}에 {what} 물었더니 {who(ids)} 추천했어요."


def ribbon_says(shop: dict, week: str) -> tuple[list[str], str]:
    """리본에 쓸 문구들과 처음에 골라 둘 것.

    「55년 만에 들킴」은 오래된 집이라는 뒷받침(aged)이 있을 때만 쓴다. 허가만 물려받고 이름을 바꾼 집이 있어서다."""
    age, own = years(shop, week), []
    if age is not None and age >= 10 and shop.get("aged"):
        own = [f"{age}년 만에 들킴"]
    elif age is not None and age <= 1:
        own = ["오픈하자마자 떴다"]
    if len(shop["ais"]) == len(AI):
        own.append("AI 6개 싹쓸이")
    return [FIRST, *own, *SAYS], (own or [FIRST])[0]


def star_says(shop: dict) -> tuple[list[str], str]:
    """백년가게 리본 문구. AI 추천에 나온 적이 없으면 「AI야 여기도 있다」부터."""
    says = MINE_SAYS if not shop["month"] else [LISTED, *MINE_SAYS[1:]]
    return says, says[0]


def counted_from(since: dict[str, str]) -> str:
    """「식당은 12월 6일부터, 카페·미용실은 10월 25일부터」. 처음인지를 언제부터 나온 이름과 비교했는지."""
    weeks: dict[str, list[str]] = {}
    for group, week in since.items():
        weeks.setdefault(week, []).append(group)
    return ", ".join(
        f"{'·'.join(weeks[week])}{'은' if _closed(weeks[week][-1]) else '는'} {day(week)}부터" for week in sorted(weeks, reverse=True)
    )


def soil(reads: dict, region: str, group: str = "식당", least: float = 0.08) -> list[dict]:
    """AI 마다 답변에 가장 많이 단 출처. 한둘만 남기고, 드문 것은 뺀다."""
    rows = []
    for ai in AI:
        total, places = reads.get(region, {}).get(group, {}).get(ai, (0, []))
        top = [dict(name=name, n=n, share=round(n * 100 / total)) for name, n in places[:2] if n >= max(2, total * least)]
        if top:
            rows.append(dict(id=ai, total=total, top=top))
    return rows

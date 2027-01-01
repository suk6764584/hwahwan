"""쪽마다 다른 주소, 제목, 설명, 공유 그림.

가게, 백년가게, 질문, 동네, 업종이 저마다 주소를 하나씩 갖고, 검색 결과와 카톡에 뜨는 제목과 설명과 그림도 그 쪽 것이다.
여기서 돌려준 값을 build.py 의 Site.write 가 templates/base.html 의 <title>, description, og:image 에 넣는다.
og 는 og.py 가 간판과 화환을 그린 공유 그림의 이름, where 는 같은 이름의 가게가 여러 동네에 있어 제목 뒤에만 붙이는 말이다.
"""

from __future__ import annotations


def shop(s: dict, code: str, town: dict, line: str, drawn: bool) -> dict:
    """/w/0a448707/ 「가미분식 사장님, 화환 왔습니다 (신촌 식당)」. drawn 은 공유 그림을 따로 그린 가게인지."""
    return dict(
        path=f"w/{code}/",
        title=f"{s['name']} 사장님, 화환 왔습니다",
        where=f"{town['name']} {s['leaf_name']}",
        desc=f"{line} 단골이 보낸 축하 화환이에요.",
        og=code if drawn else "home",
    )


def star(s: dict, code: str, town: dict, line: str) -> dict:
    """/b/3e7279ce/ 「깜상네, AI 추천에 없는 백년가게 (인천 식당)」"""
    found = f"AI {len(s['now'])}개가 추천한" if s["now"] else "이번 주 AI 추천에서 빠진" if s["month"] else "AI 추천에 없는"
    return dict(
        path=f"b/{code}/",
        title=f"{s['name']}, {found} 백년가게",
        where=f"{town['name']} {s['kind']}",
        desc=f"{line} {town['full']}에 있는 백년가게예요.",
        og=code,
    )


def question(slug: str, asked: str, new: list[dict], past: list[dict], when: str, og: str) -> dict:
    """/q/places-dining--seoul-seodaemun/ 「신촌 맛집 추천해 줘: 이번 주 새로 나온 가게 4곳」. past 는 이번 주에 새 가게가 없을 때 보여 줄 앞선 주의 가게."""
    names = ", ".join(s["name"] for s in (new or past)[:6])
    found = f"처음 나온 가게예요. {names}." if new else "새로 나온 가게는 없었어요." + (f" 앞서 처음 나온 가게: {names}." if past else "")
    return dict(
        path=f"q/{slug}/",
        title=f"{asked}: 이번 주 새로 나온 가게 " + (f"{len(new)}곳" if new else "없음"),
        desc=f"AI한테 「{asked}」라고 물었을 때 {when}에 {found}",
        og=og,
    )


def town(key: str, place: dict, new: list[dict], when: str, og: str) -> dict:
    """/r/seoul-seodaemun/ 「신촌에서 AI가 새로 추천한 가게 7곳」"""
    names = ", ".join(s["name"] for s in new[:5])
    return dict(
        path=f"r/{key}/",
        title=f"{place['name']}에서 AI가 새로 추천한 가게 {len(new)}곳",
        desc=f"{when}에 {place['full']} AI 추천에 처음 나온 가게예요. {names} 등 {len(new)}곳.",
        og=og,
    )


def kind(leaf: str, name: str, new: list[dict], when: str, og: str) -> dict:
    """/c/places-cafes/ 「이번 주 AI가 새로 추천한 카페와 빵집 221곳」"""
    names = ", ".join(s["name"] for s in new[:6])
    return dict(
        path=f"c/{leaf}/",
        title=f"이번 주 AI가 새로 추천한 {name} {len(new):,}곳",
        desc=f"전국 {name} {len(new):,}곳이 {when}에 처음 나왔어요. {names} 등.",
        og=og,
    )

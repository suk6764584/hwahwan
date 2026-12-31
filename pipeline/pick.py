"""AI 답 원문에서 가게 이름이 든 문장을 뽑고, 그 문장이 오래된 집이라고 말하는지 본다."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from functools import lru_cache

# 오래된 집이라고 말하는 말. 「전통차」나 「전통시장」, 「원조」만으로는 치지 않는다
OLD = re.compile(
    r"노포|\d대째|대를 이|오랜 (?:전통|역사)|오래된 (?:식당|집|가게|맛집|노포|국밥|냉면|빵집|제과)"
    r"|(?:[3-9]\d|1\d\d)\s*여?년\s*(?:넘|이상|째|전통|된|간|동안|가까이|이어|역사)|19\d\d년"
)

# 전화번호. 답변이 주소 옆에 적어 주는데 사장님 휴대전화일 때도 있다. 괄호에 번호만 있으면 괄호째 걷는다
_NUMBER = r"(?:(?:연락처|전화번호|전화|문의)\s*:?\s*)?(?<![\d,.-])(?:\+82[-. ]?\d{1,2}|0\d{1,3})[-. ]?\d{3,4}[-. ]?\d{4}(?!\d)"
PHONE = re.compile(rf"\(\s*{_NUMBER}\s*\)|[\s·,]*{_NUMBER}")


def _plain(s: str) -> str:
    """마크다운 표시, 주소, 각주 번호, 전화번호를 걷어 낸다."""
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"(?:\[\d{1,3}\])+", "", s)
    s = PHONE.sub("", re.sub(r"https?://\S+", "", s))
    s = re.sub(r"[*_`#>|]+", "", s).replace("。", ". ")
    s = re.sub(r"^\s*(?:[-•·]|\d{1,2}[.)])\s+", "", s)
    return re.sub(r"\s+(?=[.,]?(?:\s|$))", "", re.sub(r"\s+", " ", s)).strip()


def _squeeze(s: str) -> str:
    return re.sub(r"\s", "", s)


def _key(name: str) -> str:
    return _squeeze(re.sub(r"\(.*?\)", "", name))


@lru_cache(maxsize=64)
def _lines(text: str) -> list[tuple[str, str, str]]:
    """줄마다 (원래 글, 표시를 걷은 글, 빈칸까지 없앤 글). 이름마다 다시 하지 않게 답 하나에 한 번만 한다."""
    found = []
    for raw in text.replace("\r", "").split("\n"):
        line = _plain(raw)
        found.append((raw, line, _squeeze(line)))
    return found


def mentions(text: str, name: str) -> Iterator[str]:
    """이름이 든 문장들. 이름뿐인 제목 줄이면 바로 아래 설명을 붙이고, 끝내 이름뿐이면 건너뛴다."""
    want, lines = _key(name), _lines(text)
    says_more = lambda s: len(re.sub(r"[\W_]", "", _squeeze(s).replace(want, ""))) >= 6  # noqa: E731
    for i, (_, line, tight) in enumerate(lines):
        if not want or want not in tight:
            continue
        if not says_more(line):
            raw, below, tight_below = next((x for x in lines[i + 1 : i + 3] if x[0].strip()), ("", "", ""))
            if want in tight_below:  # 아랫줄에 이름이 또 있으면 그 줄에서 다시 본다
                continue
            if below and not re.match(r"\s{0,2}(?:#+|\d{1,2}[.)])\s", raw):
                line = f"{line} {below}"
        parts = re.split(r"(?<=[.!?])\s+", line)
        at = next((j for j, p in enumerate(parts) if want in _squeeze(p)), 0)
        found = parts[at]
        if not says_more(found) and at + 1 < len(parts):
            found = f"{found} {parts[at + 1]}"
        if says_more(found):
            yield found


def quote(text: str, name: str, most: int = 120) -> str:
    """이름이 든 첫 문장. 없거나 이름만 적었으면 빈 글."""
    found = next(mentions(text, name), "")
    return found if len(found) <= most else found[:most].rstrip() + "…"


def says_old(text: str, name: str, others: Iterable[str] = ()) -> bool:
    """답이 이 집을 오래된 집이라고 말하는가. 허가만 물려받고 이름이 바뀐 집을 거르는 데 쓴다.
    같은 문장에 others(함께 나온 다른 가게)가 있으면 누구 이야기인지 알 수 없어 치지 않는다."""
    mine = _key(name)
    rest = [k for o in others if (k := _key(o)) and k not in mine and mine not in k]
    return any(OLD.search(s) and not any(k in _squeeze(s) for k in rest) for s in mentions(text, name))

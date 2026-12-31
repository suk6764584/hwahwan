"""동네마다 지금까지 AI 답에 나온 이름의 장부. 어떤 이름이 「처음」인지는 이 장부로만 가린다.

data/known/<동네>.json = {"since": {업종: 처음 잰 주}, "names": {처음 나온 주: [이름의 짧은 표시, …]}}

- 이름은 되돌릴 수 없는 여덟 글자로만 적는다. 이름 목록을 다시 공개하지 않기 위해서다.
- 한번 적힌 주는 바뀌지 않는다. 그래서 매주 이번 주 답만 읽으면 되고, 지난 주 답을 다시 부르지 않는다.
- 「고삼이 본점」과 「고삼이 (신촌)」은 「고삼이」와 같은 집으로 본다. 처음이 아닌 집을 처음이라고 하지 않으려는 규칙이다.

쓰는 법: python pipeline/ledger.py   받아 둔 답(cache/<주>/) 전부로 장부를 처음부터 다시 만든다
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import names

HERE = Path(__file__).resolve().parents[1]


def before(week: str, n: int = 1) -> str:
    """n 주 앞의 일요일."""
    return (date.fromisoformat(week) - timedelta(weeks=n)).isoformat()


class Ledger:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.since: dict[str, dict[str, str]] = defaultdict(dict)
        self.seen: dict[str, dict[str, str]] = defaultdict(dict)
        for p in sorted(self.folder.glob("*.json")):
            kept = json.loads(p.read_text(encoding="utf-8"))
            self.since[p.stem] = kept["since"]
            self.seen[p.stem] = {mark: week for week, marks in kept["names"].items() for mark in marks}

    def first_week(self, region: str, name: str) -> str | None:
        """이 이름이 이 동네 답에 처음 나온 주. 나온 적이 없으면 None."""
        found = [w for k in names.keys(name) if (w := self.seen[region].get(names.short(k)))]
        return min(found, default=None)

    def weeks_before(self, slug: str, week: str) -> int:
        """그 주보다 앞서 살펴본 주의 수."""
        leaf, region = slug.rsplit("--", 1)
        start = self.since[region].get(leaf, week)
        return max(0, (date.fromisoformat(week) - date.fromisoformat(start)).days // 7)

    def learn(self, answers: dict[str, dict[str, dict | None]]) -> None:
        """answers = {질문 주소: {주: 답}}. 재지 않은 주의 답은 None 이다."""
        new: dict[tuple[str, str], str] = {}
        for slug, by_week in answers.items():
            leaf, region = slug.rsplit("--", 1)
            have = {w: a for w, a in by_week.items() if a}
            if not have:
                continue
            start, first = self._question(have)
            self.since[region][leaf] = min(start, self.since[region].get(leaf, start))
            for name, week in first:
                for k in names.keys(name):
                    spot = (region, names.short(k))
                    new[spot] = min(week, new.get(spot, week))
        for (region, mark), week in new.items():
            self.seen[region].setdefault(mark, week)

    @staticmethod
    def _question(have: dict[str, dict]) -> tuple[str, list[tuple[str, str]]]:
        """한 질문에서 (재기 시작한 주, [(이름, 처음 나온 주)])."""
        label: dict[str, str] = {}
        said: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for week, a in have.items():
            label.update({e["id"]: e["name"] for e in a.get("entities", [])})
            for r in a.get("responses", []):
                if r.get("status") == "ok" and r.get("week_start", week) == week:
                    for e in r.get("entities") or []:
                        label[e["id"]] = e["name"]
                        said[e["id"]][week] += 1
        newest = have[max(have)].get("cells_4w") or {}
        cells, end = newest.get("cells", []), newest.get("to_week") or max(have)
        opened = before(end, max((c["trials"] for c in cells), default=1) - 1)
        left: dict[str, int] = defaultdict(int)
        for c in cells:
            left[c["entity_id"]] += c["mentions"]
        first = []
        for i in left.keys() | said.keys():
            here = sum(n for w, n in said[i].items() if opened <= w <= end)
            if left[i] > here:  # 답을 받아 두지 않은 주에도 나왔다
                first.append((label.get(i, ""), min([opened, *said[i]])))
            elif said[i]:
                first.append((label[i], min(said[i])))
        start = opened
        while before(start) in have:
            start = before(start)
        return start, first

    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        for region in sorted(self.since):
            by_week = defaultdict(list)
            for mark, week in self.seen[region].items():
                by_week[week].append(mark)
            text = json.dumps(
                {"since": dict(sorted(self.since[region].items())), "names": {w: sorted(by_week[w]) for w in sorted(by_week)}},
                separators=(",", ":"),
            )
            (self.folder / f"{region}.json").write_text(text, encoding="utf-8")


def rebuild(cache: Path, folder: Path) -> Ledger:
    """받아 둔 답을 질문마다 모아 장부를 새로 만든다."""
    weeks = [p for p in sorted(Path(cache).iterdir()) if p.is_dir() and re.fullmatch(r"\d{4}-\d\d-\d\d", p.name)]
    book = Ledger(Path(folder) / "none")
    book.folder = Path(folder)
    slugs = sorted({f.stem for w in weeks for f in w.glob("*.json")}, key=lambda s: s.rsplit("--", 1)[::-1])
    town: dict[str, dict] = {}
    for i, slug in enumerate(slugs):
        town[slug] = {w.name: json.loads(f.read_text(encoding="utf-8")) for w in weeks if (f := w / f"{slug}.json").exists()}
        if i + 1 == len(slugs) or slugs[i + 1].rsplit("--", 1)[1] != slug.rsplit("--", 1)[1]:
            book.learn(town)  # 한 동네의 질문을 모두 모아 한 번에 적는다
            town = {}
    book.save()
    return book


if __name__ == "__main__":
    made = rebuild(HERE / "cache", HERE / "data" / "known")
    print(f"동네 {len(made.since)}곳, 이름 {sum(map(len, made.seen.values())):,}개")

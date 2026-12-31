"""한 주치 자료 만들기: GenRank.com 답 → 처음 불린 이름 → 인허가 확인 → data/weeks/<주>.json, data/names/<주>/<동네>.json

쓰는 법: GENRANK_API_KEY=… python pipeline/build_data.py [--week 2026-12-20] [--redo]
- 매주 갱신은 .github/workflows/weekly.yml 이 맡는다. cron "20 22 * * 0-5"(한국 시각 월~토 07:20)에 이 파일을 돌려
  새 측정이 끝났으면 받고, 쪽을 다시 만들어 배포한다. 새 측정이 없으면 아무것도 하지 않는다.
- 하루 몫이 모자라면 받은 데까지로 만들고 끝낸다. 다음 날 다시 돌리면 이어서 받는다(받은 답은 cache/ 에 있고 저장소에는 올리지 않는다).
- 질문을 다 받은 주는 다시 받지 않는다. 고르는 규칙을 고쳐서 다시 만들 때는 --redo 를 준다.
- 공개하는 자료에는 가게마다 필요한 것만 담는다. 답 전체나 이름 목록을 그대로 다시 싣지 않는다(GenRank.com 이용약관 3조).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import echo
import genrank
import hundred
import ledger
import names
import often
import pick
from ais import ORDER, ai_id, labels, place_of
from places import LEAVES, REGIONS, WIDE, full

here = Path(__file__).resolve().parents[1]


def split(slug: str) -> tuple[str, str]:
    leaf, region = slug.rsplit("--", 1)
    return leaf, region


# ---- 받기
def questions(api) -> list[str]:
    """쓰는 업종의 질문 주소. 한식당부터 업종 차례로 늘어놓아 몫이 모자라도 앞 업종은 전국이 다 찬다.
    한 달 1,000건짜리 보통 키면 앞의 세 업종만 묻는다(75곳 × 3 = 한 주 225건)."""
    use = list(LEAVES)[:3] if api.month and api.month <= 1000 else list(LEAVES)
    have = {
        (l["key"], r["slug"])
        for r in api.get("/regions")["regions"]
        if r["slug"] in REGIONS
        for l in r.get("leaves", [])
        if l.get("published") and l.get("weeks_measured", 2) >= 2
    }
    return [f"{leaf}--{region}" for leaf in use for region in REGIONS if (leaf, region) in have]


def read(api, slugs: list[str], week: str, latest: str, cache: Path, chunk: int = 50) -> dict:
    """그 주의 답. 이미 받은 것은 파일에서 읽는다."""
    box = cache / week
    box.mkdir(parents=True, exist_ok=True)
    kept = {s: json.loads(f.read_text(encoding="utf-8")) for s in slugs if (f := box / f"{s}.json").exists()}
    got, want = {s: a for s, a in kept.items() if a}, [s for s in slugs if s not in kept]

    def keep(slug: str, a: dict | None) -> None:
        a = a if a and a.get("week_start") == week else None  # 그 주에 재지 않은 질문은 null 로 적어 다시 묻지 않는다
        (box / f"{slug}.json").write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        if a:
            got[slug] = a

    try:
        if week == latest:  # 가장 최근 주는 쉰 질문까지 한 번에 받는다
            for i in range(0, len(want), chunk):
                for a in api.get("/questions/results", slugs=",".join(want[i : i + chunk])).get("results", []):
                    keep(a["question"]["slug"], a)
        else:
            for s in want:
                keep(s, api.get(f"/questions/{s}/results", week=week))
    except genrank.QuotaExceeded as e:
        print(f"질문 {len(got)}/{len(slugs)}개까지 받고 멈춤: {e}")
    return got


# ---- 고르기
def first(answers: dict, known: ledger.Ledger) -> list[dict]:
    """이번 주에 처음 나온 이름. 장부에 앞선 주가 적힌 이름과, 이번 주에 처음 잰 질문의 이름은 뺀다."""
    seen: dict[tuple, dict] = {}
    for slug, a in answers.items():
        leaf, region = split(slug)
        week, looked = a["week_start"], known.weeks_before(slug, a["week_start"])
        label = labels(a)
        total = len({c["entity_id"] for c in (a.get("cells_4w") or {}).get("cells", [])})
        now: dict[str, dict] = defaultdict(dict)
        aged = set()
        for r in a.get("responses", []) if looked else []:
            ai, text = label.get(r["model_id"]), r.get("response_text") or ""
            if r.get("status") != "ok" or r.get("week_start", week) != week or not ai:
                continue
            all_names = [e["name"] for e in r.get("entities") or []]
            for e in r.get("entities") or []:
                if known.first_week(region, e["name"]) == week:
                    now[e["id"]][ai] = dict(name=e["name"], slug=e["slug"], leaf=leaf, quote=pick.quote(text, e["name"]))
                    if pick.says_old(text, e["name"], all_names):
                        aged.add(e["id"])
        for i, by_ai in now.items():
            x = seen.setdefault((region, i), dict(before=0, asks=[], ais={}, aged=False))
            x["before"] = max(x["before"], looked)
            x["aged"] |= i in aged
            x["asks"].append((len(by_ai), -list(LEAVES).index(leaf), leaf, a["question"]["text"], total))
            for ai, v in by_ai.items():
                if ai not in x["ais"] or len(v["quote"]) > len(x["ais"][ai]["quote"]):
                    x["ais"][ai] = v
    out = []
    for (region, i), x in seen.items():
        _, _, leaf, text, total = max(x["asks"])
        any_ = next(iter(x["ais"].values()))
        out.append(
            dict(
                slug=any_["slug"],
                name=any_["name"],
                region=region,
                leaf=leaf,
                q=text,
                names=total,
                before_weeks=x["before"],
                aged=x["aged"],
                ais=[dict(id=k, leaf=x["ais"][k]["leaf"], quote=x["ais"][k]["quote"]) for k in ORDER if k in x["ais"]],
            )
        )
    return out


def confirm(found: list[dict], book: names.Book, removed: list[dict]) -> list[dict]:
    """인허가 자료에서 영업 중인 것을 확인한 집만 남긴다. 시 전체와 그 안의 동네에 함께 나오면 동네 쪽에 둔다."""
    off = {(r["region"], names.norm(r["name"])) for r in removed}
    out = {}
    for s in sorted(found, key=lambda s: (s["region"] in WIDE, s["region"], s["slug"])):
        leaf_name, kind, _ = LEAVES[s["leaf"]]
        hit = book.find(s["name"], REGIONS[s["region"]]["areas"], kind)
        if not hit or book.chain(s["name"]) or (s["region"], names.norm(s["name"])) in off:
            continue
        if leaf_name in ("카페", "식당"):  # 물어본 업종을 따르되 제과점으로 허가받은 곳은 빵집(고려당)
            kind = leaf_name = "빵집" if hit["kind"] == "빵집" else leaf_name
        same = (names.norm(hit["name"]), hit["open"], hit["addr"])
        out.setdefault(
            same if hit["addr"] else (s["region"], s["slug"]),
            {**s, "kind": kind, "leaf_name": leaf_name, "open": hit["open"], "addr": hit["addr"]},
        )
    return list(out.values())


def index(answers: dict) -> dict:
    """단골집 찾기에 쓰는 이름표. 동네와 묶음마다 이름의 짧은 표시와 부른 AI(여섯 자리)만 담는다."""
    out = defaultdict(lambda: defaultdict(lambda: dict(n=set(), h=defaultdict(int))))
    for slug, a in answers.items():
        leaf, region = split(slug)
        box = out[region][LEAVES[leaf][2]]
        label = labels(a)
        for r in a.get("responses", []):
            if r.get("status") == "ok" and label.get(r["model_id"]):
                for e in r.get("entities") or []:
                    box["n"].add(e["id"])
                    for k in names.keys(e["name"]):
                        box["h"][names.short(k)] |= 1 << ORDER.index(label[r["model_id"]])
    return {
        r: {g: dict(n=len(b["n"]), h=dict(sorted(b["h"].items()))) for g, b in gs.items()} for r, gs in out.items()
    }


def reads(answers: dict, top: int = 3) -> dict:
    """AI 마다 답에 단 출처가 어디였는지. {동네: {묶음: {AI: [출처 수, [[누리집, 수], …]]}}}, 전국은 all."""
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    for slug, a in answers.items():
        leaf, region = split(slug)
        ai = labels(a)
        for r in a.get("responses", []):
            if r.get("status") == "ok" and ai.get(r["model_id"]):
                found = Counter(p for c in r.get("citations") or [] if (p := place_of(c.get("url") or "")))
                for where in (region, "all"):
                    out[where][LEAVES[leaf][2]][ai[r["model_id"]]] += found
    return {
        r: {g: {k: [c.total(), [list(x) for x in c.most_common(top)]] for k, c in by.items() if c} for g, by in gs.items()}
        for r, gs in out.items()
    }


def again(answers: dict, older: list[dict]) -> dict:
    """앞서 화환을 세운 집을 이번 주에도 부른 AI."""
    now = defaultdict(set)
    for slug, a in answers.items():
        _, region = split(slug)
        label = labels(a)
        for r in a.get("responses", []):
            for e in (r.get("entities") or []) if r.get("status") == "ok" else []:
                now[(region, e["slug"])].add(label.get(r["model_id"]))
    out = {}
    for s in older:
        if ids := now.get((s["region"], s["slug"])):
            out[names.code(s["region"], s["slug"])] = [k for k in ORDER if k in ids]
    return out


def since(known: ledger.Ledger) -> dict[str, str]:
    """묶음(식당, 카페, 미용실, 네일샵)마다 언제부터 살펴봤는지. 동네마다 다르면 가장 늦은 주를 적는다."""
    out: dict[str, str] = {}
    for leaves in known.since.values():
        for leaf, week in leaves.items():
            group = LEAVES[leaf][2]
            out[group] = max(week, out.get(group, week))
    return out


# ---- 한 주
def make(
    api, book: names.Book, data: Path, cache: Path, week: str | None = None, chunk: int = 50, removed=(), listed=(), redo=False
) -> dict:
    done = sorted(
        r["week_start"]
        for r in api.get("/runs", scope="regional", weeks=8)["runs"]
        if r["status"] == "completed" and r.get("scope", "regional") == "regional"
    )
    latest = done[-1]
    week = week or latest
    slugs = questions(api)
    made = data / "weeks" / f"{week}.json"
    if made.exists() and not redo:
        kept = json.loads(made.read_text(encoding="utf-8"))
        if kept["questions"] >= len(slugs):
            return kept
    answers = read(api, slugs, week, latest, cache, chunk)
    older = [
        s
        for p in sorted((data / "weeks").glob("*.json"))
        if p.stem < week
        for s in often.standing(json.loads(p.read_text(encoding="utf-8")))
    ]
    known = ledger.Ledger(data / "known")
    known.learn({s: {week: a} for s, a in answers.items()})
    known.save()
    found = first(answers, known)
    shops, where = [], hundred.spots(listed)
    for s in sorted(confirm(found, book, removed), key=lambda s: s["open"] or "9999"):
        star = hundred.is_listed(s, where)
        shops.append({**s, "hundred": star, "aged": s["aged"] or star})
    table = index(answers)
    cited = echo.keep(data / "echo.json", week, echo.count(answers))
    out = dict(
        week=week,
        asked=len(slugs),
        questions=len(answers),
        names=sum(len(g["h"]) for r in table.values() for g in r.values()),
        new_names=len(found),
        regions={
            r: dict(name=REGIONS[r]["name"], full=full(r), sido=REGIONS[r]["sido"])
            for r in REGIONS
            if any(split(s)[1] == r for s in answers)
        },
        shops=shops,
        since=since(known),
        asks={s: a["question"]["text"] for s, a in answers.items()},
        reads=reads(answers),
        still=again(answers, older),
        echo=dict(weeks={w: rows for w, rows in cited.items() if w <= week}, quotes=echo.quotes(answers)[:6]),
    )
    if all((a.get("cells_4w") or {}).get("to_week") == week for a in answers.values()):  # 지난 주를 나중에 만들 때는 뺀다
        out["hundred"] = hundred.check(answers, listed, book)
        if len(answers) == len(slugs):  # 전국을 다 받은 주에만 「24번 다 나온 가게는 없다」고 말할 수 있다
            out["most"] = often.check(answers, book, past=lambda slug, w: read(api, [slug], w, latest, cache).get(slug))
            if (counted := data / "open.json").exists():
                out["rare"] = often.rarely(answers, json.loads(counted.read_text(encoding="utf-8"))["식당"])
    made.parent.mkdir(parents=True, exist_ok=True)
    made.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    (data / "names" / week).mkdir(parents=True, exist_ok=True)
    for r, k in table.items():
        (data / "names" / week / f"{r}.json").write_text(
            json.dumps(dict(week=week, k=k), ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
    return out


def main(args: list[str] | None = None, api=None, root: Path = here) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--week")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--book", default=str(root / "data" / "book.tsv.gz"))
    o = ap.parse_args(args)
    off = root / "data" / "removed.json"
    api = api or genrank.from_env(root / "cache" / "calls")
    try:
        w = make(
            api,
            names.Book.load(Path(o.book)),
            root / "data",
            root / "cache",
            o.week,
            removed=json.loads(off.read_text(encoding="utf-8")) if off.exists() else [],
            listed=hundred.load(),
            redo=o.redo,
        )
    except genrank.QuotaExceeded as e:  # 회차를 묻기도 전에 몫이 없는 날. 지난 자료를 그대로 두고 다음 날 다시 한다
        print(f"새로 받지 못했습니다: {e}")
        return
    star, most = w.get("hundred", dict(all=0, never=0)), w.get("most", dict(asked=0, top=0, full=0))
    print(
        f"{w['week']} 주: 질문 {w['questions']}/{w['asked']}개, 처음 나온 이름 {w['new_names']}개, 영업을 확인한 집 {len(w['shops'])}곳, 앞선 화환 가운데 다시 불린 집 {len(w['still'])}곳, 백년가게 {star['all']}곳 가운데 안 불린 집 {star['never']}곳, 네 주 동안 {most['asked']}번 물어 가장 많이 나온 횟수 {most['top']}번(빠짐없이 나온 집 {most['full']}곳), API {api.calls}번"
    )


if __name__ == "__main__":
    main()

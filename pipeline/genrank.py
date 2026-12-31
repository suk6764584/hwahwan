"""GenRank.com API v2 읽기. 키는 환경 변수 GENRANK_API_KEY 에서만 받고 파일이나 화면에 적지 않는다.

- 측정 주를 정해 받은 답은 바뀌지 않으므로 한 번 받으면 저장해 두고 다시 부르지 않는다.
- 분당 한도에 닿으면 서버가 말한 만큼 기다리고, 하루나 한 달 몫을 다 쓰면 멈춘다(받은 것까지로 이어서 만든다).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"


class QuotaExceeded(RuntimeError):
    """오늘이나 이번 달 몫을 다 씀."""


class Api:
    def __init__(self, key: str, cache: Path, opener=urllib.request.urlopen, sleep=time.sleep):
        if not key.startswith("grk_"):
            raise SystemExit(
                "GENRANK_API_KEY 가 없습니다. https://www.genrank.com/api-key 에서 받아 환경 변수에 넣어 주세요."
            )
        self._key, self.cache, self._open, self._sleep, self.calls, self.month = (
            key,
            Path(cache),
            opener,
            sleep,
            0,
            None,
        )
        self.cache.mkdir(parents=True, exist_ok=True)

    def get(self, path: str, keep: str = "", **query):
        """keep 을 주면 그 이름표로 저장해 두고 다시 부르지 않는다(서버에는 보내지 않음). week 를 준 물음은 늘 저장한다."""
        query.setdefault("language", "ko")
        address = f"{BASE}{urllib.parse.quote(path)}?{urllib.parse.urlencode(sorted(query.items()))}"
        kept = (
            self.cache / (hashlib.sha1((address + keep).encode()).hexdigest() + ".json")
            if keep or "week" in query
            else None
        )
        if kept and kept.exists():
            return json.loads(kept.read_text(encoding="utf-8"))
        for turn in range(5):
            req = urllib.request.Request(
                address,
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Accept": "application/json",
                    "User-Agent": "hwahwan/1.0",
                },
            )
            try:
                with self._open(req, timeout=40) as r:
                    body, head = r.read(), r.headers
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                wait, code = self._refused(e)
                if code == "QUOTA_EXCEEDED":
                    raise QuotaExceeded(f"오늘 몫을 다 썼습니다. {wait // 60}분 뒤에 다시 됩니다.") from None
                if e.code != 429 and e.code < 500:
                    raise RuntimeError(f"{path}: {e.code} {code}") from None
                self._sleep(wait + 1 if e.code == 429 else 3 * (turn + 1))
                continue
            except urllib.error.URLError:
                self._sleep(3 * (turn + 1))
                continue
            self.calls += 1
            self.month = int(head.get("X-Quota-Month-Limit") or self.month or 0) or None  # 이 키의 한 달 몫
            try:
                data = json.loads(body)
            except ValueError:
                raise RuntimeError(f"{path}: JSON 이 아닌 답이 왔습니다.") from None
            if kept:
                kept.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            if str(head.get("X-RateLimit-Remaining", "")) == "0":
                self._sleep(max(1.0, min(61.0, float(head.get("X-RateLimit-Reset", 0) or 0) - time.time() + 1)))
            return data
        raise RuntimeError(f"{path}: 다섯 번 시도했지만 답이 없습니다.")

    @staticmethod
    def _refused(e) -> tuple[int, str]:
        wait = int(e.headers.get("Retry-After") or 20) if e.headers else 20
        try:
            return wait, json.loads(e.read() or b"{}").get("code", "")
        except ValueError:
            return wait, ""


def from_env(cache: Path) -> Api:
    return Api(os.environ.get("GENRANK_API_KEY", "").strip(), cache)

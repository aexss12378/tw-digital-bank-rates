from __future__ import annotations

import json
import re
from dataclasses import dataclass

import httpx

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


CHINESE = re.compile(r"[\u4e00-\u9fff]")


def chinese_strings(data: object) -> list[str]:
    """依原本順序取出含中文的字串，重複的只留一次；字串本身是 JSON 時再往裡面找。"""
    found: dict[str, None] = {}

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str):
            if value.lstrip().startswith(("{", "[")):
                try:
                    walk(json.loads(value))
                    return
                except json.JSONDecodeError:
                    pass
            if CHINESE.search(value):
                found.setdefault(value)

    walk(data)
    return list(found)


@dataclass(slots=True)
class FetchResult:
    url: str
    status_code: int
    text: str


class HttpFetcher:
    def __init__(self, timeout_seconds: float = 20.0) -> None:
        self._client = httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": DEFAULT_USER_AGENT},
        )

    def fetch_text(self, url: str) -> FetchResult:
        response = self._client.get(url)
        response.raise_for_status()
        return FetchResult(url=url, status_code=response.status_code, text=response.text)

    def fetch_json_text(self, url: str) -> FetchResult:
        """把 JSON 資料裡的中文內容整理成簡單的 HTML，後面的步驟就不必分兩種格式。"""
        response = self._client.get(url)
        response.raise_for_status()
        body = "\n".join(f"<div>{part}</div>" for part in chinese_strings(response.json()))
        return FetchResult(url=url, status_code=response.status_code, text=body)

    def fetch_rakuten_accessibility_twd_rateboard(self) -> FetchResult:
        """
        Rakuten accessibility site uses a hidden token and POST form navigation:
        /IRTQU0001/010 (entry) -> POST token -> /IRTQU0001/020 (TWD deposit rates)
        """
        entry_url = "https://accessibility.rakuten-bank.com.tw/IRTQU0001/010"
        table_url = "https://accessibility.rakuten-bank.com.tw/IRTQU0001/020"

        entry = self._client.get(entry_url)
        entry.raise_for_status()
        token_match = re.search(r'name="token"\s+type="hidden"\s+value="(\d+)"', entry.text)
        if not token_match:
            raise ValueError("Rakuten accessibility token not found on entry page")
        token = token_match.group(1)

        table = self._client.post(table_url, data={"token": token})
        table.raise_for_status()
        if "存款利率" not in table.text:
            raise ValueError("Rakuten accessibility deposit rate table not returned")
        return FetchResult(url=table_url, status_code=table.status_code, text=table.text)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpFetcher:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

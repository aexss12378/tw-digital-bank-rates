from __future__ import annotations

import csv
import html
import io
import json
import re
from dataclasses import dataclass

import httpx
from pypdf import PdfReader

# 誠實標明是自動程式，不假裝成瀏覽器；網站不接受就不讀。
DEFAULT_USER_AGENT = "rates-reader/1.0 (automated; public pages only)"


# 中央銀行「金融機構牌告存放款利率」：https://data.gov.tw/dataset/9464
POSTED_RATES_URL = "https://www.cbc.gov.tw/public/data/OpenData/Rate.csv"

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


def text_to_html(text: str) -> str:
    """把純文字包成簡單的 HTML，後面的步驟就不必分兩種格式。"""
    return "\n".join(f"<div>{html.escape(line)}</div>" for line in text.splitlines())


def find_posted_rate(csv_text: str, bank: str, kind: str) -> float:
    """找出一般額度的機動利率；中央銀行的「00930」代表 0.930%。"""
    for row in csv.reader(io.StringIO(csv_text)):
        if len(row) < 14 or row[2].strip() != bank or row[8] != "00000":
            continue
        savings = kind == "活期儲蓄存款" and row[3] == "20"
        one_year = kind == "定期儲蓄存款一年期" and row[3] == "40" and row[5] == "00360"
        if savings or one_year:
            return int(row[13]) / 1000
    raise ValueError(f"中央銀行的資料裡找不到{bank}的{kind}利率")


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
        self._posted_rates: str | None = None

    def fetch_text(self, url: str) -> FetchResult:
        response = self._client.get(url)
        response.raise_for_status()
        return FetchResult(url=url, status_code=response.status_code, text=response.text)

    def fetch_pdf_text(self, url: str) -> FetchResult:
        response = self._client.get(url)
        response.raise_for_status()
        pages = PdfReader(io.BytesIO(response.content)).pages
        text = "\n".join(page.extract_text() for page in pages)
        return FetchResult(url=url, status_code=response.status_code, text=text_to_html(text))

    def posted_rate_text(self, bank: str, kind: str) -> str:
        if self._posted_rates is None:
            response = self._client.get(POSTED_RATES_URL)
            response.raise_for_status()
            self._posted_rates = response.content.decode("utf-8-sig")
        rate = find_posted_rate(self._posted_rates, bank, kind)
        # 不寫資料日期：利率沒變時，網頁文字就不變，不用重讀。
        return f"中央銀行公布的牌告利率：{bank}{kind}一般機動利率 {rate:.3f}%"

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

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.commands._common import load_settings_and_enabled_banks
from app.config import SUPPORTED_SOURCE_TYPES, SourceConfig
from app.fetchers.browser_fetcher import BrowserUnavailable, read_page_text
from app.fetchers.http_fetcher import FetchResult, HttpFetcher, text_to_html
from app.models import utcnow
from app.paths import (
    DEFAULT_BROWSER_DIR,
    browser_text_path,
    source_error_path,
    source_html_path,
)

BLOCKED_HINTS = (
    "incapsula incident id",
    "request unsuccessful",
    "access denied",
    "forbidden",
    "captcha",
    "官網正在升級維護中",
)


# 用瀏覽器存下來的文字，超過這個時間就要重新打開網頁，才不會一直用舊資料。
BROWSER_TEXT_MAX_AGE_SECONDS = 24 * 60 * 60


class NeedsBrowser(Exception):
    """要用瀏覽器打開網頁，並把文字存下來。"""


def read_browser_text(path: Path, url: str) -> FetchResult:
    if not path.exists():
        raise NeedsBrowser("還沒有用瀏覽器存下網頁文字")
    if time.time() - path.stat().st_mtime > BROWSER_TEXT_MAX_AGE_SECONDS:
        raise NeedsBrowser("存下來的網頁文字超過一天，要重新打開網頁")
    text = path.read_text(encoding="utf-8")
    return FetchResult(url=url, status_code=200, text=text_to_html(text))


def open_in_browser(path: Path, source: SourceConfig) -> FetchResult:
    """一天內存過就用存下來的；不然自己開 Chrome 讀，開不了才請 agent 幫忙。"""
    try:
        return read_browser_text(path, source.url)
    except NeedsBrowser as needed:
        try:
            text = read_page_text(source.url, source.must_contain)
        except BrowserUnavailable:
            raise needed from None
        except Exception as exc:  # noqa: BLE001
            raise NeedsBrowser(f"程式用瀏覽器打不開：{str(exc).splitlines()[0]}") from exc
        path.write_text(text, encoding="utf-8")
        return read_browser_text(path, source.url)


def fetch_source(fetcher: HttpFetcher, source: SourceConfig, browser_path: Path) -> FetchResult:
    if source.type == "browser":
        result = open_in_browser(browser_path, source)
    elif source.parser_id == "rakuten_accessibility_twd_rateboard":
        result = fetcher.fetch_rakuten_accessibility_twd_rateboard()
    elif source.type == "json":
        result = fetcher.fetch_json_text(source.url)
    elif source.type == "pdf":
        result = fetcher.fetch_pdf_text(source.url)
    else:
        result = fetcher.fetch_text(source.url)
    if source.posted_rate:
        line = fetcher.posted_rate_text(source.posted_rate.bank, source.posted_rate.kind)
        result.text += f"\n<div>{line}</div>"
    return result


def is_blocked_text(text: str) -> bool:
    haystack = text.lower()
    return any(hint in haystack for hint in BLOCKED_HINTS)


def classify_error_message(message: str) -> str:
    lower = message.lower()
    if "403" in lower or "forbidden" in lower or "incapsula" in lower:
        return "blocked"
    return "error"


def write_source_error(
    *,
    raw_dir: Path,
    bank_id: str,
    idx: int,
    url: str,
    classification: str,
    message: str,
) -> Path:
    path = source_error_path(raw_dir, bank_id, idx)
    payload = {
        "bank_id": bank_id,
        "source_index": idx,
        "url": url,
        "classification": classification,
        "message": message,
        "detected_at": utcnow().isoformat(),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def cmd_fetch(args: argparse.Namespace) -> int:
    _, banks = load_settings_and_enabled_banks(args)
    raw_dir = Path(args.raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    browser_dir = Path(getattr(args, "browser_dir", DEFAULT_BROWSER_DIR))
    browser_dir.mkdir(parents=True, exist_ok=True)
    fetched = 0
    skipped = 0
    blocked = 0

    if not banks:
        print("No enabled banks found in config/banks.yaml")
        return 0

    with HttpFetcher(timeout_seconds=args.timeout) as fetcher:
        for bank in banks:
            for idx, source in enumerate(bank.sources):
                if source.type not in SUPPORTED_SOURCE_TYPES:
                    print(f"[skip] {bank.bank_id} source[{idx}] type={source.type} not supported")
                    skipped += 1
                    continue
                if not source.url:
                    print(f"[skip] {bank.bank_id} source[{idx}] missing url")
                    skipped += 1
                    continue
                html_path = source_html_path(raw_dir, bank.bank_id, idx)
                error_path = source_error_path(raw_dir, bank.bank_id, idx)
                try:
                    browser_path = browser_text_path(browser_dir, bank.bank_id, idx)
                    result = fetch_source(fetcher, source, browser_path)
                    # 有預期的字就是正常網頁；一般網頁的程式碼裡也可能出現 forbidden 之類的字。
                    expected = bool(source.must_contain) and source.must_contain in result.text
                    blocked_page = not expected and is_blocked_text(result.text)
                    if source.must_contain and not expected and not blocked_page:
                        raise ValueError(f"網頁沒有「{source.must_contain}」，網址可能已經換了內容")
                except NeedsBrowser as exc:
                    write_source_error(
                        raw_dir=raw_dir,
                        bank_id=bank.bank_id,
                        idx=idx,
                        url=source.url,
                        classification="needs_browser",
                        message=str(exc),
                    )
                    skipped += 1
                    continue
                except Exception as exc:  # noqa: BLE001
                    classification = classify_error_message(str(exc))
                    write_source_error(
                        raw_dir=raw_dir,
                        bank_id=bank.bank_id,
                        idx=idx,
                        url=source.url,
                        classification=classification,
                        message=str(exc),
                    )
                    if classification == "blocked":
                        blocked += 1
                        print(f"[blocked] {bank.bank_id} source[{idx}] {source.url}: {exc}")
                    else:
                        print(f"[error] {bank.bank_id} source[{idx}] {source.url}: {exc}")
                    skipped += 1
                    continue

                html_path.write_text(result.text, encoding="utf-8")
                if blocked_page:
                    write_source_error(
                        raw_dir=raw_dir,
                        bank_id=bank.bank_id,
                        idx=idx,
                        url=source.url,
                        classification="blocked",
                        message="Blocked/interstitial page detected from HTML content",
                    )
                    blocked += 1
                    print(f"[blocked] {bank.bank_id} source[{idx}] -> {html_path}")
                    skipped += 1
                    continue

                if error_path.exists():
                    error_path.unlink()
                fetched += 1
                print(f"[ok] {bank.bank_id} source[{idx}] -> {html_path}")

    print(f"fetch completed: fetched={fetched} blocked={blocked} skipped={skipped}")
    return 0

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.commands._common import load_settings_and_enabled_banks
from app.config import SUPPORTED_SOURCE_TYPES
from app.fetchers.http_fetcher import HttpFetcher
from app.models import utcnow
from app.paths import source_error_path, source_html_path

BLOCKED_HINTS = (
    "incapsula incident id",
    "request unsuccessful",
    "access denied",
    "forbidden",
    "captcha",
    "官網正在升級維護中",
)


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
                    if source.parser_id == "rakuten_accessibility_twd_rateboard":
                        result = fetcher.fetch_rakuten_accessibility_twd_rateboard()
                    elif source.type == "json":
                        result = fetcher.fetch_json_text(source.url)
                    else:
                        result = fetcher.fetch_text(source.url)
                    # 有預期的字就是正常網頁；一般網頁的程式碼裡也可能出現 forbidden 之類的字。
                    expected = bool(source.must_contain) and source.must_contain in result.text
                    blocked_page = not expected and is_blocked_text(result.text)
                    if source.must_contain and not expected and not blocked_page:
                        raise ValueError(f"網頁沒有「{source.must_contain}」，網址可能已經換了內容")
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

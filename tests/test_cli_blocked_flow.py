import argparse
import json
from pathlib import Path

import pytest

from app.commands.extract import cmd_extract
from app.commands.fetch import classify_error_message, cmd_fetch, is_blocked_text
from app.fetchers.http_fetcher import DEFAULT_USER_AGENT, FetchResult, HttpFetcher


def test_blocked_helpers_detect_common_cases() -> None:
    assert classify_error_message("HTTP 403 Forbidden") == "blocked"
    assert classify_error_message("Incapsula incident id: 123") == "blocked"
    assert classify_error_message("connection timeout") == "error"
    assert is_blocked_text("<html>Request unsuccessful. Incapsula incident id</html>")


def test_extract_creates_manual_required_when_source_is_blocked(tmp_path: Path) -> None:
    banks_path = tmp_path / "banks.yaml"
    settings_path = tmp_path / "settings.yaml"
    raw_dir = tmp_path / "raw"
    export_dir = tmp_path / "exports"
    raw_dir.mkdir(parents=True)
    export_dir.mkdir(parents=True)

    settings_path.write_text("{}", encoding="utf-8")
    banks_path.write_text(
        """
banks:
  - bank_id: rakuten
    display_name: 樂天國際銀行
    account_name: Rakuten Bank 數位帳戶
    enabled: true
    sources:
      - url: "https://www.rakuten-bank.com.tw/"
        type: html
        official: true
        priority: 1
        parser_id: rakuten_main_home
""".strip(),
        encoding="utf-8",
    )

    (raw_dir / "rakuten__0.error.json").write_text(
        json.dumps(
            {
                "bank_id": "rakuten",
                "source_index": 0,
                "url": "https://www.rakuten-bank.com.tw/",
                "classification": "blocked",
                "message": "HTTP 403 Forbidden",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    rc = cmd_extract(
        argparse.Namespace(
            settings=str(settings_path),
            banks=str(banks_path),
            raw_dir=str(raw_dir),
            export_dir=str(export_dir),
        )
    )
    assert rc == 0

    latest = json.loads((export_dir / "latest.json").read_text(encoding="utf-8"))
    assert len(latest["offers"]) == 1

    offer = latest["offers"][0]
    assert offer["bank_id"] == "rakuten"
    assert offer["status"] == "manual_required"
    assert offer["offer_label"] == "網站被擋待人工確認"
    assert "人工查看" in offer["task_summary"]
    assert any("manual review required" in warning for warning in latest["warnings"])


@pytest.mark.parametrize(
    ("page", "result"),
    [
        ("數位帳戶優惠活存 <script>if (error === 'forbidden') retry()</script>", None),
        ("Access Denied", "blocked"),
        ("找不到網頁", "error"),
    ],
)
def test_only_pages_without_the_expected_words_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page: str, result: str | None
) -> None:
    banks = tmp_path / "banks.yaml"
    banks.write_text(
        """
banks:
  - bank_id: demo
    display_name: 測試銀行
    account_name: 測試帳戶
    sources: [{url: "https://bank.example/", must_contain: 優惠活存}]
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(HttpFetcher, "fetch_text", lambda _, url: FetchResult(url, 200, page))
    args = argparse.Namespace(
        settings=str(tmp_path / "settings.yaml"),
        banks=str(banks),
        raw_dir=str(tmp_path / "raw"),
        browser_dir=str(tmp_path / "browser"),
        timeout=1.0,
    )
    (tmp_path / "settings.yaml").write_text("{}", encoding="utf-8")
    assert cmd_fetch(args) == 0
    error = tmp_path / "raw" / "demo__0.error.json"
    found = json.loads(error.read_text(encoding="utf-8")) if error.exists() else {}
    assert found.get("classification") == result


def test_pages_are_read_without_pretending_to_be_a_browser() -> None:
    assert "automated" in DEFAULT_USER_AGENT
    for name in ("Mozilla", "Chrome", "Safari", "AppleWebKit"):
        assert name not in DEFAULT_USER_AGENT

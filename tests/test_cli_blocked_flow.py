import argparse
import json
from pathlib import Path

from app.commands.extract import cmd_extract
from app.commands.fetch import classify_error_message, is_blocked_text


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

import argparse
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.commands.extract import cmd_extract
from app.models import AudienceType, DashboardPayload, NormalizedOffer, utcnow
from app.paths import reading_path
from app.readers.page_text import page_text

GOOD = "台幣活存優惠利率 2% 限額 10 萬元"


@pytest.fixture
def args(tmp_path: Path) -> argparse.Namespace:
    source = '- {url: "https://bank.example/%s"}'
    banks = "\n".join(
        f"  - {{bank_id: {bank}, display_name: {bank}, account_name: {bank}, sources: ["
        + ", ".join(source[2:] % f"{bank}{n}" for n in range(count))
        + "]}"
        for bank, count in (("ok", 1), ("two", 2))
    )
    (tmp_path / "banks.yaml").write_text(f"banks:\n{banks}", encoding="utf-8")
    (tmp_path / "settings.yaml").write_text("{}", encoding="utf-8")
    for name in ("raw", "readings", "exports"):
        (tmp_path / name).mkdir()
    return argparse.Namespace(
        settings=str(tmp_path / "settings.yaml"),
        banks=str(tmp_path / "banks.yaml"),
        raw_dir=str(tmp_path / "raw"),
        readings_dir=str(tmp_path / "readings"),
        export_dir=str(tmp_path / "exports"),
        keep_last=True,
    )


def _page(tmp_path: Path, name: str, quote: str = GOOD) -> None:
    bank, idx = name.split("__")
    html = f"<p>{GOOD}</p><p>{name}</p>"
    (tmp_path / "raw" / f"{name}.html").write_text(html, encoding="utf-8")
    tier = {"rate_percent": 2, "up_to_twd": 100000, "quotes": [quote]}
    empty = ["start_date", "end_date", "join_by", "benefit_days", "benefit_period"]
    empty += ["benefit_quote", "eligibility", "eligibility_quote"]
    offer = {"label": "優惠", "audience": "all", "tiers": [tier], "date_quotes": [], "tasks": []}
    offer |= dict.fromkeys(empty) | {"restricted": False}
    target = reading_path(tmp_path / "readings", bank, int(idx), page_text(html))
    target.write_text(json.dumps({"offers": [offer]}), encoding="utf-8")


def _fail(tmp_path: Path, name: str) -> None:
    error = {"classification": "error", "message": "connection reset"}
    (tmp_path / "raw" / f"{name}.error.json").write_text(json.dumps(error), encoding="utf-8")


def _last(tmp_path: Path, bank: str, days: int) -> None:
    offer = NormalizedOffer(
        offer_id=f"{bank}::all",
        bank_id=bank,
        account_name=bank,
        headline_rate=1.5,
        audience_type=AudienceType.all,
        source_url=f"https://bank.example/{bank}0",
        source_fetched_at=utcnow() - timedelta(days=days),
    )
    payload = DashboardPayload(generated_at=utcnow(), offers=[offer])
    path = tmp_path / "exports" / "latest.json"
    path.write_text(payload.model_dump_json(), encoding="utf-8")


def _run(args: argparse.Namespace) -> tuple[dict[str, list[float | None]], list[str]]:
    assert cmd_extract(args) == 0
    latest = Path(args.export_dir) / "latest.json"
    payload = DashboardPayload.model_validate_json(latest.read_text(encoding="utf-8"))
    rates: dict[str, list[float | None]] = {}
    for offer in payload.offers:
        rates.setdefault(offer.bank_id, []).append(offer.headline_rate)
    return rates, payload.warnings


def test_unreachable_bank_keeps_all_its_last_offers(
    args: argparse.Namespace, tmp_path: Path
) -> None:
    _page(tmp_path, "ok__0")
    _page(tmp_path, "two__0")
    _fail(tmp_path, "two__1")
    _last(tmp_path, "two", days=7)
    # 一頁抓到、一頁沒抓到，整家用上次的，不會新舊混在一起。
    assert _run(args) == ({"ok": [2], "two": [1.5]}, [])


def test_kept_date_stays_the_day_the_page_was_really_read(
    args: argparse.Namespace, tmp_path: Path
) -> None:
    _page(tmp_path, "ok__0")
    _fail(tmp_path, "two__0")
    _last(tmp_path, "two", days=7)
    # 連續兩週都抓不到，日期也不會往後跳。
    for _ in range(2):
        _run(args)
    payload = json.loads((tmp_path / "exports" / "latest.json").read_text(encoding="utf-8"))
    kept = next(offer for offer in payload["offers"] if offer["bank_id"] == "two")
    age = datetime.now(UTC) - datetime.fromisoformat(kept["source_fetched_at"])
    assert age.days == 7


def test_long_unreachable_bank_is_kept_but_reported(
    args: argparse.Namespace, tmp_path: Path
) -> None:
    _page(tmp_path, "ok__0")
    _fail(tmp_path, "two__0")
    _last(tmp_path, "two", days=31)
    rates, warnings = _run(args)
    assert rates["two"] == [1.5] and warnings


def test_failed_check_keeps_the_last_offers_and_is_reported(
    args: argparse.Namespace, tmp_path: Path
) -> None:
    _page(tmp_path, "ok__0", quote="網頁上沒有的 9% 引用")
    _page(tmp_path, "two__0")
    _page(tmp_path, "two__1")
    _last(tmp_path, "ok", days=1)
    rates, warnings = _run(args)
    assert rates["ok"] == [1.5] and any("引用核對沒過" in line for line in warnings)


def test_unverified_bank_without_history_is_left_out(
    args: argparse.Namespace, tmp_path: Path
) -> None:
    _page(tmp_path, "ok__0", quote="網頁上沒有的 9% 引用")
    _fail(tmp_path, "two__0")
    rates, warnings = _run(args)
    assert rates == {} and len(warnings) >= 2


def test_everything_readable_replaces_the_last_offers(
    args: argparse.Namespace, tmp_path: Path
) -> None:
    for name in ("ok__0", "two__0", "two__1"):
        _page(tmp_path, name)
        os.utime(tmp_path / "raw" / f"{name}.html")
    _last(tmp_path, "two", days=7)
    assert _run(args) == ({"ok": [2], "two": [2, 2]}, [])

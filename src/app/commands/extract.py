from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pydantic import ValidationError

from app.commands._common import load_settings_and_enabled_banks
from app.config import SUPPORTED_SOURCE_TYPES, BankConfig, SourceConfig
from app.models import (
    AudienceType,
    DashboardPayload,
    NormalizedOffer,
    OfferStatus,
    RawOfferCandidate,
    sort_offers,
    utcnow,
)
from app.normalizers import candidate_to_offer
from app.parsers.banks import parse_bank_html_many
from app.parsers.base import ParsedFields
from app.parsers.common_html import extract_announcement_date
from app.paths import (
    DEFAULT_READINGS_DIR,
    reading_path,
    second_reading_path,
    source_error_path,
    source_html_path,
)
from app.readers.page_text import page_text
from app.readers.reading import Reading, compare_readings, to_parsed_fields


def _read_error_marker(path: Path) -> tuple[str, str]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return "error", "invalid error marker"
    return (
        str(payload.get("classification", "error")),
        str(payload.get("message", "unknown fetch error")),
    )


def _load_reading(path: Path) -> tuple[Reading | None, str]:
    try:
        return Reading.model_validate_json(path.read_text(encoding="utf-8")), ""
    except ValidationError as exc:
        details = "；".join(
            f"{'.'.join(map(str, error['loc']))}：{error['msg']}" for error in exc.errors()[:5]
        )
        return None, f"{path} 格式不對（{details}）"


def _parse_source(
    *, source: SourceConfig, html: str, label: str, reading_path: Path
) -> tuple[list[ParsedFields], list[str]]:
    """有 agent 的讀取結果就用它，否則退回規則 parser。"""
    warnings: list[str] = []
    items: list[ParsedFields] = []
    text = page_text(html)

    if reading_path.exists():
        reading, problem = _load_reading(reading_path)
        if reading is None:
            return [], [f"{label} {problem}"]
        second_path = second_reading_path(reading_path)
        if second_path.exists():
            second, problem = _load_reading(second_path)
            found = compare_readings(reading, second) if second else [problem]
            warnings += [f"{label} 兩次讀取不同：{item}" for item in found]
        announced = extract_announcement_date(text)
        items = [
            replace(item, announcement_date=announced) for item in to_parsed_fields(reading, text)
        ]
        # agent 讀完確認沒有優惠，是正常結果。
        if not items:
            return [], warnings
    elif source.parser_id:
        items = parse_bank_html_many(source.parser_id, html)
        warnings.append(f"{label} 還沒有 agent 讀取，先用規則 parser")
    else:
        return [], [f"{label} 還沒有 agent 讀取"]

    if not items:
        warnings.append(f"{label} parser {source.parser_id} returned no rows")
    for item in items:
        name = item.offer_label or item.offer_key or "方案"
        if item.headline_rate is None:
            warnings.append(f"{label} {name} 沒有讀到利率")
        elif item.needs_review:
            warnings.append(f"{label} 「{name}」引用核對沒過：{item.notes}")
    return items, warnings


def _manual_offer(bank: BankConfig, source_url: str) -> NormalizedOffer:
    return NormalizedOffer(
        offer_id=f"{bank.bank_id}:{bank.account_name.lower().replace(' ', '_')}:manual_blocked",
        bank_id=bank.bank_id,
        account_name=bank.account_name,
        audience_type=AudienceType.unclear,
        offer_key="manual_blocked",
        offer_label="網站被擋待人工確認",
        task_summary="此來源目前被網站防護機制阻擋，請人工查看官方頁面。",
        notes="Auto-marked as manual_required because source is blocked",
        source_url=source_url,
        source_fetched_at=utcnow(),
        confidence=0.1,
        status=OfferStatus.manual_required,
    )


def _extract_bank(
    *, bank: BankConfig, raw_dir: Path, readings_dir: Path
) -> tuple[list[NormalizedOffer], list[str]]:
    offers: dict[str, NormalizedOffer] = {}
    warnings: list[str] = []
    blocked_urls: list[str] = []
    seen: dict[str, int] = {}

    for idx, source in enumerate(bank.sources):
        if source.type not in SUPPORTED_SOURCE_TYPES:
            continue
        label = f"{bank.bank_id}: source[{idx}]"
        error_path = source_error_path(raw_dir, bank.bank_id, idx)
        html_path = source_html_path(raw_dir, bank.bank_id, idx)
        if error_path.exists():
            classification, reason = _read_error_marker(error_path)
            if classification == "blocked":
                blocked_urls.append(source.url)
                warnings.append(f"{label} blocked ({reason})")
            elif classification == "needs_browser":
                # 沒有瀏覽器可用時可以略過，不算錯誤。
                print(f"[略過] {bank.display_name}：{reason}")
            else:
                warnings.append(f"{label} fetch error ({reason})")
            continue
        if not html_path.exists():
            warnings.append(f"{bank.bank_id}: missing raw html for source[{idx}]")
            continue

        html = html_path.read_text(encoding="utf-8")
        items, source_warnings = _parse_source(
            source=source,
            html=html,
            label=label,
            reading_path=reading_path(readings_dir, bank.bank_id, idx, page_text(html)),
        )
        warnings.extend(source_warnings)
        for item in items:
            # 同一家的多個方案適用同一種客戶時，編號區分，才不會互相覆蓋。
            key = item.offer_key or item.audience_type.value
            seen[key] = seen.get(key, 0) + 1
            if seen[key] > 1:
                item = replace(item, offer_key=f"{key}_{seen[key]}")
            offer = candidate_to_offer(
                bank_id=bank.bank_id,
                account_name=bank.account_name,
                source_url=source.page_url or source.url,
                # 網頁真正抓下來的時間，不是整理資料的時間。
                fetched_at=datetime.fromtimestamp(html_path.stat().st_mtime, UTC),
                candidate=RawOfferCandidate.model_validate(asdict(item) | {"tiers": item.tiers}),
            )
            offers[offer.offer_id] = offer

    if not offers and blocked_urls:
        manual = _manual_offer(bank, blocked_urls[0] or bank.sources[0].url)
        offers[manual.offer_id] = manual
        warnings.append(f"{bank.bank_id}: blocked by source protection, manual review required")
    return list(offers.values()), warnings


# 抓不到的銀行沿用上次的資料；舊到超過這個時間就提醒要處理。
KEEP_WITHOUT_ASKING = timedelta(days=30)


def _load_last(path: Path) -> dict[str, list[NormalizedOffer]]:
    if not path.exists():
        return {}
    last: dict[str, list[NormalizedOffer]] = {}
    for offer in DashboardPayload.model_validate_json(path.read_text(encoding="utf-8")).offers:
        last.setdefault(offer.bank_id, []).append(offer)
    return last


def _keep_last(
    *, bank: BankConfig, last: list[NormalizedOffer], warnings: list[str], unreachable: bool
) -> tuple[list[NormalizedOffer], list[str]]:
    """這家有網頁抓不到或沒通過核對時，整家沿用上次的資料，新舊不混在一起。"""
    if not last:
        return [], warnings or [f"{bank.bank_id}: 抓不到，也沒有上次的資料"]
    checked = min(offer.source_fetched_at for offer in last)
    print(f"[沿用] {bank.display_name}：用 {checked:%Y-%m-%d} 的資料")
    if unreachable and utcnow() - checked <= KEEP_WITHOUT_ASKING:
        return last, []
    return last, warnings or [f"{bank.bank_id}: 已經超過 30 天抓不到"]


def cmd_extract(args: argparse.Namespace) -> int:
    settings, banks = load_settings_and_enabled_banks(args)
    raw_dir = Path(args.raw_dir)
    export_dir = Path(args.export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    readings_dir = Path(getattr(args, "readings_dir", DEFAULT_READINGS_DIR))

    latest_path = export_dir / "latest.json"
    keep_last = getattr(args, "keep_last", False)
    last = _load_last(latest_path) if keep_last else {}

    offers: list[NormalizedOffer] = []
    warnings: list[str] = []
    for bank in banks:
        bank_offers, bank_warnings = _extract_bank(
            bank=bank, raw_dir=raw_dir, readings_dir=readings_dir
        )
        unreachable = any(
            source_error_path(raw_dir, bank.bank_id, idx).exists()
            for idx in range(len(bank.sources))
        )
        if keep_last and (bank_warnings or unreachable):
            bank_offers, bank_warnings = _keep_last(
                bank=bank,
                last=last.get(bank.bank_id, []),
                warnings=bank_warnings,
                unreachable=unreachable,
            )
        offers.extend(bank_offers)
        warnings.extend(bank_warnings)

    if latest_path.exists():
        shutil.copy2(latest_path, export_dir / "latest.previous.json")

    payload = DashboardPayload(
        generated_at=utcnow(),
        ranking_mode=settings.ranking_mode,
        offers=sort_offers(offers),
        warnings=warnings,
    )
    latest_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
    print(f"extract completed: offers={len(offers)} warnings={len(warnings)} -> {latest_path}")
    for warning in warnings:
        print(f"[warning] {warning}")
    return 0

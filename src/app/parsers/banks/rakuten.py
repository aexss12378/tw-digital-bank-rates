from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from app.models import AudienceType
from app.parsers.base import ParsedFields
from app.parsers.common_html import html_to_text
from app.parsers.registry import register

DATA_DATE_RE = re.compile(r"資料日[：:]\s*(\d{4}年\d{1,2}月\d{1,2}日)")
RATE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
ACTIVE_RATE_PATTERNS = (
    re.compile(r"(?:最高|享)?\s*(\d+(?:\.\d+)?)%\s*(?:高利)?活(?:儲|存)"),
    re.compile(r"活(?:儲|存)[^。；\n]{0,16}?(\d+(?:\.\d+)?)%"),
)
CAP_RE = re.compile(r"新臺幣\s*(\d{1,3})\s*萬(?:元)?(?:以內|以下)")


def _parse_data_date(text: str) -> date | None:
    match = DATA_DATE_RE.search(text)
    if not match:
        return None
    try:
        normalized = match.group(1).replace("年", "/").replace("月", "/").replace("日", "")
        return date_parser.parse(normalized).date()
    except (ValueError, OverflowError):
        return None


def _find_demand_savings_rate(html: str) -> float | None:
    soup = BeautifulSoup(html, "lxml")
    for row in soup.find_all("tr"):
        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        category = cells[0].get_text(" ", strip=True)
        if "活期儲蓄存款" not in category:
            continue
        value_text = cells[1].get_text(" ", strip=True)
        match = RATE_RE.search(value_text)
        if not match:
            return None
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def _find_active_rate_from_text(text: str) -> float | None:
    rates: list[float] = []
    for pattern in ACTIVE_RATE_PATTERNS:
        for raw in pattern.findall(text):
            try:
                value = float(raw)
            except ValueError:
                continue
            if value <= 10.0:
                rates.append(value)
    if not rates:
        return None
    return max(rates)


def _find_cap_from_text(text: str) -> int | None:
    match = CAP_RE.search(text)
    if not match:
        return None
    try:
        return int(match.group(1)) * 10_000
    except ValueError:
        return None


@register("rakuten_accessibility_twd_rateboard")
def parse_rakuten_accessibility_twd_rateboard_many(html: str) -> list[ParsedFields]:
    text = html_to_text(html)
    announcement_date = _parse_data_date(text)
    demand_savings_rate = _find_demand_savings_rate(html)

    confidence = 0.4
    if demand_savings_rate is not None:
        confidence += 0.35
    if announcement_date is not None:
        confidence += 0.2
    confidence = min(confidence, 0.95)

    return [
        ParsedFields(
            headline_rate=demand_savings_rate,
            promo_cap_amount=None,
            audience_type=AudienceType.all,
            offer_key="demand_savings_rateboard",
            offer_label="活期儲蓄存款牌告",
            announcement_date=announcement_date,
            promo_end_date=None,
            task_summary="無任務（官方臺幣利率看板牌告利率）",
            notes="Parsed from Rakuten accessibility TWD deposit rate board (/IRTQU0001/020)",
            confidence=confidence,
            source_snippet=text[:240] if text else None,
        )
    ]


@register("rakuten_main_home")
def parse_rakuten_main_home_many(html: str) -> list[ParsedFields]:
    text = html_to_text(html)
    rate = _find_active_rate_from_text(text)
    cap = _find_cap_from_text(text)
    blocked = "incapsula incident id" in text.lower() or "官網正在升級維護中" in text

    confidence = 0.2
    if rate is not None:
        confidence += 0.35
    if cap is not None:
        confidence += 0.1
    if "活儲" in text or "活存" in text:
        confidence += 0.1
    if blocked:
        confidence = 0.05
    confidence = min(confidence, 0.75)

    task_summary = None
    if blocked:
        task_summary = "主站疑似被防護攔截，待人工確認"
    elif rate is not None:
        task_summary = "請以官網活動頁完整條件為準"

    return [
        ParsedFields(
            headline_rate=rate,
            promo_cap_amount=cap,
            audience_type=AudienceType.all,
            offer_key="main_home",
            offer_label="主站首頁摘要",
            announcement_date=None,
            promo_end_date=None,
            task_summary=task_summary,
            notes="Parsed from Rakuten main homepage (best-effort)",
            confidence=confidence,
            source_snippet=text[:240] if text else None,
        )
    ]

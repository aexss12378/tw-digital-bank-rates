from __future__ import annotations

import re

from app.models import AudienceType
from app.parsers.base import ParsedFields
from app.parsers.common_html import extract_announcement_date, html_to_text
from app.parsers.registry import register

HERO_CONDITION_RE = re.compile(r"交割戶仍享最高\s*(\d+(?:\.\d+)?)%\s*活儲優利")
CARD_RATE_CAP_RE = re.compile(r"(\d+(?:\.\d+)?)%\s*新臺幣活儲\s*(\d+)\s*萬以內年利率")
CAP_ONLY_RE = re.compile(r"新臺幣活儲\s*(\d+)\s*萬以內年利率")


def _extract_rate_and_cap(text: str) -> tuple[float | None, int | None]:
    match = CARD_RATE_CAP_RE.search(text)
    if match:
        return float(match.group(1)), int(match.group(2)) * 10_000

    match = HERO_CONDITION_RE.search(text)
    if match:
        rate = float(match.group(1))
        cap_match = CAP_ONLY_RE.search(text)
        cap = int(cap_match.group(1)) * 10_000 if cap_match else None
        return rate, cap

    return None, None


def _extract_task_summary(text: str) -> str | None:
    # DAWHO homepage headline usually states the key condition for the high-interest benefit.
    match = HERO_CONDITION_RE.search(text)
    if match:
        return "綁定/使用證券交割戶（請以官網完整存款優惠說明為準）"

    if "活儲優利" in text and "交割戶" in text:
        return "交割戶享活儲優利（請人工確認完整條件）"
    return None


@register("dawho_home")
def parse_dawho_home_html_many(html: str) -> list[ParsedFields]:
    text = html_to_text(html)
    rate, cap = _extract_rate_and_cap(text)
    announcement_date = extract_announcement_date(text)
    task_summary = _extract_task_summary(text)

    confidence = 0.35
    if rate is not None:
        confidence += 0.35
    if cap is not None:
        confidence += 0.15
    if task_summary:
        confidence += 0.1
    confidence = min(confidence, 0.95)

    return [
        ParsedFields(
            headline_rate=rate,
            promo_cap_amount=cap,
            audience_type=AudienceType.all,
            offer_key="homepage",
            offer_label="首頁主打方案",
            announcement_date=announcement_date,
            promo_end_date=None,
            task_summary=task_summary,
            notes="Parsed with dawho_home (homepage highlights parser)",
            confidence=confidence,
            source_snippet=text[:240] if text else None,
        )
    ]

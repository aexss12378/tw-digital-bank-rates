from __future__ import annotations

import re
from datetime import date

from dateutil import parser as date_parser

from app.models import AudienceType
from app.parsers.base import ParsedFields
from app.parsers.common_html import extract_announcement_date, html_to_text
from app.parsers.registry import register

DATE_RANGE_RE = re.compile(
    r"(\d{4}[/-]\d{1,2}[/-]\d{1,2})\s*[-~至]\s*(\d{4}[/-]\d{1,2}[/-]\d{1,2})"
)
PROJECT_PERIOD_RE = re.compile(
    r"專案期間[：:]\s*(\d{4}年\d{1,2}月\d{1,2}日)至(\d{4}年\d{1,2}月\d{1,2}日)"
)
TASK_NAME_RE = re.compile(r"任務[一二三四五六七八九十]\s*[（(]([^）)]+)[）)]")
WAN_AMOUNT_RE = re.compile(r"(\d+)\s*萬元")
NEW_FRIEND_RATE_RE = re.compile(r"完成新朋友任務[^。；\n]{0,120}?固定年利率\s*(\d+(?:\.\d+)?)%")
GOOD_FRIEND_RATE_RE = re.compile(
    r"完成任一好朋友任務[^。；\n]{0,120}?固定年利率\s*(\d+(?:\.\d+)?)%"
)


def _parse_date(value: str) -> date | None:
    try:
        return date_parser.parse(value).date()
    except (ValueError, OverflowError):
        return None


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = re.sub(r"\s+", "", item)
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
    return result


def _project_section(text: str) -> str:
    anchors = ["七、專案內容", "專案內容", "專案名稱"]
    for anchor in anchors:
        idx = text.find(anchor)
        if idx != -1:
            return text[idx:]
    return text


def _section_snippet(text: str, anchor: str) -> str | None:
    idx = text.find(anchor)
    if idx == -1:
        return None
    return text[idx : idx + 240]


def _extract_end_date(text: str) -> date | None:
    head_text = text[:800]
    match = DATE_RANGE_RE.search(head_text)
    if match:
        return _parse_date(match.group(2))

    match = PROJECT_PERIOD_RE.search(text)
    if match:
        return _parse_date(match.group(2))
    return None


def _extract_rate(pattern: re.Pattern[str], text: str) -> float | None:
    match = pattern.search(text)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def _extract_promo_cap_amount(project_text: str, headline_rate: float | None) -> int | None:
    if headline_rate is None:
        return None
    marker = re.compile(rf"固定年利率\s*{headline_rate:g}%")
    # 同一頁有新戶與舊戶兩種額度，取離該利率最近的「N 萬元」。
    nearest: tuple[int, int] | None = None
    for rate_match in marker.finditer(project_text):
        start = max(0, rate_match.start() - 320)
        for amount in WAN_AMOUNT_RE.finditer(project_text, start, rate_match.start()):
            candidate = (rate_match.start() - amount.end(), int(amount.group(1)) * 10_000)
            nearest = min(nearest, candidate) if nearest else candidate
    return nearest[1] if nearest else None


def _extract_good_friend_task_summary(project_text: str) -> str | None:
    task_names = _dedupe_keep_order(TASK_NAME_RE.findall(project_text))
    if task_names:
        return "好朋友任務擇一：" + "、".join(task_names[:6])
    if "完成任一好朋友任務" in project_text:
        return "好朋友任務擇一（請人工確認細節）"
    return None


def _extract_new_friend_task_summary(project_text: str) -> str | None:
    if "完成新朋友任務" in project_text:
        return "新朋友任務：完成開立Richart優利子帳戶並將資金存入（請以官網完整說明為準）"
    return None


def _confidence(
    *, rate: float | None, cap: int | None, end_date: date | None, task_summary: str | None
) -> float:
    value = 0.35
    if rate is not None:
        value += 0.3
    if end_date is not None:
        value += 0.2
    if cap is not None:
        value += 0.05
    if task_summary:
        value += 0.1
    return min(value, 0.98)


@register("richart_discount")
def parse_richart_discount_html_many(html: str) -> list[ParsedFields]:
    text = html_to_text(html)
    project_text = _project_section(text)
    announcement_date = extract_announcement_date(text)
    promo_end_date = _extract_end_date(text)

    new_rate = _extract_rate(NEW_FRIEND_RATE_RE, project_text)
    new_cap = _extract_promo_cap_amount(project_text, new_rate)
    new_task = _extract_new_friend_task_summary(project_text)

    existing_rate = _extract_rate(GOOD_FRIEND_RATE_RE, project_text)
    existing_cap = _extract_promo_cap_amount(project_text, existing_rate)
    existing_task = _extract_good_friend_task_summary(project_text)

    notes = "Parsed with richart_discount (discount=40 HTML parser)"
    results: list[ParsedFields] = []

    if new_rate is not None or new_cap is not None:
        results.append(
            ParsedFields(
                headline_rate=new_rate,
                promo_cap_amount=new_cap,
                audience_type=AudienceType.new,
                offer_key="new_friend",
                offer_label="新朋友",
                announcement_date=announcement_date,
                promo_end_date=promo_end_date,
                task_summary=new_task,
                notes=notes,
                confidence=_confidence(
                    rate=new_rate,
                    cap=new_cap,
                    end_date=promo_end_date,
                    task_summary=new_task,
                ),
                source_snippet=_section_snippet(project_text, "Richart新朋友")
                or project_text[:240],
            )
        )

    if existing_rate is not None or existing_cap is not None:
        results.append(
            ParsedFields(
                headline_rate=existing_rate,
                promo_cap_amount=existing_cap,
                audience_type=AudienceType.existing,
                offer_key="existing_friend",
                offer_label="好朋友",
                announcement_date=announcement_date,
                promo_end_date=promo_end_date,
                task_summary=existing_task,
                notes=notes,
                confidence=_confidence(
                    rate=existing_rate,
                    cap=existing_cap,
                    end_date=promo_end_date,
                    task_summary=existing_task,
                ),
                source_snippet=_section_snippet(project_text, "Richart好朋友")
                or project_text[:240],
            )
        )

    if not results:
        # Fallback so the pipeline still yields a row if the page wording changes unexpectedly.
        results.append(
            ParsedFields(
                headline_rate=None,
                promo_cap_amount=None,
                audience_type=AudienceType.unclear,
                offer_key="fallback",
                offer_label="待確認",
                announcement_date=announcement_date,
                promo_end_date=promo_end_date,
                task_summary=None,
                notes=f"{notes} (fallback; parser rules did not match rates)",
                confidence=0.3,
                source_snippet=project_text[:240] if project_text else text[:240],
            )
        )

    return results

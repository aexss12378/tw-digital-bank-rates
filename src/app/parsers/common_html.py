from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup
from dateutil import parser as date_parser

RATE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*%")
DATE_PATTERN = re.compile(r"(\d{4}[/-]\d{1,2}[/-]\d{1,2})")
ANNOUNCEMENT_DATE_PATTERNS = [
    re.compile(
        r"(?:公告日|公告日期|更新日期|發布日期|發佈日期)[：:\s]*?(\d{4}[/-]\d{1,2}[/-]\d{1,2})"
    ),
    re.compile(
        r"(?:公告日|公告日期|更新日期|發布日期|發佈日期)[：:\s]*?(\d{4}年\d{1,2}月\d{1,2}日)"
    ),
]


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    return soup.get_text(" ", strip=True)


def extract_first_rate(text: str) -> float | None:
    match = RATE_PATTERN.search(text)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def extract_first_date(text: str) -> date | None:
    match = DATE_PATTERN.search(text)
    if not match:
        return None
    try:
        return date_parser.parse(match.group(1)).date()
    except (ValueError, OverflowError):
        return None


def extract_announcement_date(text: str) -> date | None:
    for pattern in ANNOUNCEMENT_DATE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        try:
            return date_parser.parse(match.group(1)).date()
        except (ValueError, OverflowError):
            continue
    return None

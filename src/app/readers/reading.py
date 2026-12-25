"""AI agent 讀完網頁後填寫的資料格式，以及程式如何核對它引用的原文。"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.models import AudienceType, RateTier
from app.parsers.base import ParsedFields

VERIFIED_CONFIDENCE = 0.95
UNVERIFIED_CONFIDENCE = 0.4


class ReadTier(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rate_percent: float = Field(gt=0, le=100)
    up_to_twd: int | None = Field(gt=0)
    quotes: list[str]


class ReadOffer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    audience: AudienceType
    tiers: list[ReadTier] = Field(min_length=1)
    start_date: date | None
    end_date: date | None
    join_by: date | None
    date_quotes: list[str]
    benefit_days: int | None = Field(gt=0)
    benefit_period: str | None
    benefit_quote: str | None
    restricted: bool
    eligibility: str | None
    eligibility_quote: str | None
    tasks: list[str]
    # 帳戶裡至少要放多少錢才拿得到這個利率。舊的讀取結果沒有這兩欄。
    min_balance_twd: int | None = Field(default=None, gt=0)
    min_balance_quote: str | None = None


class Reading(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offers: list[ReadOffer]


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))


def _numbers_text(text: str) -> str:
    """準備找數字：保留相鄰數字之間的界線，並把「十二」「二百」換成阿拉伯數字。"""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"(?<=\d)\s+(?=\d)", "|", text)
    return re.sub(r"[零一二兩三四五六七八九十百千]+", _chinese_number, _compact(text))


def _chinese_number(match: re.Match[str]) -> str:
    digits = {char: value for value, char in enumerate("零一二三四五六七八九")} | {"兩": 2}
    total, digit = 0, None
    for char in match.group():
        if char in digits:
            digit = digits[char]
        else:
            # 「十二」前面沒有數字，代表一個十。
            total += (1 if digit is None else digit) * {"十": 10, "百": 100, "千": 1000}[char]
            digit = None
    return str(total + (digit or 0))


def _rates_in(text: str) -> set[float]:
    rates = [float(value) for value in re.findall(r"(\d+(?:\.\d+)?)%", _numbers_text(text))]
    # 有些網頁把基本利率和加碼利率分開寫，所以也接受其中兩個相加。
    sums = {round(a + b, 4) for i, a in enumerate(rates) for b in rates[i + 1 :]}
    return set(rates) | sums


def _amounts_in(text: str) -> set[int]:
    units = {"": 1, "萬": 10_000, "億": 100_000_000}
    return {
        round(float(number.replace(",", "")) * units[unit])
        for number, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?)(萬|億|)", _numbers_text(text))
    }


def _dates_in(text: str) -> set[date]:
    """找出西元與民國日期；「2026/7/1~12/31」後半沒寫年份時，沿用前一個日期的年份。"""
    pattern = (
        r"(?<!\d)(?:(\d{4}|\d{3})[年/.\-]|(?<=[~至到\-–—])(?:同年)?)"
        r"(\d{1,2})[月/.\-](\d{1,2})(?!\d)"
    )
    found: set[date] = set()
    last_year: int | None = None
    for year, month, day in re.findall(pattern, _numbers_text(text)):
        if year:
            last_year = int(year) + 1911 if len(year) == 3 else int(year)
        if last_year is None:
            continue
        try:
            found.add(date(last_year, int(month), int(day)))
        except ValueError:
            continue
    return found


def _days_match(days: int, quote: str) -> bool:
    """引用有寫「8 天」「6 個月」時，天數必須相符；沒寫數字（例如「至次月底」）就不檢查。"""
    text = _numbers_text(quote)
    exact = {int(n) for n in re.findall(r"(\d+)(?:天|個日曆日)", text)}
    months = {int(n) for n in re.findall(r"(\d+)個月", text)}
    if not exact and not months:
        return True
    return days in exact or any(28 * n <= days <= 31 * n for n in months)


def find_problems(offer: ReadOffer, page_text: str) -> list[str]:
    """核對引用是否真的在網頁裡，以及引用裡的數字是否等於答案。"""
    page = _compact(page_text)
    problems: list[str] = []

    def in_page(quotes: list[str]) -> bool:
        return bool(quotes) and all(_compact(q) and _compact(q) in page for q in quotes)

    last_limit = 0
    for number, tier in enumerate(offer.tiers, start=1):
        name = f"第 {number} 段"
        joined = "\n".join(tier.quotes)
        if not in_page(tier.quotes):
            problems.append(f"{name}的引用不在網頁中")
        else:
            if tier.rate_percent not in _rates_in(joined):
                problems.append(f"{name}的利率 {tier.rate_percent}% 沒有出現在引用裡")
            if tier.up_to_twd is not None and tier.up_to_twd not in _amounts_in(joined):
                problems.append(f"{name}的上限 {tier.up_to_twd} 元沒有出現在引用裡")
        if tier.up_to_twd is None:
            if number != len(offer.tiers):
                problems.append("只有最後一段可以沒有上限")
        elif tier.up_to_twd <= last_limit:
            problems.append("每一段的上限必須比前一段大")
        last_limit = tier.up_to_twd or last_limit

    dates = {d for d in (offer.start_date, offer.end_date, offer.join_by) if d}
    if dates:
        if not in_page(offer.date_quotes):
            problems.append("日期的引用不在網頁中")
        else:
            missing = dates - set().union(*map(_dates_in, offer.date_quotes))
            problems += [f"日期 {d} 沒有出現在引用裡" for d in sorted(missing)]
    if offer.start_date and offer.end_date and offer.start_date > offer.end_date:
        problems.append("開始日晚於到期日")

    if offer.benefit_days is not None or offer.benefit_period is not None:
        quote = offer.benefit_quote or ""
        if not in_page([quote]):
            problems.append("可享期間的引用不在網頁中")
        elif offer.benefit_days is not None and not _days_match(offer.benefit_days, quote):
            problems.append(f"可享 {offer.benefit_days} 天與引用不同")

    if offer.eligibility is not None:
        quote = offer.eligibility_quote or ""
        if not in_page([quote]):
            problems.append("適用資格的引用不在網頁中")
        elif not _dates_in(offer.eligibility) <= _dates_in(quote):
            problems.append("適用資格與引用的日期不同")

    if offer.min_balance_twd is not None:
        quote = offer.min_balance_quote or ""
        if not in_page([quote]):
            problems.append("餘額門檻的引用不在網頁中")
        elif offer.min_balance_twd not in _amounts_in(quote):
            problems.append(f"餘額門檻 {offer.min_balance_twd} 元沒有出現在引用裡")
    return problems


def to_parsed_fields(reading: Reading, page_text: str) -> list[ParsedFields]:
    parsed: list[ParsedFields] = []
    for offer in reading.offers:
        problems = find_problems(offer, page_text)
        best = max(offer.tiers, key=lambda tier: tier.rate_percent)
        parsed.append(
            ParsedFields(
                headline_rate=best.rate_percent,
                promo_cap_amount=best.up_to_twd,
                audience_type=offer.audience,
                offer_key=offer.audience.value,
                offer_label=offer.label,
                tiers=[RateTier(rate=t.rate_percent, up_to=t.up_to_twd) for t in offer.tiers],
                promo_start_date=offer.start_date,
                promo_end_date=offer.end_date,
                join_by=offer.join_by,
                restricted=offer.restricted,
                eligibility=offer.eligibility,
                benefit_period=offer.benefit_period,
                benefit_days=offer.benefit_days,
                min_balance=offer.min_balance_twd,
                task_summary="；".join(offer.tasks) or None,
                notes="；".join(problems) or "由 AI agent 讀取，引用原文已由程式核對",
                confidence=UNVERIFIED_CONFIDENCE if problems else VERIFIED_CONFIDENCE,
                source_snippet=" ".join(best.quotes),
                source_quote=None if problems else " … ".join(best.quotes),
                needs_review=bool(problems),
            )
        )
    return parsed

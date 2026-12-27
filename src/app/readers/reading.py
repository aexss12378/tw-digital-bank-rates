"""AI agent 讀完網頁後填寫的資料格式，以及程式如何核對它引用的原文。"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.models import AudienceType, RateTier
from app.parsers.base import ParsedFields

VERIFIED_CONFIDENCE = 0.95
UNVERIFIED_CONFIDENCE = 0.4


class BenefitStarts(StrEnum):
    """客戶開戶（或完成條件）後，從哪一天開始享有利率。"""

    joined = "joined"
    next_day = "next_day"
    next_workday = "next_workday"
    next_month_1st = "next_month_1st"
    next_month_21st = "next_month_21st"
    # 當月 21 日；21 日以後開戶的從開戶當天算。
    month_21st = "month_21st"
    # 當月 18 日以前開戶從當月 21 日算，19 日以後從次月 21 日算。
    cutoff_18th = "cutoff_18th"


class BenefitEnds(StrEnum):
    """享有利率的最後一天怎麼算。"""

    days = "days"
    months = "months"
    next_month_20th = "next_month_20th"
    next_month_end = "next_month_end"


# 引用裡一定要看得到的字；joined 沒有固定寫法，改成檢查不能出現其他起算方式。
STARTS_WORDS = {
    BenefitStarts.next_day: ("次日|翌日",),
    BenefitStarts.next_workday: ("次一?個?營業日",),
    BenefitStarts.next_month_1st: ("次月[1一]日",),
    BenefitStarts.next_month_21st: ("次月21日",),
    BenefitStarts.month_21st: ("當月21日",),
    BenefitStarts.cutoff_18th: ("當月18日", "當月21日", "次月21日"),
}
ENDS_WORDS = {
    BenefitEnds.days: "天|日曆日",
    BenefitEnds.months: "個月",
    BenefitEnds.next_month_20th: "次月20日",
    BenefitEnds.next_month_end: "次月底",
}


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
    # 舊的讀取結果沒有這兩欄；有 benefit_days 卻沒填，核對時會要求補上。
    benefit_starts: BenefitStarts | None = None
    benefit_ends: BenefitEnds | None = None
    restricted: bool
    eligibility: str | None
    eligibility_quote: str | None
    tasks: list[str]
    # 帳戶裡至少要放多少錢才拿得到這個利率。舊的讀取結果沒有這兩欄。
    min_balance_twd: int | None = Field(default=None, gt=0)
    min_balance_quote: str | None = None
    # 官網前後矛盾或沒寫清楚、會影響能不能領的地方。
    unclear: str | None = None
    unclear_quotes: list[str] = Field(default_factory=list)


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


def _period_problems(offer: ReadOffer, quote: str) -> list[str]:
    """起算日和結束方式必須和引用寫的一樣，網頁才算得出正確的到期日。"""
    if offer.benefit_days is None:
        return (
            ["沒有 benefit_days 時不能填起算或結束方式"]
            if (offer.benefit_starts or offer.benefit_ends)
            else []
        )
    if offer.benefit_starts is None or offer.benefit_ends is None:
        return ["有 benefit_days 時，benefit_starts 和 benefit_ends 都要填"]
    text = _compact(quote)
    problems: list[str] = []
    if offer.benefit_starts == BenefitStarts.joined:
        others = [word for words in STARTS_WORDS.values() for word in words]
        if re.search("|".join(others), text):
            problems.append("引用寫了別的起算日，benefit_starts 不是 joined")
    elif not all(re.search(word, text) for word in STARTS_WORDS[offer.benefit_starts]):
        problems.append(f"引用沒有寫起算日 {offer.benefit_starts}")
    if not re.search(ENDS_WORDS[offer.benefit_ends], text):
        problems.append(f"引用沒有寫結束方式 {offer.benefit_ends}")
    return problems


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
        # 起算日和期限常寫在不同地方，用「 … 」隔開好幾段。
        if not in_page([quote]) and not in_page(re.split(r"\s+…\s+", quote)):
            problems.append("可享期間的引用不在網頁中")
        elif offer.benefit_days is not None and not _days_match(offer.benefit_days, quote):
            problems.append(f"可享 {offer.benefit_days} 天與引用不同")
        problems += _period_problems(offer, quote)
    elif offer.benefit_starts or offer.benefit_ends:
        problems += _period_problems(offer, "")

    if offer.unclear is not None and not in_page(offer.unclear_quotes):
        problems.append("不清楚之處的引用不在網頁中")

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


def _describe(offer: ReadOffer) -> str:
    who = {"new": "新戶", "existing": "舊戶", "all": "新舊戶", "unclear": "對象不明"}
    return f"{who[offer.audience]} {max(t.rate_percent for t in offer.tiers)}%"


def compare_readings(first: Reading, second: Reading) -> list[str]:
    """兩次分開讀的結果哪裡不同。原文對得上、卻漏看或看錯條件時，只有這樣才找得到。"""
    fields = {
        "audience": "適用對象",
        "tiers": "利率或額度",
        "start_date": "開始日",
        "end_date": "到期日",
        "join_by": "最晚加入日",
        "benefit_days": "可享天數",
        "benefit_starts": "起算日",
        "benefit_ends": "結束方式",
        "restricted": "是否限特定身分",
        "min_balance_twd": "餘額門檻",
    }

    def value(offer: ReadOffer, field: str) -> object:
        if field == "tiers":
            return [(t.rate_percent, t.up_to_twd) for t in offer.tiers]
        return getattr(offer, field)

    def differences(a: ReadOffer, b: ReadOffer) -> list[str]:
        found = [name for field, name in fields.items() if value(a, field) != value(b, field)]
        # 到次月 20 日或次月底的，天數只是大約值，日期由規則算。
        if (
            a.benefit_ends
            == b.benefit_ends
            in (
                BenefitEnds.next_month_20th,
                BenefitEnds.next_month_end,
            )
        ):
            found = [name for name in found if name != fields["benefit_days"]]
        return found

    found: list[str] = []
    rest = list(second.offers)
    # 對象和利率都找得到的先配對，剩下的才放寬。
    exact = {_describe(o) for o in second.offers}
    for offer in sorted(first.offers, key=lambda o: _describe(o) not in exact):
        # 先找對象也一樣的；沒有才找利率一樣的，免得同一個優惠被當成兩個。
        rate = max(t.rate_percent for t in offer.tiers)
        close = [o for o in rest if max(t.rate_percent for t in o.tiers) == rate]
        same = [o for o in close if o.audience == offer.audience] or close
        if not same:
            found.append(f"「{offer.label}」（{_describe(offer)}）第二次沒有讀到")
            continue
        match = min(same, key=lambda other: len(differences(offer, other)))
        rest.remove(match)
        if different := differences(offer, match):
            found.append(f"「{offer.label}」的{'、'.join(different)}不同")
        if bool(offer.unclear) != bool(match.unclear):
            found.append(f"「{offer.label}」只有一次認為官網沒寫清楚")
    return found + [f"第二次多讀到「{o.label}」（{_describe(o)}）" for o in rest]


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
                benefit_starts=offer.benefit_starts,
                benefit_ends=offer.benefit_ends,
                unclear=offer.unclear,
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

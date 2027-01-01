import argparse
import json
import os
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from app.commands.agent_flow import cmd_finish
from app.commands.extract import _extract_bank, _parse_source
from app.config import BankConfig, SourceConfig
from app.fetchers.http_fetcher import chinese_strings
from app.models import AudienceType
from app.paths import reading_path
from app.readers.page_text import page_text
from app.readers.reading import (
    Reading,
    ReadOffer,
    _amounts_in,
    _dates_in,
    _days_match,
    compare_readings,
    find_problems,
    to_parsed_fields,
)
from app.tags import tags_of

PAGE = (
    "專案期間：2026年7月2日至2027年4月1日 一元至一萬元內 10% 1萬元以內年利率10%；"
    "超過 5 萬元部分年利率 1.6%。開戶起享 6 個月。基本 0.5% 加碼 1.1%"
)


def make_offer(**changes: object) -> ReadOffer:
    values = {
        "label": "新戶",
        "audience": "new",
        "tiers": [
            {"rate_percent": 10, "up_to_twd": 10000, "quotes": ["1萬元以內年利率10%"]},
            {"rate_percent": 1.6, "up_to_twd": None, "quotes": ["超過5萬元部分年利率1.6%"]},
        ],
        "start_date": "2026-07-02",
        "end_date": "2027-04-01",
        "join_by": None,
        "date_quotes": ["2026年7月2日至2027年4月1日"],
        "benefit_days": 180,
        "benefit_period": "6 個月",
        "benefit_quote": "開戶起享6個月",
        "benefit_starts": "joined",
        "benefit_ends": "months",
        "restricted": False,
        "eligibility": None,
        "eligibility_quote": None,
        "tasks": ["開立子帳戶"],
    }
    return ReadOffer.model_validate(values | changes)


def tier(rate: float, up_to: int | None, *quotes: str) -> dict:
    return {"rate_percent": rate, "up_to_twd": up_to, "quotes": list(quotes)}


def test_verified_offer_has_no_problems() -> None:
    assert find_problems(make_offer(), PAGE) == []
    item = to_parsed_fields(Reading(offers=[make_offer()]), PAGE)[0]
    assert (item.headline_rate, item.promo_cap_amount, len(item.tiers)) == (10, 10000, 2)
    assert not item.needs_review
    assert item.source_quote


@pytest.mark.parametrize(
    "changes",
    [
        {"tiers": [tier(10, 20000, "1萬元以內年利率10%")]},
        {"tiers": [tier(9, 10000, "1萬元以內年利率10%")]},
        {"tiers": [tier(10, 10000, "網頁沒有的 1萬元 10%")]},
        {"tiers": [tier(10, 10000)]},
        {"tiers": [tier(1.6, None, "年利率1.6%"), tier(10, 10000, "1萬元以內年利率10%")]},
        {"end_date": "2027-04-02"},
        {"date_quotes": []},
        {"join_by": "2027-03-31"},
        {"start_date": "2027-04-01", "end_date": "2026-07-02"},
        {"benefit_days": 30},
        {"benefit_quote": None},
        # 有天數就要寫從哪天算、怎麼結束。
        {"benefit_starts": None},
        {"benefit_ends": None},
        {"benefit_starts": "next_day"},
        {"benefit_ends": "days"},
        {"benefit_days": None, "benefit_period": None, "benefit_quote": None},
        {"unclear": "期限前後不同", "unclear_quotes": []},
        {"unclear": "期限前後不同", "unclear_quotes": ["網頁沒有這句"]},
        {"eligibility": "2026年7月3日後開戶", "eligibility_quote": "2026年7月2日"},
    ],
)
def test_wrong_value_or_missing_quote_needs_review(changes: dict) -> None:
    offer = make_offer(**changes)
    assert find_problems(offer, PAGE)
    item = to_parsed_fields(Reading(offers=[offer]), PAGE)[0]
    assert item.needs_review
    # 沒核對過的引用不能當成官網原文顯示。
    assert item.source_quote is None


def test_base_and_bonus_rates_can_be_added() -> None:
    offer = make_offer(tiers=[tier(1.6, None, "基本0.5%加碼1.1%")])
    assert find_problems(offer, PAGE) == []


def test_dates_understand_roc_years_and_omitted_years() -> None:
    assert _dates_in("115年12月31日") == {date(2026, 12, 31)}
    assert _dates_in("2026/7/1~12/31") == {date(2026, 7, 1), date(2026, 12, 31)}
    assert _dates_in("滿 12/31 份") == set()


def test_chinese_numbers_and_neighbouring_numbers_are_understood() -> None:
    assert _amounts_in("一元至一萬元內") == {1, 10_000}
    assert _amounts_in("超過五萬元至二百萬元") == {50_000, 2_000_000}
    assert _amounts_in("300,000\n10,000元") == {300_000, 10_000}
    assert _dates_in("至2026/12/30 20:00止") == {date(2026, 12, 30)}
    assert _days_match(365, "享十二個月優惠") and not _days_match(60, "享十二個月優惠")


def test_the_example_in_the_skill_passes_its_own_checks() -> None:
    skill = Path(".agents/skills/update-rates/SKILL.md").read_text(encoding="utf-8")
    example = skill.split("```json")[1].split("```")[0]
    [offer] = Reading.model_validate_json(example).offers
    quotes = [quote for tier in offer.tiers for quote in tier.quotes] + offer.date_quotes
    page = "\n".join([*quotes, offer.benefit_quote or "", offer.eligibility_quote or ""])
    assert find_problems(offer, page) == []


def test_the_skill_tells_agents_how_to_write_optional_tasks() -> None:
    # 標籤靠「選做」這兩個字分辨（src/app/tags.py），說明沒寫，agent 就不會這樣寫。
    skill = Path(".agents/skills/update-rates/SKILL.md").read_text(encoding="utf-8")
    [example] = re.findall(r"例如「(選做：[^」]+)」", skill)
    assert tags_of(AudienceType.unclear, [example], restricted=False, review=False) == []


def test_json_source_keeps_each_chinese_text_once() -> None:
    data = {"a": json.dumps({"b": ["活存 2%", "活存 2%", "english"]}), "c": "說明"}
    assert chinese_strings(data) == ["活存 2%", "說明"]


def _write_reading(tmp_path: Path, idx: int, html: str, offers: list[ReadOffer]) -> None:
    path = reading_path(tmp_path, "bank", idx, page_text(html))
    path.write_text(Reading(offers=offers).model_dump_json(), encoding="utf-8")


def test_reading_is_reused_until_the_page_text_changes(tmp_path: Path) -> None:
    html = f"<p>{PAGE}</p>"
    same = f"<script>1</script><p>{PAGE}</p>"
    assert reading_path(tmp_path, "b", 0, page_text(html)) == reading_path(
        tmp_path, "b", 0, page_text(same)
    )
    assert reading_path(tmp_path, "b", 0, page_text(html)) != reading_path(
        tmp_path, "b", 0, page_text(html + "已更新")
    )


def test_offers_from_two_sources_do_not_overwrite_each_other(tmp_path: Path) -> None:
    for idx in (0, 1):
        html = f"<p>{PAGE}{idx}</p>"
        (tmp_path / f"bank__{idx}.html").write_text(html, encoding="utf-8")
        _write_reading(tmp_path, idx, html, [make_offer()])
    bank = BankConfig(
        bank_id="bank",
        display_name="銀行",
        account_name="帳戶",
        sources=[
            SourceConfig(url="https://a"),
            SourceConfig(url="https://b", page_url="https://c"),
        ],
    )
    offers, warnings = _extract_bank(bank=bank, raw_dir=tmp_path, readings_dir=tmp_path)
    assert warnings == []
    assert len({offer.offer_id for offer in offers}) == 2
    assert [offer.source_url for offer in offers] == ["https://a", "https://c"]


def test_offers_carry_the_time_the_page_was_downloaded(tmp_path: Path) -> None:
    page = tmp_path / "bank__0.html"
    page.write_text(PAGE, encoding="utf-8")
    _write_reading(tmp_path, 0, PAGE, [make_offer()])
    downloaded = datetime(2026, 12, 1, tzinfo=UTC)
    os.utime(page, (downloaded.timestamp(), downloaded.timestamp()))
    source = SourceConfig(url="https://a")
    bank = BankConfig(bank_id="bank", display_name="銀行", account_name="帳戶", sources=[source])
    [offer], _ = _extract_bank(bank=bank, raw_dir=tmp_path, readings_dir=tmp_path)
    assert offer.source_fetched_at == downloaded


def test_missing_or_malformed_reading_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "reading.json"

    def parse(source: SourceConfig):
        return _parse_source(source=source, html="<p>活存 1.2%</p>", label="b", reading_path=path)

    assert parse(SourceConfig()) == ([], ["b 還沒有 agent 讀取"])
    items, warnings = parse(SourceConfig(parser_id="generic_html"))
    assert items[0].headline_rate == 1.2 and "規則 parser" in warnings[0]
    path.write_text('{"offers": [{"label": "x"}]}', encoding="utf-8")
    items, warnings = parse(SourceConfig())
    assert items == [] and "格式不對" in warnings[0]


def test_finish_fails_until_every_quote_is_verified(tmp_path: Path) -> None:
    html = f"<p>{PAGE}</p>"
    (tmp_path / "bank__0.html").write_text(html, encoding="utf-8")
    banks = tmp_path / "banks.yaml"
    banks.write_text(
        "banks: [{bank_id: bank, display_name: 銀行, account_name: 帳戶, sources: [{url: 'https://a'}]}]",
        encoding="utf-8",
    )
    args = argparse.Namespace(
        settings=str(tmp_path / "none.yaml"),
        banks=str(banks),
        raw_dir=str(tmp_path),
        readings_dir=str(tmp_path),
        export_dir=str(tmp_path / "exports"),
        docs_dir=str(tmp_path / "docs"),
    )
    _write_reading(tmp_path, 0, html, [make_offer(end_date="2027-04-02")])
    assert cmd_finish(args) == 1
    _write_reading(tmp_path, 0, html, [make_offer()])
    assert cmd_finish(args) == 0
    assert (tmp_path / "docs" / "index.html").exists()


def test_minimum_balance_must_match_its_quote() -> None:
    page = PAGE + "台幣活期平均餘額 40萬"
    good = make_offer(min_balance_twd=400000, min_balance_quote="平均餘額 40萬")
    assert find_problems(good, page) == []
    assert to_parsed_fields(Reading(offers=[good]), page)[0].min_balance == 400000
    for quote in ("平均餘額 50萬", "台幣活期平均餘額", None):
        assert find_problems(make_offer(min_balance_twd=400000, min_balance_quote=quote), page)


@pytest.mark.parametrize(
    ("quote", "starts", "ends", "days", "good"),
    [
        ("開戶之次一營業日，享1個月", "next_workday", "months", 30, True),
        ("開戶之次一營業日，享1個月", "joined", "months", 30, False),
        ("開戶之次一營業日，享1個月", "next_day", "months", 30, False),
        ("最快於次營業日享1個月", "next_workday", "months", 30, True),
        ("開戶次日至次月底", "next_day", "next_month_end", 30, True),
        ("開戶次日至次月底", "joined", "next_month_end", 30, False),
        ("自次月1日起算，共計3個月", "next_month_1st", "months", 90, True),
        ("於次月 21 日起享 6 個月", "next_month_21st", "months", 180, True),
        ("於次月 21 日起享 6 個月", "next_month_1st", "months", 180, False),
        ("開戶當月21日~次月20日", "month_21st", "next_month_20th", 28, True),
        ("開戶成功日當日起算180天", "joined", "days", 180, True),
        ("開戶成功日當日起算180天", "joined", "months", 180, False),
        # 起算日和期限寫在不同地方。
        (
            "當月18日前開戶：當月21日起 … 當月19日後開戶：次月21日起 … 期間為2個月",
            *("cutoff_18th", "months", 60, True),
        ),
        ("次月21日起 … 期間為2個月", "cutoff_18th", "months", 60, False),
    ],
)
def test_start_and_end_must_say_the_same_as_the_quote(
    quote: str, starts: str, ends: str, days: int, good: bool
) -> None:
    offer = make_offer(
        benefit_quote=quote, benefit_starts=starts, benefit_ends=ends, benefit_days=days
    )
    page = PAGE + "\n".join(["", *quote.split(" … ")[::-1]])
    assert (find_problems(offer, page) == []) is good


def test_two_readings_are_compared_field_by_field() -> None:
    def differ(first: list[ReadOffer], second: list[ReadOffer]) -> list[str]:
        return compare_readings(Reading(offers=first), Reading(offers=second))

    base, old = make_offer(), make_offer(audience="existing", label="舊戶")
    # 順序和說明文字不同沒有關係。
    assert differ([base, old], [old, make_offer(label="別的名字", tasks=[])]) == []
    [text] = differ([base], [make_offer(end_date="2027-03-31", benefit_starts="next_day")])
    assert "到期日、起算日不同" in text
    assert "第二次沒有讀到" in differ([base, old], [base])[0]
    assert "第二次多讀到" in differ([base], [base, old])[0]
    # 對象不同只算一項，不會同時說「沒讀到」和「多讀到」。
    assert differ([base], [make_offer(audience="all")]) == ["「新戶」的適用對象不同"]
    rule = {"benefit_starts": "next_day", "benefit_ends": "next_month_end"}
    assert differ([make_offer(benefit_days=28, **rule)], [make_offer(**rule)]) == []
    assert "官網沒寫清楚" in differ([base], [make_offer(unclear="前後不同")])[0]


def test_a_different_second_reading_is_reported(tmp_path: Path) -> None:
    html = f"<p>{PAGE}</p>"
    _write_reading(tmp_path, 0, html, [make_offer()])
    path = reading_path(tmp_path, "bank", 0, page_text(html))
    source = SourceConfig(type="html", url="https://example.com", parser_id=None)

    def warnings() -> list[str]:
        return _parse_source(source=source, html=html, label="b", reading_path=path)[1]

    assert warnings() == []
    (tmp_path / "second").mkdir()
    _write_reading(tmp_path / "second", 0, html, [make_offer()])
    assert warnings() == []
    _write_reading(tmp_path / "second", 0, html, [])
    assert "兩次讀取不同" in warnings()[0]
    (tmp_path / "second" / path.name).write_text("{", encoding="utf-8")
    assert "格式不對" in warnings()[0]

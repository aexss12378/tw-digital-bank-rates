import argparse
import json
from datetime import date
from pathlib import Path

import pytest

from app.commands.agent_flow import cmd_finish
from app.commands.extract import _extract_bank, _parse_source
from app.config import BankConfig, SourceConfig
from app.fetchers.http_fetcher import chinese_strings
from app.paths import reading_path
from app.readers.page_text import page_text
from app.readers.reading import (
    Reading,
    ReadOffer,
    _amounts_in,
    _dates_in,
    _days_match,
    find_problems,
    to_parsed_fields,
)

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

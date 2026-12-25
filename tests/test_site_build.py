import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.models import NormalizedOffer
from app.site.build_site import SITE_DIR, _calendar, _page_data, build_site


def test_build_site_writes_index_and_json(tmp_path: Path) -> None:
    data_dir = tmp_path / "exports"
    docs_dir = tmp_path / "docs"
    data_dir.mkdir(parents=True)

    (data_dir / "latest.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-02-26T00:00:00+00:00",
                "ranking_mode": "headline_rate",
                "offers": [
                    {
                        "offer_id": "richart:richart:new_friend",
                        "bank_id": "richart",
                        "account_name": "Richart",
                        "headline_rate": 2.5,
                        "promo_cap_amount": 300000,
                        "audience_type": "new",
                        "offer_key": "new_friend",
                        "offer_label": "新朋友",
                        "promo_end_date": "2026-03-31",
                        "task_summary": "月月登入一次；<script>x</script>",
                        "notes": "test",
                        "source_url": "https://example.com",
                        "source_fetched_at": "2026-02-26T00:00:00+00:00",
                        "confidence": 0.9,
                        "status": "active",
                    }
                ],
                "recent_changes": [],
                "warnings": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (data_dir / "changes.json").write_text(
        json.dumps({"generated_at": "2026-02-26T00:00:00+00:00", "events": []}, ensure_ascii=False),
        encoding="utf-8",
    )

    index = build_site(data_dir, docs_dir)
    assert index.exists()
    assert (docs_dir / "data" / "latest.json").exists()
    assert "Richart" in index.read_text(encoding="utf-8")
    html = index.read_text(encoding="utf-8")
    assert '"up_to": 300000' in html
    assert "<script>x" not in html
    assert '"icon": "richart.png"' in html
    assert (docs_dir / "icons" / "richart.png").exists()


def _offer(bank_id: str, audience: str, rate: float | None, **extra: object) -> NormalizedOffer:
    values = {
        "offer_id": f"{bank_id}:{audience}",
        "bank_id": bank_id,
        "account_name": bank_id,
        "headline_rate": rate,
        "audience_type": audience,
        "source_url": "https://example.com",
        "source_fetched_at": "2026-12-25T00:00:00Z",
        "status": "active",
    }
    return NormalizedOffer.model_validate(values | extra)


def test_page_data_groups_offers_and_fills_in_a_single_tier() -> None:
    tiers = [{"rate": 10.0, "up_to": 10000}, {"rate": 1.6, "up_to": None}]
    offers = [
        _offer("a", "new", 2.0, promo_cap_amount=50000, promo_end_date="2027-01-31"),
        _offer("a", "existing", 10.0, tiers=tiers, benefit_days=8),
        _offer("missing", "all", None),
    ]
    [bank] = _page_data(offers, {"a": "甲銀行"}, {})
    assert bank["name"] == "甲銀行"
    assert [offer["tiers"] for offer in bank["offers"]] == [tiers, [{"rate": 2.0, "up_to": 50000}]]
    assert [offer["days"] for offer in bank["offers"]] == [8, None]
    assert [bool(offer["calendar"]) for offer in bank["offers"]] == [False, True]


def test_back_to_back_periods_with_the_same_terms_become_one_offer() -> None:
    def periods(second_rate: float, second_start: str, **first: object) -> list[tuple]:
        offers = [
            _offer("a", "all", 1.5, promo_end_date="2026-12-31", **first),
            _offer(
                "a",
                "all",
                second_rate,
                offer_id="a:next",
                promo_start_date=second_start,
                promo_end_date="2027-06-30",
            ),
        ]
        [bank] = _page_data(offers, {}, {})
        return [(offer["end"], offer["calendar"]) for offer in bank["offers"]]

    assert periods(1.5, "2027-01-01") == [("2027-06-30", "calendar/a-next.ics")]
    assert len(periods(1.4, "2027-01-01")) == 2
    assert len(periods(1.5, "2027-01-01", join_by="2026-11-30")) == 2
    assert len(periods(1.5, "2027-01-02")) == 2


def _run_logic(expression: str) -> object:
    """用 Node.js 執行網頁裡的計算，today 固定在 2026-12-25。"""
    node = shutil.which("node")
    if node is None:
        pytest.skip("沒有安裝 Node.js")
    script = (SITE_DIR / "logic.js").read_text(encoding="utf-8")
    helpers = """
    const today = "2026-12-25";
    const offer = extra => ({
      audience: "all", start: null, end: null, join_by: null, restricted: false, days: null,
      ...extra,
    });
    const flat = (rate, up_to, extra) => offer({ tiers: [{ rate, up_to }], ...extra });
    """
    result = subprocess.run(
        [node, "-e", f"{script}\n{helpers}\nconsole.log(JSON.stringify({expression}))"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_interest_uses_each_rate_only_for_its_own_tier() -> None:
    tiers = "[{rate: 10, up_to: 10000}, {rate: 2.8, up_to: 50000}, {rate: 1.6, up_to: %s}]"
    # 1 萬 × 10% + 4 萬 × 2.8% + 5 萬 × 1.6%；有上限時，超過的錢沒有利息。
    assert _run_logic(f"yearly(offer({{tiers: {tiers % 'null'}}}), 100000)") == pytest.approx(2920)
    assert _run_logic(f"yearly(offer({{tiers: {tiers % '60000'}}}), 100000)") == pytest.approx(2280)
    assert _run_logic("yearly(flat(3, 300000), 100000)") == pytest.approx(3000)


def test_short_offer_earns_only_for_its_days() -> None:
    total, monthly = _run_logic(
        "(o => [wholeTotal(o, today), monthly(o, 38888, today)])(flat(15.93, 38888, {days: 8}))"
    )
    assert total == pytest.approx(135.78, abs=0.01)
    assert monthly == pytest.approx(total)


def test_ranking_splits_long_and_short_offers_by_date() -> None:
    new, existing = _run_logic("""(() => {
      const bank = (id, ...offers) => ({ id, offers });
      const banks = [
        bank("both", flat(1.5, null), flat(16, 40000, { days: 8, audience: "new" })),
        bank("same_rate", flat(1, null), flat(1, 40000, { days: 8, audience: "new" })),
        bank("small_cap", flat(10, 10000)),
        bank("ends_in_90_days", flat(3, 300000, { end: "2027-03-24" })),
        bank("ends_in_89_days", flat(3, 300000, { end: "2027-03-23" })),
        bank("future", flat(9, null, { start: "2027-01-01" })),
        bank("ended", flat(9, null, { end: "2026-12-24" })),
        bank("too_late", flat(9, null, { join_by: "2026-12-24" })),
        bank("restricted", flat(9, null, { restricted: true })),
        bank("only_existing", flat(9, null, { audience: "existing" })),
      ];
      // 沒有名次的銀行加上問號。
      const ids = view => Object.values(rank(banks, () => view, today)).map(
        rows => rows.map(row => row.bank.id + (row.offer ? "" : "?")));
      return [ids("new"), ids("existing")];
    })()""")
    ranked = ["ends_in_90_days", "both", "same_rate", "small_cap"]
    assert new == [
        [*ranked, "future?", "ended?", "too_late?", "restricted?", "only_existing?"],
        ["ends_in_89_days", "both"],
    ]
    assert existing == [
        ["only_existing", *ranked, "future?", "ended?", "too_late?", "restricted?"],
        ["ends_in_89_days"],
    ]


def test_countdown_starts_from_the_day_the_customer_started() -> None:
    result = _run_logic("""(o => [
      daysRemaining(o, "2026-12-20", today), isUsable(o, "2026-12-20", today),
      isUsable(o, "2026-12-17", today), daysRemaining(o, null, today), isUsable(o, null, today),
    ])(flat(15, 38888, { days: 8, end: "2026-12-24" }))""")
    # 活動已停止收件，但 12/20 開始領的人可以領到 12/27。
    assert result == [2, True, False, None, False]


def test_calendar_event_is_on_the_end_date_and_lines_are_short() -> None:
    offer = _offer("a", "new", 3.5, promo_end_date="2027-04-01", source_url="https://x.tw/a,b;c")
    text = _calendar(offer, "很長的銀行名稱" * 8, datetime(2026, 12, 25, tzinfo=UTC))
    lines = text.split("\r\n")
    assert "DTSTART;VALUE=DATE:20270401" in lines
    assert "DTEND;VALUE=DATE:20270402" in lines
    assert all(len(line.encode()) <= 75 for line in lines)
    assert "a\\,b\\;c" in text.replace("\r\n ", "")

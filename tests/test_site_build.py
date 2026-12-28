import json
import math
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from app.models import DashboardPayload, NormalizedOffer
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
    # 字體跟著網頁走，沒有網路也能顯示。
    font_path = docs_dir / "fonts" / "Huninn-Regular.ttf"
    # 只留用得到的字，但網頁上的字一個都不能少。
    assert font_path.stat().st_size < 1_000_000
    with TTFont(SITE_DIR / "fonts" / font_path.name) as full, TTFont(font_path) as small:
        assert {ord(c) for c in html} & set(full.getBestCmap()) <= set(small.getBestCmap())
    assert "fonts.googleapis.com" not in html
    assert 'data-gold="2" data-silver="1">' in html
    # 放上網站的版本：不搬舊紀錄，也說明會自動更新。
    assert 'src="move.js"' in html and "每週自動更新" not in html
    online = build_site(data_dir, tmp_path / "online", online=True).read_text(encoding="utf-8")
    assert 'src="move.js"' not in online and "每週自動更新" in online
    assert '<meta name="robots" content="noindex">' in online


def test_every_bank_icon_reaches_the_page(tmp_path: Path) -> None:
    icons = {path.stem: path.name for path in (SITE_DIR / "icons").iterdir()}
    payload = DashboardPayload(
        generated_at=datetime(2026, 12, 26, tzinfo=UTC),
        offers=[_offer(bank, "all", 2.0) for bank in icons],
    )
    (tmp_path / "latest.json").write_text(payload.model_dump_json(), encoding="utf-8")
    html = build_site(tmp_path, tmp_path / "docs").read_text(encoding="utf-8")
    data = json.loads(html.split('id="data">')[1].split("</script>")[0])
    assert {bank["id"]: bank["icon"] for bank in data} == icons
    assert all((tmp_path / "docs" / "icons" / name).exists() for name in icons.values())


def test_update_date_is_when_pages_were_fetched_not_rebuilt(tmp_path: Path) -> None:
    offers = [
        _offer(bank, "all", 2.0, source_fetched_at=datetime(2026, 12, day, 1, tzinfo=UTC))
        for bank, day in (("a", 25), ("b", 24), ("c", 18))
    ]
    payload = DashboardPayload(
        generated_at=datetime(2026, 12, 28, tzinfo=UTC), ranking_mode="headline_rate", offers=offers
    )
    (tmp_path / "latest.json").write_text(payload.model_dump_json(), encoding="utf-8")
    html = build_site(tmp_path, tmp_path / "docs").read_text(encoding="utf-8")
    assert "2026/12/25 更新" in html and "2026/12/28 更新" not in html
    # 沿用舊資料的銀行，卡片上寫自己的日期；只差一天是同一次更新。
    data = html.split('id="data">')[1].split("</script>")[0]
    assert {bank["id"]: bank["kept"] for bank in json.loads(data)} == {
        "a": None,
        "b": None,
        "c": "2026-12-18",
    }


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


def test_page_shows_the_official_quote_and_when_it_was_checked() -> None:
    quote = "30萬元(含)以內固定年利率3.5%"
    # 台灣時間已經是隔天。
    offer = _offer("a", "new", 3.5, source_quote=quote, source_fetched_at="2026-12-25T17:00:00Z")
    [bank] = _page_data([offer], {}, {})
    shown = bank["offers"][0]
    assert (shown["quote"], shown["checked"]) == (quote, "2026-12-26")
    assert shown["url"] == "https://example.com"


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
    # 只有一期有的條件，合併後會被漏掉。
    for only in ({"min_balance": 400000}, {"unclear": "官網前後不同"}, {"restricted": True}):
        assert len(periods(1.5, "2027-01-01", **only)) == 2


def test_page_offers_carry_tags_and_joined_periods_get_their_own() -> None:
    first = {"task_summary": "每月刷卡 3 次", "promo_end_date": "2026-12-31"}
    later = {"offer_id": "a:next", "promo_start_date": "2027-01-01", "status": "manual_required"}

    def tags(*offers: NormalizedOffer) -> list[list[str]]:
        [bank] = _page_data(list(offers), {}, {})
        return [offer["tags"] for offer in bank["offers"]]

    a, b = _offer("a", "all", 1.5, **first), _offer("a", "all", 1.5, **later)
    assert tags(a) == [["new", "existing", "task"]]
    assert tags(b) == [["new", "existing", "review"]]
    # 任務不同還是同一個方案；合併後的標籤要和合併後的內容一致，不能只留前一期的。
    assert tags(a, b) == [["new", "existing", "task", "review"]]


def page_source() -> str:
    """樣板和所有網頁程式的原始碼，以後新增的檔案也算在內。"""
    files = [SITE_DIR / "page.html.j2", *sorted(SITE_DIR.rglob("*.js"))]
    return "\n".join(path.read_text(encoding="utf-8") for path in files)


def _run_logic(expression: str) -> object:
    """用 Node.js 執行網頁裡的計算，today 固定在 2026-12-25。"""
    node = shutil.which("node")
    if node is None:
        pytest.skip("沒有安裝 Node.js")
    script = (SITE_DIR / "logic.js").read_text(encoding="utf-8")
    helpers = """
    const today = "2026-12-25";
    // 標籤由 tags.py 決定（見 test_tags.py）；這裡寫了 tasks 就當作要做任務，不是的自己寫 tags。
    const offer = extra => ({
      audience: "all", start: null, end: null, join_by: null, restricted: false, days: null,
      tags: extra.tasks?.length ? ["task"] : [], ...extra,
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


def test_ranking_goes_by_the_rate_that_existing_customers_get() -> None:
    new, existing = _run_logic("""(() => {
      const bank = (id, ...offers) => ({ id, offers });
      const gift = (rate, extra) => flat(rate, 40000, { audience: "new", days: 8, ...extra });
      const banks = [
        bank("gift_only", gift(16)),
        bank("bigger_gift_only", gift(12, { days: 30 })),
        bank("both", flat(1.5, null), gift(16)),
        bank("weaker_gift", flat(2, null), gift(1)),
        // 前 15 萬元只有 1%，照卡片上寫的最高 8% 排。
        bank("tiered", offer({ tiers: [{ rate: 1, up_to: 150000 }, { rate: 8, up_to: 200000 }] })),
        bank("only_existing", flat(3, null, { audience: "existing" })),
        bank("future", flat(9, null, { start: "2027-01-01" })),
        bank("ended", flat(9, null, { end: "2026-12-24" })),
        bank("too_late", flat(9, null, { join_by: "2026-12-24" })),
        bank("restricted", flat(9, null, { restricted: true })),
      ];
      const show = view => rank(banks, () => view, today).map(({ bank, old, gift, soon }) =>
        [bank.id, old && topRate(old), gift && topRate(gift), soon].join());
      return [show("new"), show("existing")];
    })()""")
    top = ["tiered,8,,", "only_existing,3,,", "weaker_gift,2,,"]
    last = ["ended,,,", "too_late,,,", "restricted,,,"]
    future = "future,9,,2027-01-01"
    assert new == [
        *[*top, "both,1.5,16,"],
        *["gift_only,,16,", "bigger_gift_only,,12,", future, *last],
    ]
    # 舊戶看不到券。
    assert existing == [
        *[*top, "both,1.5,,", future],
        *["gift_only,,,", "bigger_gift_only,,,", *last],
    ]


def test_card_shows_the_rate_left_after_the_new_customer_offer_ends() -> None:
    result = _run_logic("""(() => {
      const gift = flat(10, 150000, { audience: "new", days: 28, end: "2027-01-20" });
      const now = flat(3, 400000, { audience: "existing", end: "2027-01-20" });
      const later = flat(1.5, 1e6, { audience: "existing", start: "2027-01-21" });
      const rates = (view, ...offers) => {
        const { old, gift } = rowOf({ id: "x", offers }, view, today);
        return [old && topRate(old), gift && topRate(gift)];
      };
      const friends = flat(3.4, null, { tasks: ["推薦至少1位新戶完成開戶"] });
      const choice = flat(3, null, { tasks: ["以下 2 選 1", "推薦 2 位新戶", "刷卡"] });
      return [
        // 3% 在新戶優惠結束前就停了，今天開戶的人領不到；已經是舊戶的人現在就有。
        rates("new", gift, now, later), rates("existing", gift, now, later),
        // 銀行還沒公布以後的，就寫現在的。
        rates("new", gift, { ...now, end: "2027-01-10" }),
        // 只能靠推薦好友的不算；推薦只是選項之一的算。
        rates("existing", friends, flat(1.4, null)), rates("existing", choice, flat(1.4, null)),
        // 舊戶的利率比較高但要做任務，新戶優惠還是要看得到。
        rates("new", flat(2.5, null, { audience: "new" }), flat(4, null, { tasks: ["刷卡"] })),
      ];
    })()""")
    assert result == [[1.5, 10], [3, None], [3, 10], [1.4, None], [3, None], [4, 2.5]]


def test_countdown_starts_from_the_day_the_customer_started() -> None:
    result = _run_logic("""(o => [
      daysRemaining(o, "2026-12-20", today), isUsable(o, "2026-12-20", today),
      isUsable(o, "2026-12-17", today), daysRemaining(o, null, today), isUsable(o, null, today),
    ])(flat(15, 38888, { days: 8, end: "2026-12-24" }))""")
    # 活動已停止收件，但 12/20 開始領的人可以領到 12/27。
    assert result == [2, True, False, None, False]


def test_coin_color_follows_what_the_money_really_earns() -> None:
    metals = _run_logic("""((lines, tiered) => [
      ...[2, 1.99, 1, 0.99, 0].map(rate => coinMetal(rate, lines)),
      coinMetal(realRate(tiered, 10000), lines), coinMetal(realRate(tiered, 1000000), lines),
      coinMetal(realRate(flat(2, 100000), 100000), lines),
      coinMetal(realRate(flat(2, 100000), 300000), lines),
      coinMetal(realRate(flat(2, 100000), 0), lines),
    ])({ gold: 2, silver: 1 }, offer({
      tiers: [{ rate: 10, up_to: 10000 }, { rate: 1.6, up_to: null }],
    }))""")
    assert metals[:5] == ["gold", "silver", "silver", "copper", "copper"]
    # 最高 10% 只給 1 萬元，存 100 萬平均不到 2%；存超過上限也會拉低平均。
    assert metals[5:] == ["gold", "silver", "gold", "copper", "gold"]


def test_only_a_full_coin_looks_full() -> None:
    sizes, levels = _run_logic("""[
      [50000, 100000, 100001, 300000, 500000, 1000000].map(coinRadius),
      [[0, 100], [1, 100000], [50, 100], [99, 100], [100, 100], [150, 100], [0, 0]].map(
        ([amount, goal]) => coinLevel(amount, goal)),
    ]""")
    assert sizes == [17, 17, 22, 22, 27, 33]
    assert levels == [0, 0.14, 0.5, 0.88, 1, 1, 0]


def test_thirty_accounts_become_eight_coins_without_losing_money() -> None:
    few, many = _run_logic("""[8, 30].map(n => pickCoins(Array.from({ length: n },
      (_, i) => ({ id: "b" + i, amount: i * 10000, goal: 300000 })), 8).map(
        c => [c.members.map(m => m.id), c.amount, c.goal]))""")
    # 還沒存錢的那家也有一枚空的硬幣。
    assert [coin[0] for coin in few] == [[f"b{i}"] for i in range(8)]
    *kept, others = many
    assert [coin[0] for coin in kept] == [[f"b{i}"] for i in range(29, 22, -1)]
    assert len(others[0]) == 23
    assert sum(coin[1] for coin in many) == sum(range(30)) * 10000
    assert sum(coin[2] for coin in many) == 30 * 300000


@pytest.mark.parametrize(
    "radii", [[], [17], [33, 33], [33, 27, 22, 17], [17] * 8, [33] * 8, [33, 17] * 4]
)
def test_coins_stay_inside_the_belly_and_never_overlap(radii: list[int]) -> None:
    belly = {"x": 130, "y": 126, "rx": 84, "ry": 68}
    coins = _run_logic(f"placeCoins({radii}, {json.dumps(belly)})")
    assert len(coins) == len(radii)
    for i, a in enumerate(coins):
        # 縮小時全部同比例，大小才能互相比較；手機上仍要看得到圖示。
        assert a["r"] / radii[i] == pytest.approx(coins[0]["r"] / radii[0])
        assert a["r"] >= 11
        for angle in range(0, 360, 10):
            x = (a["x"] + a["r"] * math.cos(math.radians(angle)) - belly["x"]) / belly["rx"]
            y = (a["y"] + a["r"] * math.sin(math.radians(angle)) - belly["y"]) / belly["ry"]
            assert x * x + y * y <= 1.02
        for b in coins[:i]:
            assert math.hypot(a["x"] - b["x"], a["y"] - b["y"]) >= a["r"] + b["r"]


def test_card_says_what_would_make_the_rate_misleading() -> None:
    old, gifts = _run_logic("""(show => [
      [[flat(2, 200000)], [flat(2)],
        [flat(2, null, { end: "2027-01-08" })], [flat(2, null, { end: "2027-01-09" })],
        [flat(2, null, { join_by: "2027-01-08", end: "2027-06-30" })],
        // 官網沒寫清楚的，打開卡片才看。
        [flat(2, 200000, { end: today, unclear: "?" })],
        [flat(2, 200000, { end: today, unclear: "?", tasks: ["刷卡"] })],
        [flat(2, 200000, { end: today, unclear: "?", tags: ["task", "review"] })],
        [flat(2, 200000, { end: today, tags: ["task", "review"] }), null, "2026-12-20"],
        [flat(2, 200000, { start: "2027-01-01", tasks: ["刷卡"] }), "2027-01-01"],
        // 銀行公告的下一期，現在還沒開始，不寫它的結束日。
        [flat(2, null, { start: "2027-01-02", end: "2027-01-08" })],
      ].map(([o, soon = null, kept = null]) => oldFacts(o, soon, today, kept).map(show).join("・")),
      [{ end: "2027-04-01" }, { days: 8, end: "2026-12-31" },
        { days: 8, end: "2026-12-31", tasks: ["刷卡"] },
        { days: 59 }, { days: 180 }, {}]
        .map(extra => flat(9, null, { audience: "new", ...extra }))
        .map(o => giftFacts(o, null, today).map(show).join("・")),
    ])(fact => typeof fact === "string" ? fact : `[${fact.tag}] ${fact.text}`)""")
    assert old == [
        *["20 萬", "", "[ends] 到 1/8", "", "[ends] 1/8 前"],
        *["20 萬・[ends] 到 12/25", "20 萬・[task] 任務・[ends] 到 12/25"],
        "20 萬・[review] 待人工確認・[task] 任務・[ends] 到 12/25",
        "20 萬・[kept] 12/20 的資料・[task] 任務・[ends] 到 12/25",
        *["[soon] 1/1 開始・[task] 任務", ""],
    ]
    assert gifts == [
        *["[new] 新戶・到 4/1", "[new] 新戶・8 天・[ends] 12/31 前加入"],
        "[new] 新戶・8 天・[task] 任務・[ends] 12/31 前加入",
        *["[new] 新戶・2 個月", "[new] 新戶・6 個月", "[new] 新戶"],
    ]


def test_accounts_that_need_attention_come_first() -> None:
    order = _run_logic("""careFirst([
      { id: "small", usable: true, cap: null, amount: 1, left: null, earn: 10 },
      { id: "big", usable: true, cap: 300000, amount: 300000, left: 200, earn: 900 },
      { id: "over", usable: true, cap: 100, amount: 101, left: 200, earn: 5 },
      { id: "soon", usable: true, cap: null, amount: 1, left: 30, earn: 7 },
      { id: "ended", usable: false, cap: null, amount: 1, left: -1, earn: 0 },
    ], 30).map(x => x.id)""")
    assert order == ["soon", "over", "ended", "big", "small"]


def test_amounts_are_written_the_way_people_say_them() -> None:
    # 38,888 元按「＋」到 4 萬、按「−」到 3 萬；減到 0 為止。
    assert _run_logic(
        "[[38888, 1], [38888, -1], [50000, 1], [10000, -1], [0, -1]].map(x => stepAmount(...x))"
    ) == [40000, 30000, 60000, 0, 0]
    assert _run_logic("[5000, 38888, 50000, 2000000].map(roughWan)") == [
        "5,000 元",
        "3.9 萬",
        "5 萬",
        "200 萬",
    ]
    amounts = _run_logic("[0, 1000, 9999, 38888, 1000000, 100000000, 3000000000].map(wan)")
    assert amounts == [
        "0 元", "1,000 元", "9,999 元", "38,888 元", "100 萬元", "1 億元", "30 億元",
    ]  # fmt: skip


def test_calendar_event_is_on_the_end_date_and_lines_are_short() -> None:
    offer = _offer("a", "new", 3.5, promo_end_date="2027-04-01", source_url="https://x.tw/a,b;c")
    text = _calendar(offer, "很長的銀行名稱" * 8, datetime(2026, 12, 25, tzinfo=UTC))
    lines = text.split("\r\n")
    assert "DTSTART;VALUE=DATE:20270401" in lines
    assert "DTEND;VALUE=DATE:20270402" in lines
    assert all(len(line.encode()) <= 75 for line in lines)
    assert "a\\,b\\;c" in text.replace("\r\n ", "")


def test_small_calendar_places_days_under_the_right_weekday() -> None:
    december, february, leap = _run_logic(
        '["2026-12", "2027-02", "2028-02"].map(m => (x => [x.blanks, x.days.length, x.days[0]])'
        "(monthDays(m)))"
    )
    # 2026/12/1 是星期二，2027/2/1 是星期一，2028 年是閏年。
    assert december == [2, 31, "2026-12-01"]
    assert february == [1, 28, "2027-02-01"]
    assert leap == [2, 29, "2028-02-01"]
    assert _run_logic('[moveMonth("2027-01", -1), moveMonth("2026-12", 1)]') == [
        "2026-12",
        "2027-01",
    ]


def test_page_has_no_left_accent_bar() -> None:
    assert not re.search(r"border-left|border-inline-start|border-l-|borderLeft", page_source())


def test_page_has_no_purple_blue_gradient_or_glowing_button() -> None:
    css = (Path(__file__).parents[1] / "src/app/site/page.html.j2").read_text()
    for gradient in re.findall(r"gradient\(([^;]*)", css):
        for color in re.findall(r"#([0-9a-f]{6})\b", gradient):
            red, green, blue = bytes.fromhex(color)
            assert blue <= max(red, green), f"#{color}"
    buttons = re.findall(r"^ *([^{}\n]*(?:button|\.chip|\.show-all)[^{}\n]*)\{([^}]*)\}", css, re.M)
    assert buttons
    for selector, rules in buttons:
        assert not re.search(r"shadow|blur\(", rules), selector


def test_earners_show_the_biggest_first_and_merge_the_rest() -> None:
    items = [{"id": f"b{i}", "earn": earn} for i, earn in enumerate([72, 875, 0, 375, 663])]
    assert _run_logic(f"splitEarners({json.dumps(items)}, 4).map(x => x.ids)") == [
        ["b1"], ["b4"], ["b3"], ["b0"],
    ]  # fmt: skip
    many = [{"id": f"b{i}", "earn": 100 + i} for i in range(30)]
    parts = _run_logic(f"splitEarners({json.dumps(many)}, 4)")
    assert [len(part["ids"]) for part in parts] == [1, 1, 1, 27]
    assert sum(part["earn"] for part in parts) == sum(item["earn"] for item in many)
    assert _run_logic("splitEarners([], 4)") == []


def test_next_round_is_merged_only_when_nothing_but_dates_differs() -> None:
    now = {
        "tiers": [{"rate": 10, "up_to": 150000}],
        "audience": "new",
        "end": "2027-01-20",
        "join_by": "2026-12-31",
        "tasks": ["首次開立數位帳戶"],
    }
    later = now | {"start": "2027-01-01", "end": None, "join_by": "2027-06-30"}
    candidates = [
        later,
        later | {"tiers": [{"rate": 8, "up_to": 150000}]},
        later | {"tiers": [{"rate": 10, "up_to": 100000}]},
        later | {"audience": "existing"},
        later | {"tasks": ["推薦 1 位新戶"]},
        later | {"start": "2026-12-01"},
        later | {"days": 30},
        later | {"starts": "next_day"},
    ]
    assert _run_logic(
        f"{json.dumps(candidates)}.map(o => isNextRound(o, {json.dumps(now)}, '2026-12-25'))"
    ) == [True, False, False, False, False, False, False, False]


def test_card_hides_only_conditions_that_repeat_something_else() -> None:
    tasks = [
        "首次開立New New Bank數位帳戶",
        "線上開立e財寶",
        "首次開戶並完成裝置綁定",
        "開立口袋帳戶",
        "推薦至少1位新戶完成開戶",
    ]
    assert _run_logic(f"mainTasks({{ tasks: {json.dumps(tasks)} }})") == tasks[2:]
    offers = [
        {"audience": "new", "join_by": "2026-12-31", "rule": "2026/7/1~12/31首次開立New New Bank"},
        {"audience": "all", "rule": "合庫數位存款帳戶"},
        {"audience": "new", "join_by": "2026-12-31", "rule": "從未持有任何台北富邦存款帳戶"},
        {"audience": "new", "rule": "2026年6月1日(含)後首次開立Richart帳戶"},
        {
            "audience": "new",
            "join_by": "2026-12-30",
            "rule": "2026/7/1~12/30首次開戶，6個月內未銷戶",
        },
        {
            "audience": "new",
            "join_by": "2026-12-31",
            "restricted": True,
            "rule": "2026/1/1後首次開戶",
        },
    ]
    shown = _run_logic(f"{json.dumps(offers)}.map(mainRule)")
    assert shown == [None, None, *(offer["rule"] for offer in offers[2:])]


def test_suggested_amount_stops_where_the_rate_is_no_longer_worth_it() -> None:
    cases = {
        "前面高，後面低": ([(12, 50000), (0.825, 499999), (1.125, None)], 50000, ["best"]),
        "後面才高": ([(1, 150000), (8, 200000)], 200000, ["low", "best"]),
        "後面還有 2%": ([(12, 100000), (2.1, 200000)], 200000, ["best", "good"]),
        "中間最高": ([(0.875, 50000), (2.1, 2000000), (1.6, None)], 2000000, ["low", "best"]),
        "都不到 2%": ([(1.5, 499999), (1, None)], 500000, ["best"]),
        "只有一種": ([(10, 150000)], 150000, ["best"]),
    }
    for name, (tiers, amount, tones) in cases.items():
        offer = {"tiers": [{"rate": rate, "up_to": up_to} for rate, up_to in tiers]}
        stop = _run_logic(f"stopAt({json.dumps(offer)}, 2)")
        assert stop["amount"] == amount, name
        assert [part["tone"] for part in stop["parts"]] == tones, name
    for tiers in ([(1.5, None)], [(0.8, 500000), (1.1, None)], [(1.5, 30000000)]):
        offer = {"tiers": [{"rate": rate, "up_to": up_to} for rate, up_to in tiers]}
        assert _run_logic(f"stopAt({json.dumps(offer)}, 2)") is None


def test_default_amount_is_the_suggested_one() -> None:
    amounts = _run_logic("""[
      [{ rate: 12, up_to: 50000 }, { rate: 0.825, up_to: 499999 }, { rate: 1.125, up_to: null }],
      [{ rate: 2.1, up_to: 500000 }, { rate: 1.5, up_to: 1000000 }],
      [{ rate: 1.5, up_to: 30000000 }],
      [{ rate: 1.5, up_to: null }],
    ].map(tiers => usualAmount(offer({ tiers })))""")
    assert amounts == [50000, 500000, 300000, 300000]
    # 元大：只存 5 萬元，30 天領 493 元，和泳圈裡的金額一致。
    total = _run_logic("""wholeTotal(offer({ days: 30, tiers: [
      { rate: 12, up_to: 50000 }, { rate: 0.825, up_to: 499999 }, { rate: 1.125, up_to: null },
    ] }), today)""")
    assert total == pytest.approx(493.15, abs=0.01)


def test_suggested_amount_is_never_below_what_the_bank_requires() -> None:
    result = _run_logic("""(() => {
      const tiers = [{ rate: 4, up_to: 100000 }, { rate: 1, up_to: null }];
      const strict = offer({ tiers, need: 400000 });
      const unknown = offer({ tiers: tiers.slice(0, 1), need: 400000 });
      const bank = (id, item) => ({ id, offers: [item] });
      const banks = [bank("strict", strict), bank("easy", flat(2, 100000))];
      return {
        amounts: [strict, unknown, offer({ tiers })].map(usualAmount),
        parts: stopAt(strict).parts.map(part => [part.to, part.rate]),
        unknown: stopAt(unknown).parts.at(-1).rate,
        // 放到 40 萬：10 萬領 4%，30 萬領 1%。只放 10 萬就全部只有 1%。
        yearly: [yearly(strict, 400000), yearly(strict, 100000), yearly(unknown, 100000)],
        order: rank(banks, () => "new", today).map(row => row.bank.id),
      };
    })()""")
    assert result == {
        "amounts": [400000, 400000, 100000],
        "parts": [[100000, 4], [400000, 1]],
        "unknown": None,
        "yearly": [7000, 1000, 0],
        "order": ["strict", "easy"],
    }


def test_saving_an_account_uses_what_the_card_says() -> None:
    result = _run_logic("""(() => {
      const banks = [
        { id: "yuanta", offers: [
          flat(12, 50000, { id: "y-new", audience: "new", days: 30 }),
          flat(1, null, { id: "y-old", audience: "existing" })] },
        { id: "all", offers: [flat(2, null, { id: "a" })] },
        { id: "only_old", offers: [flat(1, null, { id: "o", audience: "existing" })] },
        { id: "not_yet", offers: [
          flat(3, null, { audience: "new", start: "2027-01-01" }),
          flat(2, null, { audience: "existing", start: "2027-01-01" })] },
      ];
      const order = views => rank(banks, bank => views[bank.id] ?? "new", today)
        .map(row => [row.bank.id, row.old?.id, row.gift?.id].join()).join(" ");
      return banks.map(bank => {
        const saved = putIn(bank, "new", today), old = putIn(bank, "existing", today);
        return [saved.offer, saved.view, order({ [bank.id]: saved.view }) === order({}),
          old.offer, old.view];
      });
    })()""")
    # 後面兩個是按「我是舊戶」以後的。
    assert result == [
        ["y-new", "new", True, "y-old", "existing"],
        ["a", "new", True, "a", "existing"],
        ["o", "existing", True, "o", "existing"],
        [None, "new", True, None, "existing"],
    ]


def test_new_customer_becomes_an_existing_one_when_the_offer_ends() -> None:
    result = _run_logic("""(() => {
      const month = flat(12, 50000, { id: "n", audience: "new", days: 30, end: "2027-03-31" });
      const season = flat(3, 50000, { audience: "new", end: "2026-12-31" });
      const plain = flat(1.5, null, { id: "plain", audience: "existing" });
      const hard = flat(3, null, { id: "hard", audience: "existing", tasks: ["刷卡滿 1 萬元"] });
      const saved = started => ({ view: "new", until: newUntil(month, started) });
      return {
        until: [newUntil(month, today), newUntil(month, null), newUntil(season, null),
          newUntil(flat(1, null, { end: "2026-12-31" }), null)],
        // 12/25 是第 30 天還算新戶，第 31 天就不是。
        grown: ["2026-11-26", "2026-11-25", null].map(day => isGrown(saved(day), today)),
        existing: isGrown({ view: "existing", until: "2026-01-01" }, today),
        start: putIn({ id: "x", offers: [month] }, "new", today).start,
        // 還在新戶期、過了新戶期、過了之後拿出小豬、從沒投過。
        standing: [["x", saved(today), []], ["x", saved("2026-11-01"), []],
          ["x", undefined, ["x"]], ["x", undefined, []]].map(args => standing(...args, today)),
        // 3% 要做任務，不能當成自動就有；都要做任務時就不猜。
        after: [[plain, hard], [hard]].map(
          offers => afterNew({ id: "x", offers: [month, ...offers] }, today)?.id ?? null),
      };
    })()""")
    assert result == {
        "until": ["2027-01-23", None, "2026-12-31", None],
        "grown": [False, True, False],
        "existing": False,
        "start": "2026-12-25",
        "after": ["plain", None],
        "standing": ["new", "existing", "existing", "new"],
    }


def test_same_interest_ranks_offers_without_tasks_first() -> None:
    order = _run_logic("""(() => {
      const bank = (id, ...offers) => ({ id, offers });
      const task = { tasks: ["每月刷卡 5 筆"] };
      const banks = [
        bank("task", flat(1.5, 300000, task)),
        bank("opening_only", flat(1.5, 300000, { tasks: ["線上開立數位帳戶"], tags: [] })),
        bank("no_task", flat(1.5, null)),
        bank("task_but_more", flat(1.6, null, task)),
        bank("both", flat(1.2, null, { ...task, id: "with" }), flat(1.2, null, { id: "without" })),
      ];
      const rows = rank(banks, () => "new", today);
      return [rows.map(row => row.bank.id), rows.at(-1).old.id];
    })()""")
    assert order == [["task_but_more", "opening_only", "no_task", "task", "both"], "without"]


def test_choices_are_separated_from_what_is_required() -> None:
    cases = [
        ["以下 5 選 1，次月6日起享優惠", "刷卡", "換匯"],
        ["當月台幣平均餘額達40萬元", "再完成以下 5 選 3", "薪資轉入"],
        ["以下 4 選 1（另須把錢存入優利子帳戶）", "扣款"],
        ["每月完成以下 5 選 2", "換匯"],
        ["推薦至少1位新戶完成開戶"],
    ]
    result = _run_logic(f"{json.dumps(cases)}.map(choiceOf)")
    assert result == [
        {"required": [], "title": "5 選 1", "note": "次月6日起享優惠", "options": ["刷卡", "換匯"]},
        {
            "required": ["當月台幣平均餘額達40萬元"],
            "title": "5 選 3",
            "note": "",
            "options": ["薪資轉入"],
        },
        {"required": [], "title": "4 選 1", "note": "另須把錢存入優利子帳戶", "options": ["扣款"]},
        {"required": [], "title": "5 選 2", "note": "每月完成", "options": ["換匯"]},
        None,
    ]


def test_offer_calendar_is_always_six_weeks_so_the_page_does_not_jump() -> None:
    months = _run_logic("['2026-12', '2027-01', '2027-02'].map(monthWeeks)")
    assert isinstance(months, list)
    assert [(days[0], days[-1], len(days)) for days in months] == [
        ("2026-11-29", "2027-01-09", 42),
        ("2026-12-27", "2027-02-06", 42),
        ("2027-01-31", "2027-03-13", 42),
    ]


def test_my_money_is_due_by_the_day_i_started_not_the_campaign_end() -> None:
    days = _run_logic("""[
        lastDay(flat(12, null, { days: 30, end: "2027-03-31" }), "2026-12-09"),
        lastDay(flat(12, null, { days: 30, end: "2027-03-31" }), undefined),
        lastDay(flat(8, null, { end: "2026-12-30" }), undefined),
        daysRemaining(flat(12, null, { days: 30 }), "2026-12-09", today),
    ]""")
    # 12/25 再過 13 天就是 1/7，和存摺寫的剩餘天數一致。
    assert days == ["2027-01-07", None, "2026-12-30", 13]


def test_offer_calendar_lists_only_dates_that_need_action() -> None:
    events = _run_logic("""calendarEvents([
        { id: "mine", offers: [
            flat(2, null, { join_by: "2026-12-28" }),
            flat(3, null, { audience: "existing", start: "2027-01-01" }),
        ] },
        { id: "unknown", offers: [flat(9, null, { days: 30, end: "2026-12-31" })] },
        { id: "many", offers: [
            flat(5, null, { join_by: "2026-12-31", end: "2027-03-31" }),
            flat(10, null, { days: 30, end: "2026-12-31" }),
        ] },
        { id: "low", offers: [flat(1, null, { join_by: "2026-12-31" })] },
        { id: "ends", offers: [flat(2, null, { end: "2026-12-31" })] },
        { id: "closed", offers: [flat(2, null, { join_by: "2026-12-24", end: "2026-12-31" })] },
        { id: "staff", offers: [flat(9, null, { join_by: "2026-12-31", restricted: true })] },
        { id: "soon", offers: [flat(4, null, { start: "2027-01-01" })] },
    ], [
        { id: "mine", date: "2026-12-31", amount: 50000 },
        { id: "unknown", date: null, amount: 1000 },
        { id: "empty", date: "2026-12-30", amount: 0 },
        { id: "gone", date: "2026-12-24", amount: 1000 },
    ], bank => bank.id === "mine" ? "existing" : "new", today)""")
    assert events == [
        {
            "date": "2026-12-31",
            "due": [{"id": "mine", "amount": 50000}],
            # 同一家只列利率最高的；自己的、只寫結束日的、已截止的、限身分的都不列。
            "join": [{"id": "many", "rate": 10}, {"id": "low", "rate": 1}],
            "start": [],
        },
        {
            "date": "2027-01-01",
            "due": [],
            "join": [],
            # 自己那家的新優惠也要提醒。
            "start": [{"id": "soon", "rate": 4}, {"id": "mine", "rate": 3}],
        },
    ]


def test_money_is_split_to_where_each_dollar_earns_the_most() -> None:
    result = _run_logic(
        """(() => {
      const offer = (id, tiers, extra = {}) => ({
        id, audience: "all", tiers: tiers.map(([rate, up_to]) => ({ rate, up_to })), ...extra });
      const a = offer("a", [[10, 50000], [1, null]]), b = offer("b", [[3, 300000]]);
      const c = offer("c", [[4, 400000]], { need: 400000 }), odd = offer("odd", [[5, 38888]]);
      const go = (total, ...offers) => {
        const choices = offers.map(o => ({ id: o.id, offers: [o] }));
        const { puts, left } = splitMoney(total, choices, "2026-12-25");
        return [Object.fromEntries(Object.entries(puts).map(([id, x]) => [id, x.amount])), left];
      };
      return [go(200000, a, b), go(1000000, a, b), go(100000, c),
        go(500000, b, c), go(100000, odd), go(0, a)];
    })()"""
    )
    assert result == [
        [{"a": 50000, "b": 150000}, 0],
        # 高利率的都放滿後，剩下的放沒有上限的那家。
        [{"a": 700000, "b": 300000}, 0],
        # 錢不夠銀行的門檻，就不放那家。
        [{}, 100000],
        [{"c": 400000, "b": 100000}, 0],
        [{"odd": 38000}, 62000],
        [{}, 0],
    ]


def test_split_matches_trying_every_combination() -> None:
    gap = _run_logic(
        """(() => {
      const tiers = [
        [[12, 50000], [0.8, null]], [[3.5, 300000]], [[10, 10000], [2.8, 50000], [1.6, null]]];
      const offers = tiers.map((list, i) => ({
        id: String(i), audience: "all", tiers: list.map(([rate, up_to]) => ({ rate, up_to })) }));
      const earn = (o, amount) => monthly(o, amount, "2026-12-25");
      let worst = 0;
      for (const total of [1e4, 6e4, 2e5, 4e5, 6e5]) {
        const choices = offers.map(o => ({ id: o.id, offers: [o] }));
        const { puts } = splitMoney(total, choices, "2026-12-25");
        const got = Object.values(puts).reduce((sum, x) => sum + earn(x.offer, x.amount), 0);
        let most = 0;
        for (let x = 0; x <= total; x += 1e4) for (let y = 0; x + y <= total; y += 1e4)
          most = Math.max(most, earn(offers[0], x) + earn(offers[1], y)
            + earn(offers[2], total - x - y));
        worst = Math.max(worst, most - got);
      }
      return worst;
    })()"""
    )
    assert gap < 0.01


def test_split_prefers_offers_without_tasks_and_keeps_the_one_in_use() -> None:
    result = _run_logic(
        """(() => {
      const offer = (id, rate, tasks) => ({
        id, audience: "all", tiers: [{ rate, up_to: 1e5 }],
        tasks, tags: tasks.length ? ["task"] : [] });
      const task = offer("task", 5, ["每月刷卡"]), easy = offer("easy", 2, []);
      const ids = (offers, held) =>
        splitChoices({ id: "x", offers }, "existing", held, "2026-12-25").map(o => o.id);
      return [ids([task, easy], null), ids([task], null), ids([task, easy], task),
        [0, 1e4, 15e4, 2e6].map(noteCount)];
    })()"""
    )
    assert result == [["easy"], ["task"], ["task"], [0, 1, 3, 6]]


def test_calculator_adds_up_money_and_ignores_keys_that_make_no_sense() -> None:
    result = _run_logic(
        """(() => {
      const type = keys => keys.split(" ").reduce(pressKey, "");
      return [type("8 0"), type("0 0 5"), type("3 0 + 5 0 . 5 ="), type("+ 1 . . 5"), type("1 2 ⌫"),
        type("1 2 C"), type("="), type("3 + + 4"), type("1 00 00 00 00 00"),
        sumWan("30+"), sumWan("9999999"), sumWan("0.1+0.2") * 1e4 | 0];
    })()"""
    )
    assert result == [
        *["80", "5", "80.5", "1.5", "1", "", "", "3+4", "100000000"],
        *[30, 1000000, 3000],
    ]


def test_every_button_on_the_page_does_something() -> None:
    page = (SITE_DIR / "page.html.j2").read_text(encoding="utf-8")
    code = page_source()
    handled = {
        'data-go="': "[data-go]",
        'data-key="': '$("keys").addEventListener("click"',
    }
    for button in re.findall(r"<button\b[^>]*>", page):
        name = re.search(r'\bid="([^"]+)"', button)
        wired = f'$("{name[1]}").addEventListener("click"' if name else None
        if wired is None:
            wired = next(value for mark, value in handled.items() if mark in button)
        # 要按第二次才做的按鈕，由 sureFirst 加上動作。
        twice = f'sureFirst($("{name[1]}"), ' if name else wired
        assert wired in code or twice in code, button


def test_best_answer_opens_the_fewest_accounts_that_earn_almost_the_most() -> None:
    result = _run_logic(
        """(() => {
      const choice = (id, rate, up_to, owned = false) => ({
        id, owned, offers: [{ id, audience: "all", tiers: [{ rate, up_to }] }] });
      const go = (total, ...choices) => {
        const x = bestAnswer(splitPlans(total, choices, "2026-12-26"));
        return x && [x.count, Object.keys(x.puts).sort().join()];
      };
      const big = choice("big", 3, 1e6), good = choice("good", 10, 5e4);
      const tiny = choice("tiny", 10, 5e3), mine = choice("mine", 2, 1e6, true);
      return [go(3e5, big, good, tiny), go(3e5, big), go(3e5, big, tiny), go(3e5, big, mine),
        go(3e5, mine), go(0, big), go(3e5)];
    })()"""
    )
    assert result == [
        [2, "big,good"],
        [1, "big"],
        # 多開一家只多一點點，就停在 1 家。
        [1, "big"],
        [1, "big"],
        # 已經有的帳戶不用再開。
        [0, "mine"],
        None,
        None,
    ]


def test_no_animation_keeps_running_while_nobody_is_doing_anything() -> None:
    # 一直重複的動畫會讓打開的網頁持續占用 CPU。
    code = page_source()
    assert "infinite" not in code
    assert "setInterval" not in code


def test_offers_below_the_line_are_left_out_until_asked_for() -> None:
    result = _run_logic("""(() => {
      const offer = rate => rate === null ? null : { tiers: [{ rate, up_to: null }] };
      const row = (id, rate) => ({ id, shown: offer(rate) });
      const ids = (rows, most) => topRows(rows, most, 2).map(x => x.id);
      return [ids([row("a", 3), row("b", 1.99), row("c", 2), row("d", null), row("e", 5)], 10),
        ids([row("a", 3), row("b", 1), row("c", 2), row("e", 5)], 2),
        ids([row("a", 1), row("b", null)], 10), ids([], 10)];
    })()""")
    assert result == [["a", "c", "e"], ["a", "c"], ["a", "b"], []]


def test_button_says_what_is_folded_away() -> None:
    result = _run_logic("""(() => {
      const row = rate => ({ shown: rate === null ? null : { tiers: [{ rate, up_to: null }] } });
      return [[1.5], [1.5, 1.88], [1.5, 3], [1.5, null]].map(x => restText(x.map(row), 2));
    })()""")
    assert result == ["不到 2% 的 1 家", "不到 2% 的 2 家", "還有 2 家", "還有 2 家"]


def test_shapes_shared_by_other_pictures_are_not_inside_the_pig_that_phones_hide() -> None:
    template = (SITE_DIR / "page.html.j2").read_text(encoding="utf-8")
    pig = template[template.index('id="pig"') :]
    assert "<clipPath" not in pig[: pig.index('<symbol id="pig-back"')]
    clips = template[template.index('<svg class="clips"') :]
    clips = clips[: clips.index("</svg>")]
    assert template.count("<clipPath") == clips.count("<clipPath")
    for name in ("belly", "round", "above-slot"):
        assert f'<clipPath id="{name}">' in clips


def test_a_rate_is_written_the_same_way_everywhere() -> None:
    rates = _run_logic("[16.8, 12, 2.1, 2.055, 0.875, 10].map(percent)")
    assert rates == ["16.8", "12", "2.1", "2.055", "0.875", "10"]
    offer = _offer("a", "new", 2.055, promo_end_date="2027-04-01")
    assert " 2.055% " in _calendar(offer, "土銀", datetime(2026, 12, 25, tzinfo=UTC))

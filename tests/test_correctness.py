"""到期日和分錢算得對不對。盡量用銀行官網自己的範例，或把所有放法試過一遍當標準答案。"""

import json

import pytest
from test_site_build import _run_logic


def _period(starts: str, ends: str, days: int, joined: str) -> list[str]:
    offer = json.dumps({"starts": starts, "ends": ends, "days": days})
    return _run_logic(f"(o => [firstDay(o, '{joined}'), finalDay(o, '{joined}')])({offer})")


@pytest.mark.parametrize(
    ("rule", "joined", "first", "last"),
    [
        # 富邦官網範例：115/6/1 開戶，115/6/1-115/11/27；115/1/23 開戶，115/1/23-115/7/21。
        (("joined", "days", 180), "2026-06-01", "2026-06-01", "2026-11-27"),
        (("joined", "days", 180), "2026-01-23", "2026-01-23", "2026-07-21"),
        # New New Bank 官網範例：115/7/15 開戶，結算 7/21~8/20，8/21 起是舊戶。
        (("month_21st", "next_month_20th", 28), "2026-07-15", "2026-07-21", "2026-08-20"),
        # 將來銀行官網範例：7/21 使用券，加息 7/21 到 7/28。
        (("joined", "days", 8), "2026-07-21", "2026-07-21", "2026-07-28"),
    ],
)
def test_dates_match_the_examples_on_bank_websites(
    rule: tuple[str, str, int], joined: str, first: str, last: str
) -> None:
    assert _period(*rule, joined) == [first, last]


@pytest.mark.parametrize(
    ("rule", "joined", "first", "last"),
    [
        # 次一營業日：平日、星期五、星期六、星期日。
        (("next_workday", "months", 30), "2026-12-22", "2026-12-23", "2027-01-22"),
        # 國定假日：12/25 接週末、元旦接週末、春節連假。
        (("next_workday", "months", 30), "2026-12-24", "2026-12-28", "2027-01-27"),
        (("next_workday", "months", 30), "2026-12-31", "2027-01-04", "2027-02-03"),
        (("next_workday", "months", 30), "2027-02-03", "2027-02-11", "2027-03-10"),
        (("next_workday", "months", 30), "2026-12-25", "2026-12-28", "2027-01-27"),
        (("next_workday", "months", 30), "2026-12-26", "2026-12-28", "2027-01-27"),
        (("next_workday", "months", 30), "2026-12-27", "2026-12-28", "2027-01-27"),
        # 18 日和 19 日的分界，以及跨年。
        (("cutoff_18th", "months", 60), "2027-01-18", "2027-01-21", "2027-03-20"),
        (("cutoff_18th", "months", 60), "2027-01-19", "2027-02-21", "2027-04-20"),
        (("cutoff_18th", "months", 60), "2027-12-19", "2028-01-21", "2028-03-20"),
        # 20 日、21 日和月底開戶。
        (("month_21st", "next_month_20th", 28), "2026-07-20", "2026-07-21", "2026-08-20"),
        (("month_21st", "next_month_20th", 28), "2026-07-21", "2026-07-21", "2026-08-20"),
        (("month_21st", "next_month_20th", 28), "2026-12-31", "2026-12-31", "2027-01-20"),
        (("next_month_21st", "months", 180), "2026-12-31", "2027-01-21", "2027-07-20"),
        # 次月 1 日：12 月開戶跨年；1 月底開戶遇到 2 月。
        (("next_month_1st", "months", 90), "2026-12-26", "2027-01-01", "2027-03-31"),
        (("next_month_1st", "months", 90), "2027-01-31", "2027-02-01", "2027-04-30"),
        # 次月底：平年、閏年、年底。
        (("next_day", "next_month_end", 30), "2027-01-31", "2027-02-01", "2027-02-28"),
        (("next_day", "next_month_end", 30), "2028-01-30", "2028-01-31", "2028-02-29"),
        (("joined", "next_month_end", 30), "2026-12-26", "2026-12-26", "2027-01-31"),
        # 一個月：下個月沒有同一天就到月底。
        (("joined", "months", 30), "2026-10-01", "2026-10-01", "2026-10-31"),
        (("joined", "months", 30), "2027-01-31", "2027-01-31", "2027-02-28"),
        (("joined", "months", 30), "2027-03-31", "2027-03-31", "2027-04-30"),
        (("joined", "months", 365), "2028-02-29", "2028-02-29", "2029-02-28"),
    ],
)
def test_dates_at_weekends_month_ends_and_new_year(
    rule: tuple[str, str, int], joined: str, first: str, last: str
) -> None:
    assert _period(*rule, joined) == [first, last]


def test_interest_matches_the_examples_on_bank_websites() -> None:
    yuanta, dawho = _run_logic("""[
      yearly(offer({ tiers: [{ rate: 12, up_to: 50000 }, { rate: .825, up_to: 499999 }] }),
        150000) * 30 / YEAR,
      yearly(flat(1.5, 300000), 300000) * 20 / YEAR,
    ]""")
    # 元大：15 萬元存滿 1 個月共 561 元。永豐：30 萬元、1.5%、20 天是 247 元。
    assert [round(yuanta), round(dawho)] == [561, 247]


def test_a_three_month_offer_does_not_change_place_because_of_february() -> None:
    result = _run_logic("""(o => [lengthOf(o, "2027-01-15"), isLong(o, "2027-01-15"),
      lengthOf(o, "2026-12-26"), isLong(o, "2026-12-26")])(
      flat(2.5, 1e5, { days: 90, starts: "next_month_1st", ends: "months" }))""")
    assert result == [89, True, 90, True]


def test_time_left_counts_to_the_real_last_day() -> None:
    result = _run_logic("""(o => [
      daysRemaining(o, "2026-12-26", "2027-01-31"), isUsable(o, "2026-12-26", "2027-01-31"),
      isUsable(o, "2026-12-26", "2027-02-01"), newUntil(o, "2026-12-26"),
      isGrown({ view: "new", until: "2027-01-31" }, "2027-01-31"),
      isGrown({ view: "new", until: "2027-01-31" }, "2027-02-01"),
    ])(flat(10, 1e4, { audience: "new", days: 30, starts: "next_day", ends: "next_month_end" }))""")
    # 最後一天還領得到，隔天才變成舊戶。
    assert result == [0, True, False, "2027-01-31", False, True]


def test_calculator_never_suggests_unclear_or_unchecked_offers() -> None:
    result = _run_logic("""(() => {
      const make = (id, rate, extra) => ({ id, ...flat(rate, 1e5, { tasks: [], ...extra }) });
      const sure = make("sure", 2), vague = make("vague", 9, { unclear: "官網前後不同" });
      const raw = make("raw", 9, { review: true });
      const ids = (offers, held) =>
        splitChoices({ id: "x", offers }, "new", held, today).map(o => o.id);
      return [ids([vague, raw, sure], null), ids([vague, raw], null), ids([vague, sure], vague)];
    })()""")
    # 已經在用的還是照算。
    assert result == [["sure"], [], ["vague"]]


RANDOM_BANKS = """
  let seed = 7;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const pick = list => list[Math.floor(random() * list.length)];
  // 包括後段利率比較高、有餘額門檻、只有幾天、沒有上限的。
  const kinds = [
    () => [[pick([12, 10, 8]), pick([1e4, 5e4, 1e5])], [pick([.8, 1.6, 2.1]), pick([2e5, null])]],
    () => [[1, 15e4], [8, 2e5]], () => [[pick([3.5, 3, 2.5, 1.9]), pick([1e5, 15e4, 3e5])]],
    () => [[pick([1.4, 1.5]), null]],
  ];
  const bank = i => ({ id: `b${i}`, owned: random() < .25, offers: [offer({
    tiers: pick(kinds)().map(([rate, up_to]) => ({ rate, up_to })),
    days: pick([null, null, 8, 30]), need: null })] });
  const needy = b => (random() < .15 && (b.offers[0].need = 2e5), b);
  const earn = puts => earnOf(puts, today);
"""


def test_split_is_never_worse_than_trying_every_amount() -> None:
    cases, worst, lost = _run_logic(f"""(() => {{
      {RANDOM_BANKS}
      let worst = 0, lost = 0, cases = 0;
      for (; cases < 500; cases++) {{
        const banks = Array.from({{ length: 1 + cases % 9 }}, (_, i) => needy(bank(i)));
        const units = 1 + Math.floor(random() * 80);
        let most = Array(units + 1).fill(0);
        for (const {{ offers: [o] }} of banks) most = most.map((_, total) => {{
          let top = 0;
          for (let k = 0; k <= total; k++)
            top = Math.max(top, most[total - k] + monthly(o, k * 1e4, today));
          return top;
        }});
        const {{ puts, left }} = splitMoney(units * 1e4, banks, today);
        worst = Math.max(worst, most[units] - earn(puts));
        const put = Object.values(puts).reduce((sum, x) => sum + x.amount, 0);
        if (Math.abs(put + left - units * 1e4) > 1e-6 || left < 0) lost++;
      }}
      return [cases, worst, lost];
    }})()""")
    assert cases == 500
    assert worst < 1
    # 放進去的加上剩下的，一定等於原本的錢。
    assert lost == 0


def test_best_banks_are_found_for_every_number_of_accounts() -> None:
    checked, worst = _run_logic(f"""(() => {{
      {RANDOM_BANKS}
      let worst = 0, checked = 0;
      for (let round = 0; round < 60; round++) {{
        const banks = Array.from({{ length: 7 }}, (_, i) => bank(i));
        const total = Math.round(random() * 12e5), fresh = banks.filter(b => !b.owned), best = {{}};
        for (let mask = 0; mask < 1 << fresh.length; mask++) {{
          const opened = fresh.filter((_, i) => mask >> i & 1);
          const {{ puts }} = splitMoney(total, [...banks.filter(b => b.owned), ...opened], today);
          const count = opened.filter(b => puts[b.id]).length;
          best[count] = Math.max(best[count] ?? 0, earn(puts));
        }}
        for (const x of splitPlans(total, banks, today)) {{
          checked++;
          worst = Math.max(worst, best[x.count] - x.earn);
        }}
      }}
      return [checked, worst];
    }})()""")
    assert checked > 100
    assert worst < 1


def test_split_handles_tiny_odd_and_huge_amounts() -> None:
    result = _run_logic("""(() => {
      const list = [{ id: "a", offers: [flat(3, 38888)] }, { id: "b", offers: [flat(1, null)] }];
      return [0, 1, 999, 38888, 123456, 1e10].map(total => {
        const { puts, left } = splitMoney(total, list, today);
        return [puts.a?.amount ?? 0, puts.b?.amount ?? 0, left];
      });
    })()""")
    assert result == [
        [0, 0, 0],
        [1, 0, 0],
        [999, 0, 0],
        [38000, 888, 0],
        [38000, 85456, 0],
        [38000, 9999962000, 0],
    ]


def test_the_newer_record_wins_when_moving_from_the_old_file() -> None:
    result = _run_logic("""[
      newerRecord({ at: 0 }, { at: 5, from: "file" }), newerRecord({ at: 9 }, { at: 5 }),
      newerRecord({ at: 5 }, { at: 5, from: "file" }), newerRecord({ at: 9 }, null),
      newerRecord({}, { at: 5, from: "file" }), newerRecord({ at: 9 }, { at: "x" }),
    ]""")
    assert result == [
        {"at": 5, "from": "file"},
        {"at": 9},
        {"at": 5},
        {"at": 9},
        {"at": 5, "from": "file"},
        {"at": 9},
    ]


def test_backup_file_is_checked_before_it_replaces_anything() -> None:
    good = {
        "accounts": {"yuanta": {"view": "new", "amount": 50000}, "ubot": {"amount": None}},
        "past": ["ubot"],
        "plan": {"total": 800000, "banks": ["yuanta"], "fresh": [], "skip": []},
    }
    bad = [
        "",
        "{壞掉",
        "null",
        "[]",
        "{}",
        '{"accounts": [], "past": []}',
        '{"accounts": {"yuanta": null}, "past": []}',
        '{"accounts": {"yuanta": {"amount": -1}}, "past": []}',
        '{"accounts": {"yuanta": {"amount": "5"}}, "past": []}',
        '{"accounts": {}, "past": [1]}',
        '{"accounts": {}, "past": [], "plan": {"banks": "yuanta"}}',
    ]
    texts = json.dumps([json.dumps(good), *bad])
    result = _run_logic(f"{texts}.map(readBackup)")
    assert result == [good] + [None] * len(bad)

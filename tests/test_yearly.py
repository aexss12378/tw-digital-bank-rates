"""程式沒有改，時間到了也會沒過的檢查。

所以不放進 scripts/check.sh，免得擋住每週的利率更新；.github/workflows/update.yml 會在
網頁發布以後才執行，沒過時 GitHub 會寄信。
"""

from datetime import date

from test_correctness import _run_logic


def test_holidays_are_filled_in_before_the_year_starts() -> None:
    # 人事行政總處年中就會公布下一年；12 月還沒補，元旦後的到期日就會算錯。
    today = date.today()
    needed = today.year + (today.month == 12)
    assert _run_logic(f"[...HOLIDAYS].some(day => day.startsWith('{needed}'))"), (
        f"logic.js 的 HOLIDAYS 要補上 {needed} 年，資料在 https://data.gov.tw/dataset/14718"
    )

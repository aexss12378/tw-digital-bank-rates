from app.models import AudienceType
from app.parsers.banks import parse_bank_html_many


def test_rakuten_accessibility_rateboard_parser_extracts_demand_savings_rate() -> None:
    html = """
    <html><body>
      <h2 class="page-title">臺幣利率看板</h2>
      <h3 class="panel-title">存款利率
        <p class="txt">利率單位：年息 %｜資料日：2026年02月26日</p>
      </h3>
      <table>
        <tr><th>類別</th><th>利率</th></tr>
        <tr><td>活期儲蓄存款</td><td class="rt">0.6500%</td></tr>
        <tr><td>7天優存</td><td class="rt">0.8600%</td></tr>
      </table>
    </body></html>
    """
    results = parse_bank_html_many("rakuten_accessibility_twd_rateboard", html)
    assert len(results) == 1
    parsed = results[0]

    assert parsed.headline_rate == 0.65
    assert parsed.announcement_date is not None
    assert parsed.announcement_date.isoformat() == "2026-02-26"
    assert parsed.offer_label == "活期儲蓄存款牌告"
    assert parsed.audience_type == AudienceType.all
    assert parsed.task_summary is not None
    assert "牌告" in parsed.task_summary


def test_rakuten_main_home_parser_extracts_rate_and_cap() -> None:
    html = """
    <html><body>
      <h1>樂天國際銀行</h1>
      <p>新戶最高 3.0% 高利活儲</p>
      <p>新臺幣 30 萬元以內</p>
    </body></html>
    """
    results = parse_bank_html_many("rakuten_main_home", html)
    assert len(results) == 1
    parsed = results[0]

    assert parsed.headline_rate == 3.0
    assert parsed.promo_cap_amount == 300000
    assert parsed.offer_label == "主站首頁摘要"
    assert parsed.audience_type == AudienceType.all

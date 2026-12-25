from app.models import AudienceType
from app.parsers.banks import parse_bank_html_many


def test_dawho_home_parser_extracts_rate_cap_and_condition() -> None:
    html = """
    <html><body>
      <h1>新世代 VIP 數位帳戶</h1>
      <p>交割戶仍享最高 1.5%活儲優利</p>
      <div>1.5%</div>
      <div>新臺幣活儲30萬以內年利率</div>
      <a href="/deposit">完整存款優惠</a>
    </body></html>
    """
    results = parse_bank_html_many("dawho_home", html)
    assert len(results) == 1
    parsed = results[0]

    assert parsed.headline_rate == 1.5
    assert parsed.promo_cap_amount == 300000
    assert parsed.promo_end_date is None
    assert parsed.task_summary is not None
    assert "交割戶" in parsed.task_summary
    assert parsed.audience_type == AudienceType.all

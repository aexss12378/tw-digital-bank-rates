from app.parsers.banks import parse_bank_html_many


def test_richart_discount_parser_extracts_new_and_existing_offers() -> None:
    html = """
    <html><body>
      <div>2026/01/06 - 2026/07/01</div>
      <h1>2026年Q1-Q2Richart優利子帳戶存款專案</h1>
      <p>七、專案內容</p>
      <p>完成新朋友任務 固定年利率3.5%</p>
      <p>可於新臺幣10萬元（含）以內/新臺幣30萬元（含）以內固定年利率3.5%</p>
      <p>完成任一好朋友任務 固定年利率1.8%</p>
      <p>(1)任務一(新臺幣存滿額)</p>
      <p>(2)任務二(外幣存滿額)</p>
      <p>(3)任務三(預約定期定額存股)</p>
    </body></html>
    """
    parsed_list = parse_bank_html_many("richart_discount", html)
    assert len(parsed_list) == 2

    by_key = {item.offer_key: item for item in parsed_list}
    new_offer = by_key["new_friend"]
    existing_offer = by_key["existing_friend"]

    assert new_offer.headline_rate == 3.5
    assert new_offer.promo_cap_amount == 300000
    assert new_offer.offer_label == "新朋友"
    assert new_offer.promo_end_date is not None
    assert new_offer.promo_end_date.isoformat() == "2026-07-01"

    assert existing_offer.headline_rate == 1.8
    assert existing_offer.promo_cap_amount == 300000
    assert existing_offer.offer_label == "好朋友"
    assert existing_offer.task_summary is not None
    assert "新臺幣存滿額" in existing_offer.task_summary
    assert "外幣存滿額" in existing_offer.task_summary


def test_richart_uses_each_audience_own_cap() -> None:
    html = (
        "<p>專案內容 100萬元(含)以內 逾100萬元 完成新朋友任務，"
        "享新臺幣30萬元(含)以內固定年利率3.5%。"
        "完成任一好朋友任務，可於新臺幣100萬元(含)以內享有固定年利率1.8%。</p>"
    )
    caps = [item.promo_cap_amount for item in parse_bank_html_many("richart_discount", html)]
    assert caps == [300000, 1000000]

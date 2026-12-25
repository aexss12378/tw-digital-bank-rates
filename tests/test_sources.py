import argparse
import json
import os
import time
from pathlib import Path

import pytest

from app.commands import fetch
from app.commands.agent_flow import cmd_prepare
from app.commands.extract import cmd_extract
from app.fetchers.http_fetcher import HttpFetcher, find_posted_rate, text_to_html
from app.readers.page_text import page_text

HEAD = "1151224,0050000,臺灣土地銀行　　　"
RATES = "\n".join(
    [
        "0資料日期,1金融機構代號,2金融機構名稱",
        f"{HEAD},20,活期儲蓄存款　,00000,00000,　,00000,一般　,1151221,0000,00000,00905",
        f"{HEAD},40,定期儲蓄存款　,00360,00389,１年　,00003,3佰萬,1151221,0000,00960,00960",
        f"{HEAD},40,定期儲蓄存款　,00360,00389,１年　,00000,一般　,1151221,0000,01850,01840",
    ]
)
PAGE = "測試銀行數位帳戶優惠活存\n按一年期一般機動利率 + 0.215% 計息 <10萬元以內>\n" + "說明" * 50


def test_posted_rate_uses_the_general_floating_rate() -> None:
    assert find_posted_rate(RATES, "臺灣土地銀行", "定期儲蓄存款一年期") == 1.84
    assert find_posted_rate(RATES, "臺灣土地銀行", "活期儲蓄存款") == 0.905
    with pytest.raises(ValueError, match="找不到"):
        find_posted_rate(RATES, "別家銀行", "活期儲蓄存款")


def test_text_survives_the_html_round_trip() -> None:
    assert page_text(text_to_html("<10萬元以內> & 其他\n第二行")) == "<10萬元以內> & 其他\n第二行"


@pytest.fixture
def args(tmp_path: Path) -> argparse.Namespace:
    banks = tmp_path / "banks.yaml"
    banks.write_text(
        """
banks:
  - bank_id: demo
    display_name: 測試銀行
    account_name: 測試帳戶
    sources:
      - url: "https://bank.example/offer"
        type: browser
        must_contain: "優惠活存"
        posted_rate: {bank: 臺灣土地銀行, kind: 定期儲蓄存款一年期}
""",
        encoding="utf-8",
    )
    (tmp_path / "settings.yaml").write_text("{}", encoding="utf-8")
    dirs = {f"{n}_dir": str(tmp_path / n) for n in ("raw", "pages", "readings", "browser")}
    return argparse.Namespace(
        settings=str(tmp_path / "settings.yaml"),
        banks=str(banks),
        export_dir=str(tmp_path / "exports"),
        timeout=1.0,
        **dirs,
    )


def test_browser_source_asks_for_the_page_then_uses_the_saved_text(
    args: argparse.Namespace,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    init = HttpFetcher.__init__

    def with_rates(self: HttpFetcher, timeout_seconds: float = 20.0) -> None:
        init(self, timeout_seconds)
        self._posted_rates = RATES

    monkeypatch.setattr(HttpFetcher, "__init__", with_rates)
    saved = tmp_path / "browser" / "demo__0.txt"

    # 還沒存：列出要打開的網頁；直接 finish 也只是略過，不算錯誤。
    assert cmd_prepare(args) == 0
    out = capsys.readouterr().out
    assert "https://bank.example/offer" in out and str(saved) in out
    assert cmd_extract(args) == 0
    latest = json.loads((tmp_path / "exports" / "latest.json").read_text(encoding="utf-8"))
    assert latest["offers"] == [] and latest["warnings"] == []

    # 存好了：文字連同中央銀行的利率一起交給 agent 讀。
    saved.write_text(PAGE, encoding="utf-8")
    assert cmd_prepare(args) == 0
    text = (tmp_path / "pages" / "demo__0.txt").read_text(encoding="utf-8")
    assert "<10萬元以內>" in text and "臺灣土地銀行定期儲蓄存款一年期一般機動利率 1.840%" in text

    # 超過一天：要求重新打開。
    old = time.time() - fetch.BROWSER_TEXT_MAX_AGE_SECONDS - 60
    os.utime(saved, (old, old))
    capsys.readouterr()
    assert cmd_prepare(args) == 0
    assert "要用瀏覽器打開" in capsys.readouterr().out

    # 存錯網頁：不能拿來用。
    saved.write_text("登入頁" * 60, encoding="utf-8")
    assert cmd_prepare(args) == 0
    assert "抓不到" in capsys.readouterr().out

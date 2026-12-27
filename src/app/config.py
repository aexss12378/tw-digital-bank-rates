from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

# browser：程式讀不到，由 agent 或使用者用真正的瀏覽器打開，再把文字存下來。
SUPPORTED_SOURCE_TYPES = ("html", "json", "pdf", "browser")


class PostedRateConfig(BaseModel):
    """官網只寫「牌告利率加碼多少」時，從中央銀行的公開資料補上目前的牌告利率。"""

    model_config = ConfigDict(extra="forbid")

    # 中央銀行資料裡的銀行全名，例如「臺灣土地銀行」。
    bank: str
    kind: Literal["活期儲蓄存款", "定期儲蓄存款一年期"]


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = ""
    # 抓的是資料介面（json）時，page_url 填給人看的官網網址。
    page_url: str | None = None
    type: str = "html"
    # 網頁一定會有的字；找不到代表抓到攔截頁或網址已經換了內容。
    must_contain: str | None = None
    posted_rate: PostedRateConfig | None = None
    official: bool = True
    priority: int = 1
    # 沒有填就只由 agent 讀，不套用規則 parser。
    parser_id: str | None = None


class BankConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bank_id: str
    display_name: str
    account_name: str
    enabled: bool = True
    sources: list[SourceConfig] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None


class GitHubSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo: str = "owner/repo"
    create_issue_on_low_confidence: bool = True


class LineNotifySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    user_id: str | None = None


class NotifySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    line: LineNotifySettings = Field(default_factory=LineNotifySettings)


class UserPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capital_range: str = "10-50萬"
    max_accounts: str = "2-3"


class CoinRates(BaseModel):
    """小豬裡的硬幣：年利率（%）至少多少算金幣、銀幣，再低的是銅幣。"""

    model_config = ConfigDict(extra="forbid")

    gold: float = 2
    silver: float = 1


class AppSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: str = "Asia/Taipei"
    ranking_mode: str = "headline_rate"
    review_threshold: float = 0.8
    github: GitHubSettings = Field(default_factory=GitHubSettings)
    notify: NotifySettings = Field(default_factory=NotifySettings)
    coin_rates: CoinRates = Field(default_factory=CoinRates)
    user_preferences: UserPreferences = Field(default_factory=UserPreferences)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML root must be a mapping: {path}")
    return data


def load_banks_config(path: Path) -> list[BankConfig]:
    data = _read_yaml(path)
    banks_raw = data.get("banks", [])
    if not isinstance(banks_raw, list):
        raise ValueError(f"`banks` must be a list in {path}")
    return [BankConfig.model_validate(item) for item in banks_raw]


def load_settings(path: Path, fallback_example: Path | None = None) -> AppSettings:
    if path.exists():
        data = _read_yaml(path)
        return AppSettings.model_validate(data)
    if fallback_example and fallback_example.exists():
        data = _read_yaml(fallback_example)
        return AppSettings.model_validate(data)
    return AppSettings()

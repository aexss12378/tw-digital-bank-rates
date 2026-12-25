from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


class OfferStatus(StrEnum):
    active = "active"
    expired = "expired"
    unclear = "unclear"
    manual_required = "manual_required"


class ChangeType(StrEnum):
    rate = "rate"
    cap = "cap"
    benefit_period = "benefit_period"
    task = "task"
    start_date = "start_date"
    end_date = "end_date"
    new_offer = "new_offer"
    removed_offer = "removed_offer"


class AudienceType(StrEnum):
    new = "new"
    existing = "existing"
    all = "all"
    unclear = "unclear"


class RateTier(BaseModel):
    """存款中的一段：從上一段的上限到 up_to 元，這一段適用 rate。up_to 是 null 代表沒有上限。"""

    model_config = ConfigDict(extra="forbid")

    rate: float
    up_to: int | None = None


class RawOfferCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline_rate: float | None = None
    promo_cap_amount: int | None = None
    audience_type: AudienceType = AudienceType.unclear
    offer_key: str | None = None
    offer_label: str | None = None
    announcement_date: date | None = None
    tiers: list[RateTier] = Field(default_factory=list)
    promo_start_date: date | None = None
    promo_end_date: date | None = None
    # 最晚哪一天加入還來得及；和優惠利率的最後一天不一定相同。
    join_by: date | None = None
    # 只有特定年齡、收入或身分的人能用。
    restricted: bool = False
    eligibility: str | None = None
    benefit_period: str | None = None
    benefit_days: int | None = None
    # 從哪天開始算、怎麼結束；值的意思寫在 readers/reading.py。
    benefit_starts: str | None = None
    benefit_ends: str | None = None
    # 官網自己沒寫清楚的地方。有寫就不拿來推薦。
    unclear: str | None = None
    # 帳戶裡至少要放多少錢才拿得到這個利率。
    min_balance: int | None = None
    task_summary: str | None = None
    notes: str | None = None
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    source_snippet: str | None = None
    source_quote: str | None = None
    needs_review: bool = False


class NormalizedOffer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offer_id: str
    bank_id: str
    account_name: str
    headline_rate: float | None = None
    promo_cap_amount: int | None = None
    audience_type: AudienceType = AudienceType.unclear
    offer_key: str | None = None
    offer_label: str | None = None
    announcement_date: date | None = None
    tiers: list[RateTier] = Field(default_factory=list)
    promo_start_date: date | None = None
    promo_end_date: date | None = None
    # 最晚哪一天加入還來得及；和優惠利率的最後一天不一定相同。
    join_by: date | None = None
    # 只有特定年齡、收入或身分的人能用。
    restricted: bool = False
    eligibility: str | None = None
    benefit_period: str | None = None
    benefit_days: int | None = None
    # 從哪天開始算、怎麼結束；值的意思寫在 readers/reading.py。
    benefit_starts: str | None = None
    benefit_ends: str | None = None
    # 官網自己沒寫清楚的地方。有寫就不拿來推薦。
    unclear: str | None = None
    # 帳戶裡至少要放多少錢才拿得到這個利率。
    min_balance: int | None = None
    task_summary: str | None = None
    notes: str | None = None
    source_url: str
    source_fetched_at: datetime
    # 官網上寫著最高利率的那句原文；只有核對過才填。
    source_quote: str | None = None
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    status: OfferStatus = OfferStatus.unclear


class ChangeEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    offer_id: str
    detected_at: datetime
    change_type: ChangeType
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
    severity: str = "medium"
    review_required: bool = False


class DashboardPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_at: datetime
    ranking_mode: str = "headline_rate"
    offers: list[NormalizedOffer] = Field(default_factory=list)
    recent_changes: list[ChangeEvent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChangesPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_at: datetime
    events: list[ChangeEvent] = Field(default_factory=list)


def sort_offers(offers: list[NormalizedOffer]) -> list[NormalizedOffer]:
    return sorted(
        offers,
        key=lambda item: (
            item.headline_rate is None,
            -(item.headline_rate or 0.0),
            str(item.promo_end_date or ""),
            item.bank_id,
            item.offer_key or "",
        ),
    )

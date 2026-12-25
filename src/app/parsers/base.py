from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.models import AudienceType, RateTier


@dataclass(slots=True)
class ParsedFields:
    headline_rate: float | None = None
    promo_cap_amount: int | None = None
    audience_type: AudienceType = AudienceType.unclear
    offer_key: str | None = None
    offer_label: str | None = None
    announcement_date: date | None = None
    tiers: list[RateTier] = field(default_factory=list)
    promo_start_date: date | None = None
    promo_end_date: date | None = None
    join_by: date | None = None
    restricted: bool = False
    eligibility: str | None = None
    benefit_period: str | None = None
    benefit_days: int | None = None
    benefit_starts: str | None = None
    benefit_ends: str | None = None
    unclear: str | None = None
    min_balance: int | None = None
    task_summary: str | None = None
    notes: str | None = None
    confidence: float = 0.4
    source_snippet: str | None = None
    source_quote: str | None = None
    needs_review: bool = False

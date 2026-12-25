from __future__ import annotations

import re
from datetime import date, datetime

from app.models import NormalizedOffer, OfferStatus, RateTier, RawOfferCandidate


def infer_status(
    headline_rate: float | None, promo_end_date: date | None, now: date
) -> OfferStatus:
    if headline_rate is None:
        return OfferStatus.unclear
    if promo_end_date and promo_end_date < now:
        return OfferStatus.expired
    return OfferStatus.active


def candidate_to_offer(
    *,
    bank_id: str,
    account_name: str,
    source_url: str,
    fetched_at: datetime,
    candidate: RawOfferCandidate,
) -> NormalizedOffer:
    status = infer_status(candidate.headline_rate, candidate.promo_end_date, fetched_at.date())
    if candidate.needs_review:
        status = OfferStatus.manual_required
    account_slug = re.sub(r"[^a-z0-9_]+", "_", account_name.lower().replace(" ", "_")).strip("_")
    offer_key = candidate.offer_key or candidate.audience_type.value or "default"
    offer_key_slug = re.sub(r"[^a-z0-9_]+", "_", offer_key.lower().replace(" ", "_")).strip("_")
    tiers = candidate.tiers
    if not tiers and candidate.headline_rate is not None:
        # 規則 parser 只讀得到一段利率。
        tiers = [RateTier(rate=candidate.headline_rate, up_to=candidate.promo_cap_amount)]
    offer_id = f"{bank_id}:{account_slug}:{offer_key_slug or 'default'}"
    return NormalizedOffer(
        offer_id=offer_id,
        bank_id=bank_id,
        account_name=account_name,
        headline_rate=candidate.headline_rate,
        promo_cap_amount=candidate.promo_cap_amount,
        audience_type=candidate.audience_type,
        offer_key=candidate.offer_key,
        offer_label=candidate.offer_label,
        announcement_date=candidate.announcement_date,
        tiers=tiers,
        promo_start_date=candidate.promo_start_date,
        promo_end_date=candidate.promo_end_date,
        join_by=candidate.join_by,
        restricted=candidate.restricted,
        eligibility=candidate.eligibility,
        benefit_period=candidate.benefit_period,
        benefit_days=candidate.benefit_days,
        benefit_starts=candidate.benefit_starts,
        benefit_ends=candidate.benefit_ends,
        unclear=candidate.unclear,
        min_balance=candidate.min_balance,
        task_summary=candidate.task_summary,
        notes=candidate.notes,
        source_url=source_url,
        source_fetched_at=fetched_at,
        source_quote=candidate.source_quote,
        confidence=candidate.confidence,
        status=status,
    )

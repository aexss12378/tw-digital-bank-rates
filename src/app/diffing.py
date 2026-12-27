from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.models import ChangeEvent, ChangeType, NormalizedOffer

TRACKED_FIELDS = {
    "headline_rate": ChangeType.rate,
    "promo_cap_amount": ChangeType.cap,
    "tiers": ChangeType.rate,
    "promo_start_date": ChangeType.start_date,
    "promo_end_date": ChangeType.end_date,
    "benefit_period": ChangeType.benefit_period,
    "benefit_starts": ChangeType.benefit_period,
    "benefit_ends": ChangeType.benefit_period,
    "task_summary": ChangeType.task,
}


def _offer_snapshot(offer: NormalizedOffer) -> dict[str, Any]:
    return offer.model_dump(mode="json")


def diff_offers(
    previous: list[NormalizedOffer], current: list[NormalizedOffer]
) -> list[ChangeEvent]:
    prev_map = {offer.offer_id: offer for offer in previous}
    curr_map = {offer.offer_id: offer for offer in current}
    now = datetime.now(UTC)
    events: list[ChangeEvent] = []

    for offer_id in sorted(curr_map.keys() - prev_map.keys()):
        offer = curr_map[offer_id]
        events.append(
            ChangeEvent(
                event_id=f"{offer_id}:new:{int(now.timestamp())}",
                offer_id=offer_id,
                detected_at=now,
                change_type=ChangeType.new_offer,
                before=None,
                after=_offer_snapshot(offer),
                severity="high",
                review_required=offer.confidence < 0.8,
            )
        )

    for offer_id in sorted(prev_map.keys() - curr_map.keys()):
        offer = prev_map[offer_id]
        events.append(
            ChangeEvent(
                event_id=f"{offer_id}:removed:{int(now.timestamp())}",
                offer_id=offer_id,
                detected_at=now,
                change_type=ChangeType.removed_offer,
                before=_offer_snapshot(offer),
                after=None,
                severity="high",
                review_required=True,
            )
        )

    common_ids = sorted(prev_map.keys() & curr_map.keys())
    for offer_id in common_ids:
        prev_offer = prev_map[offer_id]
        curr_offer = curr_map[offer_id]
        before = _offer_snapshot(prev_offer)
        after = _offer_snapshot(curr_offer)
        for field, change_type in TRACKED_FIELDS.items():
            if before.get(field) == after.get(field):
                continue
            events.append(
                ChangeEvent(
                    event_id=f"{offer_id}:{change_type.value}:{field}:{int(now.timestamp())}",
                    offer_id=offer_id,
                    detected_at=now,
                    change_type=change_type,
                    before={field: before.get(field)},
                    after={field: after.get(field)},
                    severity="medium",
                    review_required=(curr_offer.confidence < 0.8 or prev_offer.confidence < 0.8),
                )
            )

    return events

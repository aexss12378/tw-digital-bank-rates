from datetime import UTC, datetime

from app.diffing import diff_offers
from app.models import ChangeType, NormalizedOffer, OfferStatus, sort_offers


def make_offer(*, offer_id: str, rate: float | None, task: str | None = None) -> NormalizedOffer:
    return NormalizedOffer(
        offer_id=offer_id,
        bank_id="richart",
        account_name="Richart",
        headline_rate=rate,
        task_summary=task,
        source_url="https://example.com",
        source_fetched_at=datetime(2026, 2, 26, tzinfo=UTC),
        status=OfferStatus.active if rate is not None else OfferStatus.unclear,
        confidence=0.9,
    )


def test_diff_detects_rate_change() -> None:
    before = [make_offer(offer_id="richart:richart", rate=2.0)]
    after = [make_offer(offer_id="richart:richart", rate=2.5)]
    events = diff_offers(before, after)
    assert any(event.change_type == ChangeType.rate for event in events)


def test_diff_detects_new_offer() -> None:
    events = diff_offers([], [make_offer(offer_id="new:offer", rate=1.8)])
    assert len(events) == 1
    assert events[0].change_type == ChangeType.new_offer


def test_diff_detects_cap_change() -> None:
    before = make_offer(offer_id="a", rate=2.0)
    after = before.model_copy(update={"promo_cap_amount": 300000})
    assert [event.change_type for event in diff_offers([before], [after])] == [ChangeType.cap]


def test_sort_puts_missing_rate_last() -> None:
    offers = [make_offer(offer_id=str(rate), rate=rate) for rate in (0.65, None, 1.5)]
    assert [offer.headline_rate for offer in sort_offers(offers)] == [1.5, 0.65, None]

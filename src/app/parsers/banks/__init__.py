from __future__ import annotations

# Import bank modules so their @register decorators execute at import time
import app.parsers.banks.dawho  # noqa: F401
import app.parsers.banks.rakuten  # noqa: F401
import app.parsers.banks.richart  # noqa: F401
from app.parsers.base import ParsedFields
from app.parsers.common_html import (
    extract_announcement_date,
    extract_first_date,
    extract_first_rate,
    html_to_text,
)
from app.parsers.registry import get_parser


def _generic_parse(parser_id: str, html: str) -> ParsedFields:
    text = html_to_text(html)
    rate = extract_first_rate(text)
    announcement_date = extract_announcement_date(text)
    end_date = extract_first_date(text)
    snippet = text[:200] if text else None

    confidence = 0.2
    if rate is not None:
        confidence += 0.4
    if end_date is not None:
        confidence += 0.2
    if parser_id != "generic_html":
        confidence = min(confidence + 0.1, 0.95)

    return ParsedFields(
        headline_rate=rate,
        promo_cap_amount=None,
        announcement_date=announcement_date,
        promo_end_date=end_date,
        task_summary=None,
        notes=f"Parsed with {parser_id}",
        confidence=confidence,
        source_snippet=snippet,
    )


def parse_bank_html_many(parser_id: str, html: str) -> list[ParsedFields]:
    handler = get_parser(parser_id)
    if handler:
        return handler(html)
    return [_generic_parse(parser_id, html)]

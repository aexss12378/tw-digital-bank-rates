from __future__ import annotations

from collections.abc import Callable

from app.parsers.base import ParsedFields

BankParser = Callable[[str], list[ParsedFields]]

_REGISTRY: dict[str, BankParser] = {}


def register(parser_id: str) -> Callable[[BankParser], BankParser]:
    def decorator(fn: BankParser) -> BankParser:
        if parser_id in _REGISTRY:
            raise ValueError(f"Duplicate parser_id: {parser_id}")
        _REGISTRY[parser_id] = fn
        return fn

    return decorator


def get_parser(parser_id: str) -> BankParser | None:
    return _REGISTRY.get(parser_id)

from __future__ import annotations

import argparse
from pathlib import Path

from app.config import AppSettings, BankConfig, load_banks_config, load_settings
from app.paths import DEFAULT_SETTINGS_EXAMPLE_PATH


def load_settings_and_enabled_banks(
    args: argparse.Namespace,
) -> tuple[AppSettings, list[BankConfig]]:
    settings = load_settings(Path(args.settings), fallback_example=DEFAULT_SETTINGS_EXAMPLE_PATH)
    banks = load_banks_config(Path(args.banks))
    return settings, [bank for bank in banks if bank.enabled]

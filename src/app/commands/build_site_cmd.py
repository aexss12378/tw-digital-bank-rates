from __future__ import annotations

import argparse
from pathlib import Path

from app.config import load_banks_config, load_settings
from app.models import ChangesPayload, DashboardPayload, utcnow
from app.paths import DEFAULT_SETTINGS_EXAMPLE_PATH
from app.site.build_site import build_site


def _ensure_placeholder_exports(data_dir: Path, ranking_mode: str) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    latest_path = data_dir / "latest.json"
    changes_path = data_dir / "changes.json"
    if not latest_path.exists():
        payload = DashboardPayload(
            generated_at=utcnow(),
            ranking_mode=ranking_mode,
            warnings=["尚未產生資料，請先填寫 config/banks.yaml 並執行 fetch/extract。"],
        )
        latest_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
    if not changes_path.exists():
        payload = ChangesPayload(generated_at=utcnow(), events=[])
        changes_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")


def cmd_build_site(args: argparse.Namespace) -> int:
    settings = load_settings(Path(args.settings), fallback_example=DEFAULT_SETTINGS_EXAMPLE_PATH)
    export_dir = Path(args.export_dir)
    docs_dir = Path(args.docs_dir)
    _ensure_placeholder_exports(export_dir, settings.ranking_mode)
    bank_names = {b.bank_id: b.display_name for b in load_banks_config(Path(args.banks))}
    output = build_site(
        export_dir, docs_dir, bank_names, settings.coin_rates, online=getattr(args, "online", False)
    )
    print(f"site built -> {output}")
    return 0

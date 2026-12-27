from __future__ import annotations

import argparse
from pathlib import Path

from app.diffing import diff_offers
from app.models import ChangesPayload, DashboardPayload, NormalizedOffer, utcnow
from app.notifiers.github_notifier import build_change_summary


def _read_dashboard_offers(path: Path) -> list[NormalizedOffer]:
    if not path.exists():
        return []
    payload = DashboardPayload.model_validate_json(path.read_text(encoding="utf-8"))
    return payload.offers


def cmd_diff(args: argparse.Namespace) -> int:
    export_dir = Path(args.export_dir)
    latest_path = export_dir / "latest.json"
    prev_latest_path = export_dir / "latest.previous.json"
    changes_path = export_dir / "changes.json"

    current_offers = _read_dashboard_offers(latest_path)
    previous_offers = _read_dashboard_offers(prev_latest_path)
    events = diff_offers(previous_offers, current_offers)
    payload = ChangesPayload(generated_at=utcnow(), events=events)
    changes_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
    print(f"diff completed: events={len(events)} -> {changes_path}")
    return 0


def cmd_review_report(args: argparse.Namespace) -> int:
    changes_path = Path(args.export_dir) / "changes.json"
    if not changes_path.exists():
        print("No changes.json found. Run diff first.")
        return 1
    payload = ChangesPayload.model_validate_json(changes_path.read_text(encoding="utf-8"))
    print(build_change_summary(payload.events))
    return 0

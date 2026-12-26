from __future__ import annotations

import argparse
from pathlib import Path

from app.commands.agent_flow import cmd_finish, cmd_open, cmd_prepare
from app.commands.build_site_cmd import cmd_build_site
from app.commands.diff import cmd_diff, cmd_review_report
from app.commands.extract import cmd_extract
from app.commands.fetch import cmd_fetch
from app.models import ChangesPayload, DashboardPayload
from app.paths import (
    DEFAULT_BANKS_PATH,
    DEFAULT_BROWSER_DIR,
    DEFAULT_DB_PATH,
    DEFAULT_DOCS_DIR,
    DEFAULT_EXPORT_DIR,
    DEFAULT_PAGES_DIR,
    DEFAULT_RAW_DIR,
    DEFAULT_READINGS_DIR,
    DEFAULT_SETTINGS_PATH,
)
from app.storage.sqlite_repo import SQLiteRepository


def cmd_run_all(args: argparse.Namespace) -> int:
    repo = SQLiteRepository(Path(args.db_path))
    repo.init_schema()

    rc = cmd_fetch(args)
    if rc != 0:
        return rc
    rc = cmd_extract(args)
    if rc != 0:
        return rc
    rc = cmd_diff(args)
    if rc != 0:
        return rc
    rc = cmd_build_site(args)
    if rc != 0:
        return rc

    latest_path = Path(args.export_dir) / "latest.json"
    changes_path = Path(args.export_dir) / "changes.json"
    latest_payload = DashboardPayload.model_validate_json(latest_path.read_text(encoding="utf-8"))
    changes_payload = ChangesPayload.model_validate_json(changes_path.read_text(encoding="utf-8"))
    run_id = latest_payload.generated_at.isoformat()
    repo.save_offers_snapshot(run_id=run_id, offers=latest_payload.offers)
    repo.save_change_events(changes_payload.events)
    offers_count = len(latest_payload.offers)
    events_count = len(changes_payload.events)
    print(f"run-all completed: offers={offers_count} events={events_count}")
    return 0


COMMANDS = {
    "prepare": "抓銀行網頁，列出 agent 要讀的檔案",
    "finish": "核對 agent 的讀取結果並產生網頁",
    "open": "用瀏覽器打開網頁",
    "fetch": "只抓網頁",
    "extract": "只整理資料",
    "diff": "只和上一版比較",
    "build-site": "只產生網頁",
    "review-report": "印出變更摘要",
    "run-all": "fetch、extract、diff、build-site 一次做完",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="台灣數位帳戶活存利率排名",
    )
    parser.add_argument("--banks", default=str(DEFAULT_BANKS_PATH))
    parser.add_argument("--settings", default=str(DEFAULT_SETTINGS_PATH))
    parser.add_argument("--export-dir", default=str(DEFAULT_EXPORT_DIR))
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument("--db-path", default=str(DEFAULT_DB_PATH))
    parser.add_argument("--docs-dir", default=str(DEFAULT_DOCS_DIR))
    parser.add_argument("--browser-dir", default=str(DEFAULT_BROWSER_DIR))
    parser.add_argument("--pages-dir", default=str(DEFAULT_PAGES_DIR))
    parser.add_argument("--readings-dir", default=str(DEFAULT_READINGS_DIR))
    parser.add_argument("--timeout", type=float, default=20.0)

    subparsers = parser.add_subparsers(dest="command", required=True)

    for name, help_text in COMMANDS.items():
        command = subparsers.add_parser(name, help=help_text)
        if name == "build-site":
            command.add_argument("--online", action="store_true", help="放上網站的版本")
        if name in {"finish", "extract"}:
            command.add_argument(
                "--keep-last", action="store_true", help="抓不到或核對沒過的銀行，沿用上次的資料"
            )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command_map = {
        "prepare": cmd_prepare,
        "finish": cmd_finish,
        "open": cmd_open,
        "fetch": cmd_fetch,
        "extract": cmd_extract,
        "diff": cmd_diff,
        "build-site": cmd_build_site,
        "review-report": cmd_review_report,
        "run-all": cmd_run_all,
    }
    handler = command_map[args.command]
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())

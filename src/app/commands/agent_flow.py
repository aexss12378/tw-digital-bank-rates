"""讓任何 AI agent 都能更新資料的三個步驟：prepare → agent 讀網頁 → finish。"""

from __future__ import annotations

import argparse
import json
import webbrowser
from pathlib import Path

from app.commands._common import load_settings_and_enabled_banks
from app.commands.build_site_cmd import cmd_build_site
from app.commands.diff import cmd_diff
from app.commands.extract import cmd_extract
from app.commands.fetch import cmd_fetch
from app.local_page import page_to_open
from app.models import DashboardPayload
from app.paths import (
    DEFAULT_BROWSER_DIR,
    browser_text_path,
    reading_path,
    second_reading_path,
    source_error_path,
    source_html_path,
)
from app.readers.page_text import page_text

# 文字比這更少的網頁，內容多半要靠瀏覽器執行 JavaScript 才會出現。
MIN_PAGE_TEXT_LENGTH = 100


def cmd_prepare(args: argparse.Namespace) -> int:
    rc = cmd_fetch(args)
    if rc != 0:
        return rc
    _, banks = load_settings_and_enabled_banks(args)
    pages_dir = Path(args.pages_dir)
    readings_dir = Path(args.readings_dir)
    pages_dir.mkdir(parents=True, exist_ok=True)
    readings_dir.mkdir(parents=True, exist_ok=True)

    todo: list[tuple[str, Path, Path]] = []
    failed: list[str] = []
    to_open: list[tuple[str, Path]] = []
    browser_dir = Path(getattr(args, "browser_dir", DEFAULT_BROWSER_DIR))
    done = 0
    for bank in banks:
        for idx, source in enumerate(bank.sources):
            name = f"{bank.display_name} {bank.account_name}"
            html_path = source_html_path(Path(args.raw_dir), bank.bank_id, idx)
            error_path = source_error_path(Path(args.raw_dir), bank.bank_id, idx)
            if error_path.exists():
                error = json.loads(error_path.read_text(encoding="utf-8"))
                if error["classification"] == "needs_browser":
                    target = browser_text_path(browser_dir, bank.bank_id, idx)
                    to_open.append((f"{name}：{source.url}", target))
                    continue
                failed.append(f"{name}：抓不到 {source.page_url or source.url}")
                continue
            if not html_path.exists():
                continue
            text = page_text(html_path.read_text(encoding="utf-8"))
            if len(text) < MIN_PAGE_TEXT_LENGTH:
                failed.append(f"{name}：網頁只有 {len(text)} 個字，內容可能要用瀏覽器才看得到")
                continue
            page_path = pages_dir / f"{bank.bank_id}__{idx}.txt"
            page_path.write_text(text, encoding="utf-8")
            target = reading_path(readings_dir, bank.bank_id, idx, text)
            if target.exists():
                done += 1
            else:
                todo.append((f"{name}（{source.page_url or source.url}）", page_path, target))

    print(f"\n{done} 個網頁和上次相同，不用重讀。")
    for line in failed:
        print(f"[讀不到] {line}")
    if to_open:
        print(f"\n{len(to_open)} 個網頁要用瀏覽器打開，把頁面文字原樣存成檔案：")
        for name, target in to_open:
            print(f"- {name}\n    存到 {target}")
        print("存好後再執行一次 uv run rates prepare。沒有瀏覽器可用就略過，並告訴使用者。")
    if todo:
        print(f"\n{len(todo)} 個網頁要讀，規則在 .agents/skills/update-rates/SKILL.md：")
        for name, page_path, target in todo:
            print(f"- {name}\n    讀 {page_path}\n    寫 {target}")
            print(f"    第二次讀取寫 {second_reading_path(target)}")
        print("\n全部寫好後執行：uv run rates finish")
    else:
        print("沒有網頁要讀，直接執行：uv run rates finish")
    return 0


def cmd_finish(args: argparse.Namespace) -> int:
    for step in (cmd_extract, cmd_diff, cmd_build_site):
        rc = step(args)
        if rc != 0:
            return rc
    latest = Path(args.export_dir) / "latest.json"
    payload = DashboardPayload.model_validate_json(latest.read_text(encoding="utf-8"))
    if payload.warnings:
        print(f"\n還有 {len(payload.warnings)} 項要處理，見上面的 [warning]。改好後再執行一次。")
        return 1
    print("\n全部核對通過。執行 uv run rates open 打開網頁。")
    return 0


def cmd_open(args: argparse.Namespace) -> int:
    index = (Path(args.docs_dir) / "index.html").resolve()
    if not index.exists():
        print("還沒有網頁，請先執行 uv run rates finish")
        return 1
    url, in_file = page_to_open(index.parent)
    print(index)
    if not in_file:
        print("存檔的小程式沒有啟動，這次的紀錄只會存在瀏覽器裡。")
    webbrowser.open(url)
    return 0

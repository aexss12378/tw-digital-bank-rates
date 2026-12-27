"""把舊版存在檔案裡的紀錄搬進瀏覽器。

現在的紀錄都存在瀏覽器裡。舊版存在個人資料夾的檔案，這裡只讀不改，也不刪除。
"""

from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
from typing import Any

MOVE_FILE = "move.js"


def _home_dir() -> Path:
    return Path(os.environ.get("RATES_HOME") or Path.home() / ".tw-digital-bank-rates")


def _old_record() -> dict[str, Any] | None:
    for name in ("my-accounts.json", "my-accounts.backup.json"):
        path = _home_dir() / name
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            at = path.stat().st_mtime_ns // 1_000_000
        except (OSError, ValueError):
            continue
        if isinstance(record, dict):
            kept = {key: record.get(key) for key in ("accounts", "past", "plan")}
            return {"at": at, **kept}
    return None


def prepare_move(docs: Path) -> None:
    """有舊紀錄就放一份給網頁讀；網頁自己比時間，比瀏覽器裡的新才用。"""
    move = docs / MOVE_FILE
    move.unlink(missing_ok=True)
    record = _old_record()
    if record is None:
        return
    # 只有自己的帳號能讀。
    with os.fdopen(os.open(move, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
        file.write(f"const MOVED = {json.dumps(record)};".encode())


def stop_old_program() -> None:
    """舊版會在背景執行存檔的小程式；還在執行就請它結束，免得兩邊各存各的。"""
    try:
        state = json.loads((_home_dir() / "server.json").read_text(encoding="utf-8"))
        connection = http.client.HTTPConnection("127.0.0.1", int(state["port"]), timeout=2)
        path = f"/{state['token']}/stop"
        connection.request("POST", path, headers={"Content-Length": "0"})
        connection.getresponse().read()
        connection.close()
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        pass

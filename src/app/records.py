"""使用者自己的紀錄：有哪幾家、放多少、哪幾家已經是舊戶。只放在這台電腦，不上傳。"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError


class Plan(BaseModel):
    """分錢用的：總共多少錢、不想開的、自己說已經有的，其中哪幾家還是新戶。"""

    # 舊版存過的欄位直接略過，紀錄才讀得回來。
    model_config = ConfigDict(extra="ignore")

    total: int | None = None
    banks: list[str] = []
    fresh: list[str] = []
    skip: list[str] = []


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accounts: dict[str, dict[str, str | int | float | None]] = {}
    past: list[str] = []
    plan: Plan | None = None

    def text(self) -> str:
        return json.dumps(self.model_dump(), ensure_ascii=False, indent=2, sort_keys=True)

    def rev(self) -> str:
        """內容的指紋，用來發現別的分頁已經改過。"""
        return hashlib.sha256(self.text().encode()).hexdigest()[:16]


class Outdated(Exception):
    """要存的內容是根據舊紀錄改的。"""


def home_dir() -> Path:
    """放在個人資料夾，不放專案資料夾：重新下載工具不會弄丟，也不會被放進 git。"""
    folder = Path(os.environ.get("RATES_HOME") or Path.home() / ".tw-digital-bank-rates")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def write_private(path: Path, text: str, backup: Path | None = None) -> None:
    """先寫好新的一份再換掉舊的，中途當機也不會留下半份檔案。只有自己的帳號能讀。"""
    fresh = path.with_suffix(".new")
    fresh.unlink(missing_ok=True)
    with os.fdopen(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
        file.write(text.encode())
        file.flush()
        os.fsync(file.fileno())
    if backup and path.exists():
        os.replace(path, backup)
    os.replace(fresh, path)


class RecordStore:
    def __init__(self, folder: Path) -> None:
        self.path = folder / "my-accounts.json"
        self.backup = folder / "my-accounts.backup.json"
        self._lock = threading.Lock()

    def exists(self) -> bool:
        return self.path.exists() or self.backup.exists()

    def saved_at(self) -> int:
        """最後存檔的時間（毫秒），和網頁暫時留著的修改比哪個新。"""
        try:
            return self.path.stat().st_mtime_ns // 1_000_000
        except FileNotFoundError:
            return 0

    def load(self) -> Record:
        with self._lock:
            return self._load()

    def _load(self) -> Record:
        for path in (self.path, self.backup):
            try:
                return Record.model_validate_json(path.read_bytes())
            except FileNotFoundError:
                continue
            except ValidationError:
                # 壞掉的檔案留著，不要被下一次存檔蓋掉。
                os.replace(path, path.with_suffix(".broken"))
        return Record()

    def save(self, record: Record, based_on: str) -> str:
        """存檔並回傳新的指紋。based_on 是修改前的指紋，和檔案不同就不存。"""
        with self._lock:
            current = self._load()
            if based_on != current.rev():
                raise Outdated
            if record != current:
                write_private(self.path, record.text(), self.backup)
            return record.rev()

    def clear(self) -> None:
        with self._lock:
            for path in (self.path, self.backup):
                path.unlink(missing_ok=True)
                path.with_suffix(".broken").unlink(missing_ok=True)
                path.with_suffix(".new").unlink(missing_ok=True)

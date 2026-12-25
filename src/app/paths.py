from __future__ import annotations

import hashlib
from pathlib import Path

DEFAULT_BANKS_PATH = Path("config/banks.yaml")
DEFAULT_SETTINGS_PATH = Path("config/settings.yaml")
DEFAULT_SETTINGS_EXAMPLE_PATH = Path("config/settings.example.yaml")
DEFAULT_EXPORT_DIR = Path("data/exports")
DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_BROWSER_DIR = Path("data/browser")
DEFAULT_PAGES_DIR = Path("data/pages")
DEFAULT_READINGS_DIR = Path("data/readings")
DEFAULT_DB_PATH = Path("data/app.db")
DEFAULT_DOCS_DIR = Path("docs")


def source_base(raw_dir: Path, bank_id: str, idx: int) -> Path:
    return raw_dir / f"{bank_id}__{idx}"


def source_html_path(raw_dir: Path, bank_id: str, idx: int) -> Path:
    return source_base(raw_dir, bank_id, idx).with_suffix(".html")


def source_error_path(raw_dir: Path, bank_id: str, idx: int) -> Path:
    return source_base(raw_dir, bank_id, idx).with_suffix(".error.json")


def browser_text_path(browser_dir: Path, bank_id: str, idx: int) -> Path:
    return browser_dir / f"{bank_id}__{idx}.txt"


def second_reading_path(path: Path) -> Path:
    """另一個 agent 分開再讀一次的結果，用來互相比對。"""
    return path.parent / "second" / path.name


def reading_path(readings_dir: Path, bank_id: str, idx: int, text: str) -> Path:
    """檔名帶網頁文字的指紋：網頁沒變就沿用上次的讀取結果，變了就會要求重讀。"""
    fingerprint = hashlib.sha256(text.encode()).hexdigest()[:10]
    return readings_dir / f"{bank_id}__{idx}-{fingerprint}.json"

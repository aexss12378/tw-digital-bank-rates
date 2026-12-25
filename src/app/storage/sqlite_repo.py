from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.models import ChangeEvent, NormalizedOffer


class SQLiteRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS offer_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    offer_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    captured_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS change_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    offer_id TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    detected_at TEXT NOT NULL
                );
                """
            )

    def save_offers_snapshot(self, run_id: str, offers: list[NormalizedOffer]) -> None:
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO offer_snapshots (run_id, offer_id, payload_json, captured_at)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        offer.offer_id,
                        json.dumps(offer.model_dump(mode="json"), ensure_ascii=False),
                        offer.source_fetched_at.isoformat(),
                    )
                    for offer in offers
                ],
            )

    def save_change_events(self, events: list[ChangeEvent]) -> None:
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO change_events
                    (event_id, offer_id, change_type, payload_json, detected_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        event.event_id,
                        event.offer_id,
                        event.change_type.value,
                        json.dumps(event.model_dump(mode="json"), ensure_ascii=False),
                        event.detected_at.isoformat(),
                    )
                    for event in events
                ],
            )

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from app.records import prepare_move, stop_old_program
from app.site.build_site import SITE_DIR

MINE = {
    "accounts": {"yuanta": {"view": "new", "amount": 50000}},
    "past": ["</script>"],
    "plan": None,
}


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("RATES_HOME", str(folder))
    return folder


def _moved(docs: Path) -> dict:
    text = (docs / "move.js").read_text(encoding="utf-8")
    return json.loads(text.removeprefix("const MOVED = ").removesuffix(";"))


def test_old_file_is_offered_to_the_page_and_left_untouched(home: Path, tmp_path: Path) -> None:
    old = home / "my-accounts.json"
    old.write_text(json.dumps(MINE), encoding="utf-8")
    before = old.stat().st_mtime_ns
    prepare_move(tmp_path)
    prepare_move(tmp_path)
    assert _moved(tmp_path) == {"at": before // 1_000_000, **MINE}
    assert json.loads(old.read_text(encoding="utf-8")) == MINE
    assert old.stat().st_mtime_ns == before
    if os.name != "nt":
        assert (tmp_path / "move.js").stat().st_mode & 0o077 == 0


def test_broken_old_file_falls_back_to_its_backup(home: Path, tmp_path: Path) -> None:
    (home / "my-accounts.json").write_text('{"past": [', encoding="utf-8")
    (home / "my-accounts.backup.json").write_text(json.dumps(MINE), encoding="utf-8")
    prepare_move(tmp_path)
    assert _moved(tmp_path)["accounts"] == MINE["accounts"]


def test_nothing_to_move_leaves_no_file(home: Path, tmp_path: Path) -> None:
    (tmp_path / "move.js").write_text("old", encoding="utf-8")
    prepare_move(tmp_path)
    assert not (tmp_path / "move.js").exists()


def test_old_saving_program_is_told_to_stop(home: Path) -> None:
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            asked.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args) -> None:
            pass

    stop_old_program()
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    state = {"token": "abc", "port": server.server_address[1]}
    (home / "server.json").write_text(json.dumps(state), encoding="utf-8")
    stop_old_program()
    server.server_close()
    assert asked == ["/abc/stop"]
    stop_old_program()


def test_page_never_asks_people_to_run_a_command() -> None:
    for name in ("page.html.j2", "page.js"):
        assert "uv run" not in (SITE_DIR / name).read_text(encoding="utf-8")

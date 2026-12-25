import http.client
import json
import os
import threading
from pathlib import Path
from urllib.parse import urlencode

import pytest

from app import local_page
from app.local_page import RECORD_MARK, make_server
from app.records import Outdated, Record, RecordStore
from app.site.build_site import SITE_DIR

MINE = {
    "accounts": {"yuanta": {"view": "new", "amount": 50000, "start": None}},
    "past": ["ubot"],
    "plan": {
        "total": 800000,
        "banks": ["yuanta"],
        "fresh": ["yuanta"],
        "skip": ["ubot"],
    },
}


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RATES_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


@pytest.fixture
def ask(home: Path, tmp_path: Path):
    docs = tmp_path / "docs"
    (docs / "icons").mkdir(parents=True)
    (docs / "index.html").write_text(f"<p>頁面</p>{RECORD_MARK}", encoding="utf-8")
    (docs / "icons" / "a.svg").write_text("<svg/>", encoding="utf-8")
    server = make_server(docs, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    token = json.loads((home / "server.json").read_text())["token"]
    port = server.server_address[1]

    def send(method: str, path: str, body: str = "", token: str = token, **headers: str):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        names = {name.replace("_", "-"): value for name, value in headers.items()}
        connection.request(method, f"/{token}/{path}", body.encode(), names)
        response = connection.getresponse()
        return response.status, response.read().decode()

    yield send
    server.shutdown()
    server.server_close()


def test_record_is_saved_to_a_private_file_and_comes_back(ask, home: Path) -> None:
    rev = ask("GET", "rev")[1]
    status, new_rev = ask("PUT", "record", json.dumps(MINE), If_Match=rev)
    assert status == 200 and new_rev != rev
    file = home / "my-accounts.json"
    assert json.loads(file.read_text(encoding="utf-8")) == MINE
    if os.name != "nt":
        assert file.stat().st_mode & 0o077 == 0
    page = ask("GET", "")[1]
    assert f'data-rev="{new_rev}"' in page and '"ubot"' in page


def test_other_sites_and_wrong_addresses_are_refused(ask) -> None:
    assert ask("GET", "", token="guess")[0] == 403
    assert ask("GET", "", Host="evil.example")[0] == 403
    assert ask("DELETE", "record", token="guess")[0] == 403
    assert ask("GET", "icons/a.svg")[0] == 200
    assert ask("GET", "icons/")[0] == 404
    assert ask("GET", "../home/my-accounts.json")[0] == 404


def test_an_older_tab_cannot_overwrite_newer_changes(ask) -> None:
    rev = ask("GET", "rev")[1]
    assert ask("PUT", "record", json.dumps(MINE), If_Match=rev)[0] == 200
    assert ask("PUT", "record", '{"accounts": {}, "past": []}', If_Match=rev)[0] == 409
    assert ask("PUT", "record", '{"password": "x"}', If_Match=rev)[0] == 400


def test_clearing_removes_every_copy(ask, home: Path) -> None:
    rev = ask("PUT", "record", json.dumps(MINE), If_Match=ask("GET", "rev")[1])[1]
    ask("PUT", "record", '{"accounts": {}, "past": ["ubot"]}', If_Match=rev)
    assert ask("DELETE", "record")[0] == 200
    assert [path.name for path in home.iterdir()] == ["server.json"]
    # 清除後重新載入的網頁會存一次空的紀錄，不應該又產生檔案。
    ask("PUT", "record", '{"accounts": {}, "past": []}', If_Match=ask("GET", "rev")[1])
    assert [path.name for path in home.iterdir()] == ["server.json"]


def test_browser_record_moves_once_and_never_overwrites(ask, home: Path) -> None:
    old = urlencode(
        {
            "jars": json.dumps(MINE["accounts"]),
            "past": json.dumps(MINE["past"]),
            "plan": json.dumps(MINE["plan"]),
        }
    )
    assert ask("POST", "move", old)[0] == 303
    assert json.loads((home / "my-accounts.json").read_text(encoding="utf-8")) == MINE
    ask("DELETE", "record")
    assert ask("POST", "move", old)[0] == 303
    assert not (home / "my-accounts.json").exists()


def test_record_containing_a_closing_tag_cannot_break_the_page(ask) -> None:
    record = {"accounts": {}, "past": ["</script><b>"]}
    ask("PUT", "record", json.dumps(record), If_Match=ask("GET", "rev")[1])
    assert "</script><b>" not in ask("GET", "")[1]


def test_broken_file_falls_back_to_the_backup(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    first = Record(past=["a"])
    rev = store.save(first, Record().rev())
    store.save(Record(past=["a", "b"]), rev)
    store.path.write_text('{"past": [', encoding="utf-8")
    assert store.load() == first
    assert store.path.with_suffix(".broken").exists()
    with pytest.raises(Outdated):
        store.save(Record(), "old")


def test_open_starts_the_program_and_reuses_it(home: Path, tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "index.html").write_text(RECORD_MARK, encoding="utf-8")
    try:
        first, in_file = local_page.page_to_open(docs)
        # 第一次先打開網頁檔，讓它把以前的紀錄送過來。
        assert in_file and first.startswith("file:") and (docs / "move.js").exists()
        url = local_page.start(docs)
        assert url and url == local_page.start(docs)
    finally:
        local_page._ask(local_page._read_state(), "POST", "stop")


def test_record_from_an_older_version_can_still_be_read(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    store.path.write_text('{"plan": {"total": 800000, "way": "most"}, "past": ["ubot"]}')
    assert store.load().plan.total == 800000
    assert store.load().past == ["ubot"]


def test_page_knows_when_the_file_was_last_saved(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    assert store.saved_at() == 0
    store.save(Record(past=["ubot"]), Record().rev())
    assert store.saved_at() == store.path.stat().st_mtime_ns // 1_000_000
    # 清除之後，不能讓瀏覽器留著的舊修改把資料帶回來，所以網頁清除時也會刪掉它。
    store.clear()
    assert store.saved_at() == 0


def test_page_never_asks_people_to_run_a_command() -> None:
    for name in ("page.html.j2", "page.js"):
        assert "uv run" not in (SITE_DIR / name).read_text(encoding="utf-8")

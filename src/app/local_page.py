"""在自己電腦上提供網頁，並把網頁上的紀錄存進檔案。

瀏覽器不讓網頁自己寫檔案，所以由這個小程式代寫。它只接受這台電腦的連線，網址帶有
一段隨機文字，其他網站猜不到，就讀不到也改不了。沒有人開著網頁時會自己結束。
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from pydantic import ValidationError

from app.records import Outdated, Record, RecordStore, home_dir, write_private

HOST = "127.0.0.1"
PORT = 47261
MAX_BODY = 256 * 1024
# 網頁開著時每分鐘會來一次，但分頁放在背景太久，瀏覽器會讓它休眠，所以等 12 小時沒消息才結束。
# 電腦睡眠時不計時。結束後網頁上的修改會先留在瀏覽器，下次打開再存進來。
TICK_SECONDS = 30
IDLE_TICKS = 12 * 60 * 60 // TICK_SECONDS
RECORD_MARK = "<!-- record -->"
MOVE_FILE = "move.js"


def _state_path() -> Path:
    return home_dir() / "server.json"


def _read_state() -> dict:
    try:
        state = json.loads(_state_path().read_text(encoding="utf-8"))
        return state if isinstance(state.get("token"), str) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _version(docs: Path) -> str:
    """網頁資料夾或程式更新後就不同，用來換掉舊的小程式。"""
    code = "".join(
        str(Path(__file__).with_name(name).stat().st_mtime_ns)
        for name in ("local_page.py", "records.py")
    )
    return hashlib.sha256(f"{docs}{code}".encode()).hexdigest()[:16]


def _handler(docs: Path, store: RecordStore, token: str) -> type[SimpleHTTPRequestHandler]:
    version = _version(docs)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, directory=str(docs), **kwargs)

        def log_message(self, *args) -> None:
            pass

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            super().end_headers()

        def list_directory(self, path):
            self.send_error(404)

        def _reply(self, status: int, body: str = "", kind: str = "text/plain") -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _asked(self) -> str | None:
            """網址裡隨機文字後面的部分；主機名稱或隨機文字不對就拒絕。"""
            path = self.path.partition("?")[0]
            _, given, *rest = path.split("/", 2) + [""]
            host = f"{HOST}:{self.server.server_address[1]}"
            if self.headers.get("Host") != host or not secrets.compare_digest(
                given.encode(), token.encode()
            ):
                self.close_connection = True
                self._reply(403)
                return None
            self.server.idle = 0
            return rest[0]

        def _body(self) -> bytes | None:
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                self.close_connection = True
                self._reply(413)
                return None
            return self.rfile.read(length)

        def do_GET(self) -> None:
            asked = self._asked()
            if asked is None:
                return
            if asked == "version":
                self._reply(200, version)
            elif asked == "rev":
                self._reply(200, store.load().rev())
            elif asked in ("", "index.html"):
                record = store.load()
                text = json.dumps(record.model_dump(), ensure_ascii=False).replace("<", "\\u003c")
                tag = (
                    f'<script type="application/json" id="record" data-rev="{record.rev()}" '
                    f'data-at="{store.saved_at()}">'
                    f"{text}</script>"
                )
                page = (docs / "index.html").read_text(encoding="utf-8")
                self._reply(200, page.replace(RECORD_MARK, tag, 1), "text/html")
            else:
                self.path = f"/{asked}"
                super().do_GET()

        def do_HEAD(self) -> None:
            self._reply(405)

        def do_PUT(self) -> None:
            asked = self._asked()
            if asked is None or (body := self._body()) is None:
                return
            if asked != "record":
                return self._reply(404)
            try:
                record = Record.model_validate_json(body)
                rev = store.save(record, self.headers.get("If-Match", ""))
            except ValidationError:
                return self._reply(400)
            except Outdated:
                return self._reply(409)
            except OSError:
                return self._reply(500)
            self._reply(200, rev)

        def do_DELETE(self) -> None:
            asked = self._asked()
            if asked is None:
                return
            if asked != "record":
                return self._reply(404)
            store.clear()
            self._reply(200)

        def do_POST(self) -> None:
            asked = self._asked()
            if asked is None or (body := self._body()) is None:
                return
            if asked == "stop":
                self._reply(200)
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            elif asked == "move":
                self._move(parse_qs(body.decode("utf-8", "replace")))
            else:
                self._reply(404)

        def _move(self, form: dict[str, list[str]]) -> None:
            """第一次使用時，接收以前存在瀏覽器裡的紀錄。已經有檔案就不覆蓋。"""
            state = _read_state()
            if not state.get("moved") and not store.exists():

                def old(name: str, empty):
                    try:
                        return json.loads(form[name][0]) or empty
                    except (KeyError, ValueError):
                        return empty

                try:
                    record = Record(
                        accounts=old("jars", {}), past=old("past", []), plan=old("plan", None)
                    )
                    store.save(record, Record().rev())
                except ValidationError:
                    return self._reply(400, "以前的紀錄讀不懂，沒有搬過來。")
            write_private(_state_path(), json.dumps(state | {"moved": True}))
            (docs / MOVE_FILE).unlink(missing_ok=True)
            self.send_response(303)
            self.send_header("Location", f"/{token}/")
            self.send_header("Content-Length", "0")
            self.end_headers()

    return Handler


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows 上這個設定會讓兩個程式同時占用同一個埠。
    allow_reuse_address = os.name != "nt"
    idle = 0


def make_server(docs: Path, port: int = PORT) -> LocalServer:
    state = _read_state()
    token = state.get("token") or secrets.token_urlsafe(24)
    handler = _handler(docs.resolve(), RecordStore(home_dir()), token)
    try:
        server = LocalServer((HOST, port), handler)
    except OSError:
        server = LocalServer((HOST, 0), handler)
    state |= {"token": token, "port": server.server_address[1]}
    write_private(_state_path(), json.dumps(state))
    return server


def serve(docs: Path) -> None:
    server = make_server(docs)

    def stop_when_idle() -> None:
        while server.idle < IDLE_TICKS:
            time.sleep(TICK_SECONDS)
            server.idle += 1
        server.shutdown()

    threading.Thread(target=stop_when_idle, daemon=True).start()
    with server:
        server.serve_forever()


def _ask(state: dict, method: str, path: str) -> str | None:
    if not state.get("port"):
        return None
    connection = http.client.HTTPConnection(HOST, state["port"], timeout=2)
    try:
        connection.request(method, f"/{state['token']}/{path}", headers={"Content-Length": "0"})
        response = connection.getresponse()
        return response.read().decode() if response.status == 200 else None
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def start(docs: Path) -> str | None:
    """確定小程式在背後執行，回傳網址；啟動不了就回傳 None。"""
    docs = docs.resolve()
    wanted = _version(docs)
    running = _ask(_read_state(), "GET", "version")
    if running is not None and running != wanted:
        _ask(_read_state(), "POST", "stop")
        time.sleep(0.8)
    if running != wanted:
        # 指令結束後小程式要繼續執行，所以和目前的終端機分開。
        apart = (
            {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
            if sys.platform == "win32"
            else {"start_new_session": True}
        )
        try:
            subprocess.Popen(
                [sys.executable, "-m", "app.local_page", str(docs)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **apart,
            )
        except OSError:
            return None
    for _ in range(50):
        state = _read_state()
        if _ask(state, "GET", "version") == wanted:
            return f"http://{HOST}:{state['port']}/{state['token']}/"
        time.sleep(0.1)
    return None


def page_to_open(docs: Path) -> tuple[str, bool]:
    """要打開的網址，以及紀錄會不會存進檔案。"""
    docs = docs.resolve()
    index = (docs / "index.html").as_uri()
    move = docs / MOVE_FILE
    move.unlink(missing_ok=True)
    try:
        url = start(docs)
        if url and not _read_state().get("moved") and not RecordStore(home_dir()).exists():
            # 以前的紀錄只有網頁檔自己讀得到，所以先打開它，由它送過來再轉到新網址。
            write_private(move, f"const MOVE_TO = {json.dumps(url + 'move')};")
            return index, True
    except OSError:
        url = None
    return (url, True) if url else (index, False)


if __name__ == "__main__":
    serve(Path(sys.argv[1]))

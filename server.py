"""Run with python3 server.py, then open http://localhost:8765."""
import argparse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
import json
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import urlparse

from poker.engine import Game
from poker.bots import run_until_human
from poker.training import start_postflop, fresh_game

ROOT = Path(__file__).resolve().parent / "web"
SESSIONS = {}
LOCK = threading.Lock()
SESSION_TTL = 24 * 60 * 60


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value, cookie=None):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", f"poker_session={cookie}; HttpOnly; SameSite=Strict; Path=/")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def session(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except Exception:
            pass
        key = cookies["poker_session"].value if "poker_session" in cookies else ""
        now = time.monotonic()
        # Bound memory and do not evict active sessions accidentally.
        for token in list(SESSIONS):
            if now - SESSIONS[token]["seen"] > SESSION_TTL:
                del SESSIONS[token]
        fresh = key not in SESSIONS
        if fresh:
            if len(SESSIONS) >= 64:
                oldest = min(SESSIONS, key=lambda k: SESSIONS[k]["seen"])
                del SESSIONS[oldest]
            key = secrets.token_urlsafe(24)
            SESSIONS[key] = {"game": None, "seen": now}
        SESSIONS[key]["seen"] = now
        return SESSIONS[key], key if fresh else None

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            with LOCK:
                session, cookie = self.session()
                self.reply(200, {"game": session["game"].snapshot() if session["game"] else None}, cookie)
            return
        routes = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                  "/style.css": ("style.css", "text/css"),
                  "/playback.js": ("playback.js", "text/javascript")}
        if path not in routes:
            self.reply(404, {"error": "ページがありません"})
            return
        file, mime = routes[path]
        body = (ROOT / file).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # Local-only, same-origin mutations. This is not a public hosting server.
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://{self.headers.get('Host')}", f"https://{self.headers.get('Host')}"):
            return self.reply(403, {"error": "同じ画面から操作してください"})
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return self.reply(403, {"error": "外部サイトからは操作できません"})
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.reply(415, {"error": "JSON形式が必要です"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError("リクエストのサイズが不正です")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("JSONオブジェクトが必要です")
        except (ValueError, UnicodeDecodeError):
            return self.reply(400, {"error": "リクエストを読み取れませんでした"})
        with LOCK:
            session, cookie = self.session()
            try:
                path = urlparse(self.path).path
                frames = []
                mode = data.get("practice_mode", "normal")
                if mode not in ("normal", "postflop"):
                    raise ValueError("練習モードが不正です")
                if path == "/api/new":
                    seats = data.get("seats", 6)
                    if type(seats) is not int:
                        raise ValueError("人数が不正です")
                    game = Game(seats)
                    if mode == "postflop":
                        game = start_postflop(game)
                    else:
                        game.start_hand()
                    frames.append(game.snapshot())
                    run_until_human(game, frames.append)
                    session["game"] = game
                elif path in ("/api/next", "/api/action"):
                    game = session["game"]
                    if not game:
                        raise ValueError("先に練習を開始してください")
                    if data.get("hand_number") != game.hand_number:
                        raise ValueError("古いハンドへの操作です。画面を再読み込みしてください")
                    if data.get("revision") != len(game.history):
                        raise ValueError("別の画面ですでに進行しています。画面を再読み込みしてください")
                    if path == "/api/next":
                        if not game.done:
                            raise ValueError("現在のハンドを終了してから次へ進んでください")
                        if mode == "postflop":
                            game = start_postflop(game)
                        else:
                            if game.practice_mode == "postflop":
                                game = fresh_game(game)
                            game.start_hand()
                        session["game"] = game
                    else:
                        game.act(0, data.get("action"), data.get("target"))
                    frames.append(game.snapshot())
                    run_until_human(game, frames.append)
                else:
                    return self.reply(404, {"error": "操作がありません"}, cookie)
                self.reply(200, {"game": session["game"].snapshot(), "frames": frames}, cookie)
            except ValueError as exc:
                self.reply(400, {"error": str(exc)}, cookie)
            except Exception:
                import traceback
                traceback.print_exc()
                self.reply(500, {"error": "進行中にエラーが発生しました。新しいセッションで再開してください。"}, cookie)


def main():
    parser = argparse.ArgumentParser(description="無料のローカルポーカー練習")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Poker Room: http://localhost:{args.port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

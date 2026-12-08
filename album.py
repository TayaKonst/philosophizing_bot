"""The album of a child's thoughts: postcards, the gift, and the Mini App API.

A card is earned by writing down what the child said during a lesson: one
card per lesson, whatever number of notes. The first families to collect
CARDS_FOR_GIFT cards get a seat in the author's mini-group.

Files (next to bot.py, one JSON record per line):
  cards.jsonl  {"chat_id", "n", "lesson_id", "title", "question", "quote",
                "name", "age", "at"}
  gifts.jsonl  {"kind": "seat", "chat_id", "seat", "username", "first_name", "at"}
               {"kind": "answer", "chat_id", "text", "at"}

The child's name and age and the chosen card style live in the family's
record in users.json ("child", "card_style"), which only the bot writes.

The Mini App is a static page (webapp/) plus a small JSON API served from a
thread of the bot process, behind Caddy. Every request carries Telegram's
signed initData, so a family only ever sees its own cards. The API thread
only reads files; anything that writes or sends is handed back to the bot's
event loop.
"""
import asyncio
import hashlib
import hmac
import json
import logging
import re
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cards
import texts
from texts import _

logger = logging.getLogger(__name__)

HERE = Path(__file__).parent
CARDS_FILE = HERE / "cards.jsonl"
GIFTS_FILE = HERE / "gifts.jsonl"
USERS_FILE = HERE / "users.json"

CARDS_FOR_GIFT = 5
GIFT_SEATS = 10

_lock = threading.Lock()  # appends and rewrites of the two files above


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue  # a torn line must not hide the rest
    return out


def _append(path: Path, record: dict) -> None:
    with _lock, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def family(chat_id: int) -> dict:
    """The family's users.json record, read-only here."""
    try:
        users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return users.get(str(chat_id)) or {}


# ── Cards ────────────────────────────────────────────────────────────
def cards_of(chat_id: int) -> list[dict]:
    return [c for c in _read(CARDS_FILE) if c.get("chat_id") == chat_id]


def card(chat_id: int, n: int) -> dict | None:
    return next((c for c in cards_of(chat_id) if c.get("n") == n), None)


def has_card_for(chat_id: int, lesson_id: str) -> bool:
    return any(c.get("lesson_id") == lesson_id for c in cards_of(chat_id))


def add_card(chat_id: int, lesson: dict, quote: str, child: dict) -> dict:
    with _lock:
        n = len([c for c in _read(CARDS_FILE) if c.get("chat_id") == chat_id]) + 1
        record = {
            "chat_id": chat_id, "n": n,
            "lesson_id": lesson.get("lesson_id"), "title": lesson.get("title"),
            "question": lesson.get("main_question"), "quote": quote.strip(),
            "name": child.get("name"), "age": child.get("age"), "at": now(),
        }
        with open(CARDS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def update_card(chat_id: int, n: int, **fields) -> dict | None:
    """Rewrite one card in place, e.g. when it was another child's thought."""
    with _lock:
        rows = _read(CARDS_FILE)
        found = None
        for r in rows:
            if r.get("chat_id") == chat_id and r.get("n") == n:
                r.update(fields)
                found = r
        if found is None:
            return None
        tmp = CARDS_FILE.with_name(CARDS_FILE.name + ".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                       encoding="utf-8")
        tmp.replace(CARDS_FILE)
    return found


# ── The gift ─────────────────────────────────────────────────────────
def seats_given() -> list[dict]:
    return [g for g in _read(GIFTS_FILE) if g.get("kind") == "seat"]


def seats_left() -> int:
    return max(0, GIFT_SEATS - len(seats_given()))


def seat_of(chat_id: int) -> int | None:
    return next((g["seat"] for g in seats_given() if g.get("chat_id") == chat_id), None)


def gift_answer(chat_id: int) -> str | None:
    answers = [g for g in _read(GIFTS_FILE)
               if g.get("kind") == "answer" and g.get("chat_id") == chat_id]
    return answers[-1]["text"] if answers else None


def give_seat(chat_id: int, username: str | None, first_name: str | None) -> int | None:
    """The next seat, or None when they are gone or this family has one."""
    with _lock:
        given = [g for g in _read(GIFTS_FILE) if g.get("kind") == "seat"]
        if any(g.get("chat_id") == chat_id for g in given) or len(given) >= GIFT_SEATS:
            return None
        seat = len(given) + 1
        with open(GIFTS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": "seat", "chat_id": chat_id, "seat": seat,
                                "username": username, "first_name": first_name,
                                "at": now()}, ensure_ascii=False) + "\n")
    return seat


def save_gift_answer(chat_id: int, text: str) -> None:
    _append(GIFTS_FILE, {"kind": "answer", "chat_id": chat_id, "text": text, "at": now()})


# ── Drawing ──────────────────────────────────────────────────────────
def card_view(c: dict, seat: int | None = None) -> dict:
    """What cards.render needs for one stored card."""
    n = c.get("n", 1)
    view = dict(quote=c.get("quote", ""), name=c.get("name"), age=c.get("age"),
                title=c.get("title"), question=c.get("question"),
                n=min(n, CARDS_FOR_GIFT), total=CARDS_FOR_GIFT)
    if seat and n == CARDS_FOR_GIFT:
        view.update(seat=seat, seats=GIFT_SEATS)
    return view


def style_of(chat_id: int) -> str:
    style = family(chat_id).get("card_style")
    return style if style in cards.STYLES else "dark"


def png(chat_id: int, n: int, style: str | None = None) -> bytes | None:
    c = card(chat_id, n)
    if c is None:
        return None
    return cards.render(card_view(c, seat=seat_of(chat_id)), style or style_of(chat_id))


# ── Child's name and age ─────────────────────────────────────────────
def years(n: int) -> str:
    if texts.lang() == "en":
        return f"age {n}"
    if n % 10 == 1 and n % 100 != 11:
        word = "год"
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        word = "года"
    else:
        word = "лет"
    return f"{n} {word}"


def parse_child(text: str) -> dict | None:
    """"Миша, 7" → {"name": "Миша", "age": "7 лет"}; None if no name."""
    m = re.search(r"\d{1,2}", text)
    age = years(int(m.group())) if m and 1 <= int(m.group()) <= 18 else None
    name = re.sub(r"\d+|\b(лет|год|года|годиков|годика|years?|old|y\.?o\.?|age|aged)\b", " ", text, flags=re.I)
    name = re.sub(r"[^\w\s\-ёЁ]", " ", name)
    name = " ".join(name.split())[:30]
    if not name:
        return None
    return {"name": name[0].upper() + name[1:], "age": age}


# ── Mini App API ─────────────────────────────────────────────────────
INIT_DATA_TTL = 24 * 3600


def check_init_data(init_data: str, token: str) -> dict | None:
    """The Telegram user ({"id", "username", "first_name"}) if initData is
    genuine and fresh, else None.

    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    try:
        pairs = dict(urllib.parse.parse_qsl(init_data, strict_parsing=True))
    except ValueError:
        return None
    got = pairs.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    want = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(got, want):
        return None
    try:
        if time.time() - int(pairs.get("auth_date", "0")) > INIT_DATA_TTL:
            return None
        user = json.loads(pairs["user"])
        return {"id": int(user["id"]), "username": user.get("username"),
                "first_name": user.get("first_name")}
    except (KeyError, ValueError, TypeError):
        return None


def album_json(chat_id: int) -> dict:
    rec = family(chat_id)
    own = cards_of(chat_id)
    seat = seat_of(chat_id)
    return {
        "child": rec.get("child"),
        "style": style_of(chat_id),
        "styles": {k: _(v) for k, v in cards.STYLE_NAMES.items()},
        "need": CARDS_FOR_GIFT,
        "seats": GIFT_SEATS,
        "seats_left": seats_left(),
        "seat": seat,
        "joined": bool(gift_answer(chat_id)),
        "cards": [{k: c.get(k) for k in ("n", "title", "question", "quote", "name", "age")}
                  for c in own],
    }


class Api:
    """What the HTTP thread needs from the bot.

    `reads[name](user, *args)` are plain functions, safe to run in the
    thread: they only read. `writes[name](user, body)` are coroutines that
    write files or send messages, so they run on the bot's event loop.
    """

    def __init__(self, token: str, loop: asyncio.AbstractEventLoop,
                 reads: dict, writes: dict):
        self.token, self.loop, self.reads, self.writes = token, loop, reads, writes

    def run_on_loop(self, coro, timeout: float = 30):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)


def make_handler(api: Api):
    class Handler(BaseHTTPRequestHandler):
        server_version = "album"

        def log_message(self, fmt, *args):  # no URLs (they carry initData) in logs
            pass

        def _user(self, query: dict) -> dict | None:
            init = self.headers.get("X-Init-Data") or query.get("auth", "")
            return check_init_data(init, api.token) if init else None

        def _send(self, code: int, body: bytes, ctype: str = "application/json",
                  cache: str = "no-store", download: str | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            if download:
                self.send_header("Content-Disposition", f'attachment; filename="{download}"')
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode())

        def do_GET(self):
            url = urllib.parse.urlsplit(self.path)
            query = dict(urllib.parse.parse_qsl(url.query))
            user = self._user(query)
            if user is None:
                return self._json(401, {"error": "auth"})
            uid = user["id"]
            try:
                if url.path == "/api/album":
                    return self._json(200, album_json(uid))
                if url.path == "/api/home" and "home" in api.reads:
                    return self._json(200, api.reads["home"](user))
                m = re.fullmatch(r"/api/lesson/([\w-]+)", url.path)
                if m and "lesson" in api.reads:
                    graph = api.reads["lesson"](user, m.group(1))
                    return self._json(200 if graph else 404, graph or {"error": "no lesson"})
                m = re.fullmatch(r"/api/card/(\d+)\.png", url.path)
                if m:
                    style = query.get("style")
                    body = png(uid, int(m.group(1)), style if style in cards.STYLES else None)
                    if body is None:
                        return self._json(404, {"error": "no card"})
                    return self._send(200, body, "image/png", "private, max-age=300",
                                      download=f"mysl-{m.group(1)}.png" if query.get("download") else None)
            except Exception as exc:
                logger.warning("App API %s failed: %s", url.path, exc)
                return self._json(500, {"error": "failed"})
            self._json(404, {"error": "not found"})

        def do_POST(self):
            url = urllib.parse.urlsplit(self.path)
            user = self._user({})
            if user is None:
                return self._json(401, {"error": "auth"})
            try:
                length = min(int(self.headers.get("Content-Length") or 0), 8192)
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                return self._json(400, {"error": "bad request"})
            m = re.fullmatch(r"/api/(\w+)(?:/(\d+))?", url.path)
            name = m.group(1) if m else None
            if m and m.group(2):  # /api/send/3
                body["n"] = int(m.group(2))
            if name not in api.writes:
                return self._json(404, {"error": "not found"})
            try:
                result = api.run_on_loop(api.writes[name](user, body))
            except Exception as exc:  # a failed send must not kill the thread
                logger.warning("App API %s failed: %s", url.path, exc)
                return self._json(500, {"error": "failed"})
            self._json(400 if "error" in result else 200, result)

    return Handler


def serve(api: Api, port: int) -> ThreadingHTTPServer:
    """Start the API on localhost in a daemon thread; Caddy proxies to it."""
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api))
    threading.Thread(target=server.serve_forever, name="album-api", daemon=True).start()
    logger.info("App API on 127.0.0.1:%d", port)
    return server

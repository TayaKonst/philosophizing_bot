#!/usr/bin/env python3
"""
Send one message to everyone the bot knows.

Recipients come from users.json, which bot.py fills as people press /start —
Telegram offers no way to list a bot's users, so this file is the whole
audience. Anyone who has blocked the bot is recorded and skipped next time.

Run it where the bot's dependencies live:

    ssh sgkids 'cd /opt/philosophizing_bot && venv/bin/python broadcast.py \
        --file message.txt --dry-run'

Drop --dry-run to actually send. Text is sent as plain text unless you pass
--markdown, because a stray * or _ makes Telegram reject the message.
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from telegram import Bot
from telegram.error import Forbidden, RetryAfter, TelegramError

USERS_FILE = Path(__file__).parent / "users.json"

# Telegram caps bulk sending at about 30 messages per second. Stay well under.
DEFAULT_DELAY = 0.05


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_users() -> dict:
    if not USERS_FILE.exists():
        sys.exit(f"{USERS_FILE} not found — nobody has pressed /start yet.")
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))


def save_users(users: dict) -> None:
    tmp = USERS_FILE.with_name(USERS_FILE.name + ".tmp")
    tmp.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(USERS_FILE)


async def deliver(bot: Bot, chat_id: str, text: str, markdown: bool) -> str:
    """Send to one chat. Returns 'sent', 'blocked' or an error description."""
    mode = "Markdown" if markdown else None
    for attempt in (1, 2):
        try:
            await bot.send_message(chat_id, text, parse_mode=mode)
            return "sent"
        except Forbidden:
            # Blocked the bot, or deleted their account. Not worth retrying, ever.
            return "blocked"
        except RetryAfter as exc:
            if attempt == 2:
                return f"rate limited twice ({exc.retry_after}s)"
            print(f"  rate limited, waiting {exc.retry_after}s…")
            await asyncio.sleep(exc.retry_after + 1)
        except TelegramError as exc:
            return f"{type(exc).__name__}: {exc}"
    return "unknown"


async def run(text: str, delay: float, markdown: bool) -> int:
    load_dotenv()
    token = os.getenv("BOT_TOKEN")
    if not token:
        sys.exit("BOT_TOKEN not set — is .env in place?")

    users = load_users()
    recipients = {cid: rec for cid, rec in users.items() if not rec.get("blocked")}
    skipped = len(users) - len(recipients)

    print(f"Получателей: {len(recipients)}" + (f" (пропущено заблокировавших: {skipped})" if skipped else ""))
    print("─" * 60)

    sent = blocked = failed = 0
    async with Bot(token) as bot:
        for chat_id, record in recipients.items():
            name = record.get("first_name") or record.get("username") or chat_id
            result = await deliver(bot, chat_id, text, markdown)
            if result == "sent":
                sent += 1
                record["last_broadcast"] = now()
                print(f"  ok       {name}")
            elif result == "blocked":
                blocked += 1
                record["blocked"] = True
                record["blocked_at"] = now()
                print(f"  заблокировал  {name}")
            else:
                failed += 1
                print(f"  ОШИБКА   {name}: {result}")
            await asyncio.sleep(delay)

    save_users(users)
    print("─" * 60)
    print(f"Отправлено: {sent} · заблокировали: {blocked} · ошибок: {failed}")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Разослать сообщение всем, кого знает бот.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="текст сообщения")
    source.add_argument("--file", help="файл с текстом сообщения")
    parser.add_argument("--dry-run", action="store_true",
                        help="показать, кому и что уйдёт, ничего не отправляя")
    parser.add_argument("--markdown", action="store_true",
                        help="разобрать текст как Markdown (осторожно: * и _ ломают отправку)")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY,
                        help=f"пауза между сообщениями в секундах (по умолчанию {DEFAULT_DELAY})")
    args = parser.parse_args()

    text = Path(args.file).read_text(encoding="utf-8").strip() if args.file else args.text
    if not text:
        sys.exit("Пустой текст — нечего рассылать.")

    if args.dry_run:
        users = load_users()
        recipients = {c: r for c, r in users.items() if not r.get("blocked")}
        print(f"ПРОБНЫЙ ЗАПУСК — ничего не отправлено.\n")
        print(f"Ушло бы {len(recipients)} получателям:")
        for chat_id, record in recipients.items():
            print(f"  {chat_id}  {record.get('first_name') or record.get('username') or ''}")
        print(f"\nРежим разбора: {'Markdown' if args.markdown else 'обычный текст'}")
        print("─" * 60)
        print(text)
        print("─" * 60)
        return 0

    return asyncio.run(run(text, args.delay, args.markdown))


if __name__ == "__main__":
    sys.exit(main())

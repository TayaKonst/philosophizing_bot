"""
Философия для детей 🦉 — Telegram-бот
Ведёт родителей через философские диалоги с детьми.
"""

import asyncio
import html
import json
import logging
import os
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    KeyboardButton,
    MenuButtonWebApp,
    ReplyKeyboardMarkup,
    Update,
    WebAppInfo,
)

import album
import cards
import texts
from texts import _, quote
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    ChatMemberHandler,
    MessageHandler,
    PicklePersistence,
    TypeHandler,
    filters,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# httpx logs full request URLs at INFO level, which would leak BOT_TOKEN
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# ── Conversation states ──────────────────────────────────────────────
(
    CHOOSE_AGE,
    CHOOSE_LESSON,
    SHOW_STORY,
    LEVEL1,
    LEVEL2,
    LEVEL3,
    CLOSING,
    PHILOSOPHER,
    PARENT_SECTION,
) = range(9)

# ── Load lessons ─────────────────────────────────────────────────────
# The English bot is a second copy of this code with BOT_LANG=en and its
# own lessons folder; see texts/__init__.py.
LESSONS_DIR = Path(__file__).parent / os.getenv("LESSONS_DIR", "lessons")
if os.getenv("GIFT") == "off":  # no mini-group to give away in this bot
    album.GIFT_SEATS = 0
# The other language's bot, linked from /start: «🇬🇧 English version».
OTHER_BOT_URL = os.getenv("OTHER_BOT_URL", "")
LESSONS: dict[str, dict[str, Any]] = {}  # lesson_id → lesson data

# Fields this module dereferences directly; a lesson missing one of them
# would raise mid-dialogue, so such a file is skipped at load time instead.
REQUIRED_FIELDS = (
    "lesson_id",
    "title",
    "age_group",
    "theme",
    "intro_text",
    "story",
    "main_question",
    "branches",
    "level3",
    "closing",
)


def load_lessons() -> None:
    """Read every .json file in lessons/ into LESSONS dict.

    A malformed file is logged and skipped: one bad lesson must not take
    the whole bot down. Run validate_lessons.py before deploying to catch
    these on your machine instead of in the service log.
    """
    for path in sorted(LESSONS_DIR.glob("*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            missing = [f for f in REQUIRED_FIELDS if f not in data]
            if missing:
                raise KeyError(", ".join(missing))
        except (OSError, json.JSONDecodeError, KeyError) as exc:
            logger.error("Skipping %s — %s: %s", path.name, type(exc).__name__, exc)
            continue
        LESSONS[data["lesson_id"]] = data
        logger.info("Loaded lesson: %s (%s)", data["lesson_id"], data["title"])


# ── Audience ─────────────────────────────────────────────────────────
USERS_FILE = Path(__file__).parent / "users.json"


def load_users() -> dict:
    """Everyone the bot has met, or an empty dict if nobody yet."""
    if not USERS_FILE.exists():
        return {}
    try:
        return json.loads(USERS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("Could not read %s: %s", USERS_FILE, exc)
        return {}


def save_users(users: dict) -> None:
    """Write through a temp file: a crash must not truncate the audience."""
    tmp = USERS_FILE.with_name(USERS_FILE.name + ".tmp")
    tmp.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(USERS_FILE)


def remember_user(update: Update) -> bool:
    """Record who talked to the bot, so they can be reached later.

    Telegram has no API for listing a bot's users: a chat_id is only
    learnable when the person writes first. Losing this file means losing
    the audience for good. Failures are logged, never raised — bookkeeping
    must not cost anyone their lesson.

    Returns True for someone the bot has never met, so they get the whole
    introduction once.
    """
    user, chat = update.effective_user, update.effective_chat
    if user is None or chat is None:
        return False

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        users = load_users()
        first = str(chat.id) not in users
        record = users.get(str(chat.id)) or {"first_seen": now, "starts": 0}
        record.update(
            username=user.username,
            first_name=user.first_name,
            last_seen=now,
            starts=record.get("starts", 0) + 1,
            blocked=False,
        )
        users[str(chat.id)] = record
        save_users(users)
    except (OSError, ValueError) as exc:
        logger.warning("Could not record chat %s: %s", chat.id, exc)
        return False
    return first


# ── What the child said ──────────────────────────────────────────────
NOTES_FILE = Path(__file__).parent / "notes.jsonl"

NOTE_PROMPT = (
    _("✍️ Напишите одним сообщением, что сказал ребёнок или какой вопрос задал.\n\n"
    "Лучше дословно — дословные ответы и есть самое интересное. "
    "Если это было во время урока, бот пришлёт открытку с мыслью ребёнка.\n\n"
    "Эти ответы собираются в коллекцию — из них вырастают новые уроки. "
    "Свои записи можно посмотреть командой /notes, удалить — командой /mydata.")
)


def append_note(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str) -> int:
    """Append what the child said, an answer or a question, to the corpus.

    Returns how many this chat has saved. Append-only JSON Lines rather than
    one rewritten JSON: the file only ever grows, and a crash mid-write can
    cost the last line instead of the lot.
    """
    chat = update.effective_chat
    lesson = current_lesson(ctx) or {}
    branch = current_branch(ctx, lesson) or {}
    record = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chat_id": chat.id if chat else None,
        "lesson_id": lesson.get("lesson_id"),
        "lesson_title": lesson.get("title"),
        "age_group": lesson.get("age_group"),
        "branch": branch.get("label"),
        "text": text,
    }
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return len(own_notes(chat.id)) if chat else 0


def own_notes(chat_id: int) -> list[dict]:
    """Everything this chat has saved, oldest first."""
    if not NOTES_FILE.exists():
        return []
    notes = []
    with open(NOTES_FILE, encoding="utf-8") as f:
        for line in f:
            try:
                record = json.loads(line)
            except ValueError:
                continue  # a torn line must not hide the rest
            if record.get("chat_id") == chat_id:
                notes.append(record)
    return notes


# ── Finished lessons ─────────────────────────────────────────────────
COMPLETIONS_FILE = Path(__file__).parent / "completions.jsonl"


def record_completion(update: Update, lesson: dict) -> None:
    chat = update.effective_chat
    record_completion_for(chat.id if chat else None, lesson)


def record_completion_for(chat_id: int | None, lesson: dict) -> None:
    """Note that a family reached the end of a lesson.

    Starts were already counted; finishes are the number that actually says
    whether a lesson works. Failures are swallowed: no statistic is worth
    interrupting the closing screen.
    """
    try:
        with open(COMPLETIONS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "chat_id": chat_id,
                "lesson_id": lesson.get("lesson_id"),
                "lesson_title": lesson.get("title"),
                "age_group": lesson.get("age_group"),
            }, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("Could not record completion: %s", exc)

    # Also kept per family, so the menu can show what is already behind them.
    lesson_id = lesson.get("lesson_id")
    if not chat_id or not lesson_id:
        return
    try:
        users = load_users()
        record = users.get(str(chat_id))
        if record is None:
            return
        done = record.setdefault("completed", [])
        if lesson_id not in done:
            done.append(lesson_id)
            save_users(users)
    except (OSError, ValueError) as exc:
        logger.warning("Could not mark %s complete for %s: %s", lesson_id, chat_id, exc)


STEPS_FILE = Path(__file__).parent / "steps.jsonl"


def record_step(update: Update, lesson: dict, step: str, detail: str | None = None) -> None:
    chat = update.effective_chat
    record_step_for(chat.id if chat else None, lesson, step, detail)


def record_step_for(chat_id: int | None, lesson: dict, step: str, detail: str | None = None,
                    via: str | None = None) -> None:
    """Note how far into a lesson a family got.

    Completions alone say which lessons get finished, not where the others
    stop. One line per screen reached — story read, answer chosen, ending
    reached — is enough to see where a lesson loses people. `via` is "app"
    for steps taken in the Mini App.
    """
    try:
        with open(STEPS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "chat_id": chat_id,
                "lesson_id": lesson.get("lesson_id"),
                "step": step,
                "detail": detail,
                **({"via": via} if via else {}),
            }, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("Could not record step: %s", exc)


def completed_lessons(chat_id: int) -> set[str]:
    """Which lessons this family has already finished."""
    record = load_users().get(str(chat_id)) or {}
    return set(record.get("completed", []))


def read_lines(path: Path) -> list[dict]:
    """Every intact record in an append-only file."""
    if not path.exists():
        return []
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    return records


# ── Interest in a live group ─────────────────────────────────────────
SIGNUPS_FILE = Path(__file__).parent / "signups.jsonl"

# Off while the author decides whether to teach groups at all. Turning it on
# brings back the closing button and /group; nothing else needs changing.
GROUP_OPEN = False

GROUP_CLOSED = _("Запись на занятия пока закрыта. Уроки в боте работают как обычно — /start.")

SIGNUP_PROMPT = (
    _("🎓 <b>Занятия с автором бота</b>\n\n"
    "Это живые занятия онлайн: небольшая группа, раз в неделю, ведёт автор бота.\n\n"
    "Напишите одним сообщением <b>город или часовой пояс</b> и <b>возраст ребёнка</b>. "
    "Например: «Бали, 9 лет».\n\n"
    "Это ещё не запись и не оплата. Пока собираются заявки, чтобы понять, "
    "в каких часовых поясах живут семьи и какое время подойдёт всем. "
    "Когда группа соберётся, вам напишут лично. Удалить заявку можно командой /mydata.")
)


def append_signup(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    """Record interest in a live group.

    Unlike a note, this keeps the username: the whole point is being able to
    write back. The parent asked to be contacted by tapping the button.
    """
    user, chat = update.effective_user, update.effective_chat
    lesson = current_lesson(ctx) or {}
    record = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chat_id": chat.id if chat else None,
        "username": user.username if user else None,
        "first_name": user.first_name if user else None,
        "answer": text,
        "after_lesson": lesson.get("title"),
        "age_group": lesson.get("age_group"),
    }
    with open(SIGNUPS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def has_signed_up(chat_id: int) -> bool:
    """So the button stops showing to someone who already asked."""
    if not SIGNUPS_FILE.exists():
        return False
    with open(SIGNUPS_FILE, encoding="utf-8") as f:
        for line in f:
            try:
                if json.loads(line).get("chat_id") == chat_id:
                    return True
            except ValueError:
                continue
    return False


# ── Postcards and the gift ───────────────────────────────────────────
# A note written during a lesson becomes a postcard with the child's words;
# five such lessons earn one of the first ten seats in the author's
# mini-group. Data and drawing live in album.py and cards.py.
ALBUM_URL = os.getenv("ALBUM_URL", "").rstrip("/")  # the Mini App; empty = no album button
ALBUM_PORT = int(os.getenv("ALBUM_PORT", "0") or 0)

GIFT_LINE = (
    _("\n\n🎁 <b>Подарок.</b> После урока запишите, что сказал ребёнок, — и бот пришлёт "
    "открытку с его мыслью. Первым {seats} семьям, которые соберут {need} открыток, "
    "я дарю бесплатное место в мини-группе — живое философское занятие со мной онлайн.")
)
CHILD_PROMPT = (
    _("Как зовут ребёнка и сколько ему лет? Это будет на открытке.\n\n"
    "Например: «Миша, 7».")
)
GIFT_JOIN_PROMPT = (
    _("🎁 <b>Мини-группа</b>\n\n"
    "Напишите одним сообщением <b>город или часовой пояс</b> и <b>возраст ребёнка</b>. "
    "Например: «Бали, 9 лет».\n\n"
    "Я соберу группу во время, которое подойдёт всем, и напишу вам лично.")
)


def gift_line() -> str:
    left = album.seats_left()
    return GIFT_LINE.format(seats=album.GIFT_SEATS, need=album.CARDS_FOR_GIFT) if left else ""


def progress_hint(chat_id: int) -> str:
    """One line under the rating question: where the family stands."""
    if album.seat_of(chat_id) or not album.seats_left():
        return ""
    have = len(album.cards_of(chat_id))
    return _("\n\n🎁 Запишите, что сказал ребёнок, — и бот пришлёт открытку с его мыслью. "
             "Собрано открыток: {have} из {need}.").format(have=have, need=album.CARDS_FOR_GIFT)


def album_button(label: str = _("📖 Альбом мыслей"), where: str = "album") -> InlineKeyboardButton | None:
    return InlineKeyboardButton(label, web_app=WebAppInfo(f"{ALBUM_URL}/?open={where}")) if ALBUM_URL else None


def card_markup(n: int, gift: bool = False) -> InlineKeyboardMarkup:
    rows = []
    if gift:
        rows.append([InlineKeyboardButton(_("🎁 Записаться в группу"), callback_data="gift:join")])
    rows.append([InlineKeyboardButton(_("🎨 Другой стиль"), callback_data=f"card:style:{n}"),
                 InlineKeyboardButton(_("👧 Другой ребёнок"), callback_data=f"card:child:{n}")])
    button = album_button()
    if button:
        rows.append([button])
    return InlineKeyboardMarkup(rows)


def card_caption(chat_id: int, c: dict, fresh_seat: int | None = None) -> str:
    n, need = c["n"], album.CARDS_FOR_GIFT
    if fresh_seat:
        return _("🎉 <b>Пять мыслей собраны!</b>\n\n"
                 "Как и обещала, дарю вам место в мини-группе — № {seat} из "
                 "{seats}. Нажмите кнопку, чтобы я знала, когда и для кого "
                 "собирать группу.").format(seat=fresh_seat, seats=album.GIFT_SEATS)
    if n < need and not album.seat_of(chat_id) and album.seats_left():
        left = need - n
        return _("🎁 Открытка {n} из {need}. Ещё {left} — и место в мини-группе "
                 "со мной ваше.").format(n=n, need=need, left=left)
    return _("✨ Открытка № {n}").format(n=n)


async def send_card(bot, chat_id: int, c: dict, fresh_seat: int | None = None) -> None:
    style = album.style_of(chat_id)
    seat = fresh_seat or album.seat_of(chat_id)
    image = await asyncio.to_thread(cards.render, album.card_view(c, seat=seat), style)
    gift = bool(fresh_seat) or (seat and c["n"] == album.CARDS_FOR_GIFT
                                and not album.gift_answer(chat_id))
    await bot.send_photo(chat_id, image, caption=card_caption(chat_id, c, fresh_seat),
                         reply_markup=card_markup(c["n"], bool(gift)), parse_mode="HTML")


async def notify_admin(bot, text: str) -> None:
    if not ADMIN_CHAT_ID:
        return
    try:
        await bot.send_message(int(ADMIN_CHAT_ID), text)
    except (TelegramError, ValueError) as exc:
        logger.warning("Could not notify the author: %s", exc)


def card_waits_for_name(update: Update, ctx: ContextTypes.DEFAULT_TYPE, quote: str) -> bool:
    """A card is due but the child's name is unknown: hold the card and ask.

    The caller puts CHILD_PROMPT into its own reply, so the question sits in
    the same message as the lesson's next button instead of below it.
    """
    chat, lesson = update.effective_chat, current_lesson(ctx)
    if chat is None or lesson is None or album.has_card_for(chat.id, lesson["lesson_id"]):
        return False
    if (load_users().get(str(chat.id)) or {}).get("child"):
        return False
    ctx.user_data["card_pending"] = {"lesson_id": lesson["lesson_id"], "quote": quote}
    ctx.user_data["awaiting"] = "child"
    return True


async def make_card(update: Update, ctx: ContextTypes.DEFAULT_TYPE, quote: str) -> None:
    """Turn the note just saved into a card, once per lesson."""
    chat, user = update.effective_chat, update.effective_user
    lesson = current_lesson(ctx)
    if chat is None or lesson is None or album.has_card_for(chat.id, lesson["lesson_id"]):
        return
    if card_waits_for_name(update, ctx, quote):
        await update.message.reply_text(CHILD_PROMPT)
        return
    child = (load_users().get(str(chat.id)) or {}).get("child")
    c, seat = await award_card(ctx.bot, chat.id, user.username if user else None,
                               user.first_name if user else None, lesson, quote, child)
    await send_card(ctx.bot, chat.id, c, fresh_seat=seat)


async def award_card(bot, chat_id: int, username: str | None, first_name: str | None,
                     lesson: dict, quote: str, child: dict) -> tuple[dict, int | None]:
    """Store the card; on the fifth, take a seat and tell the author."""
    c = album.add_card(chat_id, lesson, quote, child)
    seat = None
    if c["n"] == album.CARDS_FOR_GIFT:
        if not album.GIFT_SEATS:
            pass
        elif ADMIN_CHAT_ID and str(chat_id) == ADMIN_CHAT_ID:
            seat = len(album.seats_given()) + 1  # shown to the author, never taken
        else:
            seat = album.give_seat(chat_id, username, first_name)
            if seat:
                handle = f"@{username}" if username else f"id {chat_id}"
                await notify_admin(bot, f"🎁 Сертификат № {seat} из {album.GIFT_SEATS}: "
                                        f"{first_name or _('без имени')} {handle}")
    return c, seat


def set_child(chat_id: int, child: dict) -> None:
    users = load_users()
    record = users.get(str(chat_id))
    if record is not None:
        record["child"] = child
        save_users(users)


def set_style(chat_id: int, style: str) -> None:
    users = load_users()
    record = users.get(str(chat_id))
    if record is not None:
        record["card_style"] = style
        save_users(users)


async def got_child(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    """The name and age arrived: draw the waiting card, or redraw one."""
    chat = update.effective_chat
    child = album.parse_child(text)
    if child is None:
        ctx.user_data["awaiting"] = "child"
        await update.message.reply_text(_("Не поняла имя 🙂 ") + CHILD_PROMPT)
        return
    set_child(chat.id, child)
    redo = ctx.user_data.pop("card_redo", None)
    if redo:
        c = album.update_card(chat.id, redo, name=child["name"], age=child["age"])
        if c:
            await send_card(ctx.bot, chat.id, c)
        return
    pending = ctx.user_data.pop("card_pending", None)
    if pending:
        await make_card(update, ctx, pending["quote"])
        # The lesson's next button is up above the card now: bring it down.
        onward = ctx.user_data.get("next_pending")
        if isinstance(onward, dict):
            await update.message.reply_text(
                _("Продолжим урок 👇"), reply_markup=kbd([(onward["label"], onward["data"])]))


async def card_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """🎨 another look for this card, or 👧 it was another child."""
    q = update.callback_query
    await q.answer()
    chat = update.effective_chat
    _kind, action, n = q.data.split(":")
    c = album.card(chat.id, int(n))
    if c is None:
        return
    if action == "child":
        ctx.user_data["card_redo"] = int(n)
        ctx.user_data["awaiting"] = "child"
        await q.message.reply_text(CHILD_PROMPT)
        return
    style = "paper" if album.style_of(chat.id) == "dark" else "dark"
    set_style(chat.id, style)
    image = await asyncio.to_thread(album.png, chat.id, int(n), style)
    try:
        await q.edit_message_media(
            InputMediaPhoto(image, caption=q.message.caption_html, parse_mode="HTML"),
            reply_markup=q.message.reply_markup)
    except BadRequest as exc:
        logger.warning("Could not restyle card: %s", exc)


async def gift_join(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    chat = update.effective_chat
    if not album.seat_of(chat.id) and not (ADMIN_CHAT_ID and str(chat.id) == ADMIN_CHAT_ID):
        await q.message.reply_text(_("Места в мини-группе пока закончились 🙏"))
        return
    ctx.user_data["awaiting"] = "gift"
    await q.message.reply_text(GIFT_JOIN_PROMPT, parse_mode="HTML")


async def got_gift_answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    chat, user = update.effective_chat, update.effective_user
    album.save_gift_answer(chat.id, text[:500])
    await update.message.reply_text(
        _("Записала: «{text}». Напишу вам лично, когда соберётся группа 🦉").format(text=text[:500]))
    who = (user.first_name if user else None) or _("без имени")
    handle = f"@{user.username}" if user and user.username else f"id {chat.id}"
    await notify_admin(ctx.bot, f"🎁 {who} {handle} (место № {album.seat_of(chat.id)}): {text[:500]}")


async def show_album(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/album: the button that opens the Mini App, or the cards themselves."""
    chat = update.effective_chat
    own = album.cards_of(chat.id) if chat else []
    button = album_button(_("📖 Открыть альбом"))
    if button:
        await update.message.reply_text(
            _("Ваш альбом мыслей: открыток {n}.").format(n=len(own)),
            reply_markup=InlineKeyboardMarkup([[button]]))
        return
    if not own:
        await update.message.reply_text(
            _("Открыток пока нет. После урока нажмите «Записать, что сказал ребёнок» — "
            "и бот пришлёт открытку с его мыслью."))
        return
    for c in own[-5:]:
        await send_card(ctx.bot, chat.id, c)


# ── The Mini App ─────────────────────────────────────────────────────
# The app shows the same lessons as the chat. Every text is built here, by
# the functions the chat uses, so the app only lays out screens: a lesson
# never says one thing in the chat and another in the app.
AGE_GROUPS = {"5-8": _("Первые вопросы"), "9-12": _("Глубже")}
APP_STEPS = ("start", "story", "branch", "level3", "done")


def lesson_graph(lesson: dict) -> dict:
    """The whole lesson as screens, for the app to walk."""
    level3_map = {item["id"]: item for item in lesson["level3"]}
    branches = []
    for b in lesson["branches"]:
        routes = []
        for r in routes_for(b, level3_map):
            screens = level3_screens(lesson, level3_map[r["to"]], r["say"])
            routes.append({
                "label": r["label"], "to": r["to"],
                "screens": [{"html": html_, "next": NEXT_LABELS.get(screens[k + 1][0])
                             if k + 1 < len(screens) else None}
                            for k, (_, html_) in enumerate(screens)],
            })
        branches.append({
            "id": b["id"], "label": b["label"], "text": branch_text(lesson, b),
            "follow_up": follow_up_text(b) if follow_up_on_own_screen(lesson, b) else None,
            "routes": routes, "closing": closing_text(lesson, b),
        })
    question = f"<b>{e(lesson['main_question'])}</b>"
    if lesson.get("main_question_hint"):
        question += f"\n\n<i>{e(lesson['main_question_hint'])}</i>"
    skill = lesson.get("skill") or ""
    following = next_lesson_for(lesson)
    return {
        "id": lesson["lesson_id"], "title": lesson["title"], "theme": lesson["theme"],
        "duration": lesson.get("duration_minutes", "10–15"), "age_group": lesson["age_group"],
        "intro": [text for text, _ in lesson_intro_parts(lesson)],
        "story": story_message(lesson), "question": question, "branches": branches,
        "child_question": CHILD_QUESTION,
        "skill": {"key": skill, **{k: SKILLS[skill][k] for k in ("name", "step")}}
                 if skill in SKILLS else None,
        "method": method_text(skill) if skill in METHOD else None,
        "parent": parent_blocks(lesson)[1:],
        "next": {"id": following["lesson_id"], "title": following["title"]} if following else None,
    }


def app_home(user: dict) -> dict:
    chat_id = user["id"]
    record = load_users().get(str(chat_id)) or {}
    done = set(record.get("completed", []))
    ages = {}
    for key, name in AGE_GROUPS.items():
        ages[key] = {"name": name, "lessons": [{
            "id": l["lesson_id"], "title": l["title"], "theme": l["theme"],
            "duration": l.get("duration_minutes", "10–15"),
            "step": SKILLS.get(l.get("skill") or "", {}).get("step"),
            "done": l["lesson_id"] in done,
        } for l in lessons_for_age(key)]}
    return {
        "intro": INTRO_SHORT, "onboarding": list(ONBOARDING), "gift_line": gift_line().strip(),
        "probes": PROBES, "stuck": STUCK, "origins": ORIGINS,
        "ages": ages, "child": record.get("child"),
        "cards": len(album.cards_of(chat_id)), "need": album.CARDS_FOR_GIFT,
        "seats_left": album.seats_left(), "seat": album.seat_of(chat_id), "lang": texts.lang(), "gift": bool(album.GIFT_SEATS),
        "ratings": RATINGS, "rate_prompt": RATE_PROMPT,
    }


def app_lesson(user: dict, lesson_id: str) -> dict | None:
    lesson = LESSONS.get(lesson_id)
    if lesson is None:
        return None
    graph = lesson_graph(lesson)
    graph["has_card"] = album.has_card_for(user["id"], lesson_id)
    return graph


def remember_app_user(user: dict) -> None:
    """Someone who opened the app straight from the bot's profile is still a family."""
    users = load_users()
    key = str(user["id"])
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    record = users.get(key) or {"first_seen": now, "starts": 0, "via": "app"}
    record.update(username=user.get("username"), first_name=user.get("first_name"),
                  last_seen=now)
    users[key] = record
    save_users(users)


_pending_app_cards: dict[int, dict] = {}  # chat_id → the note waiting for a name


def card_json(c: dict, seat: int | None) -> dict:
    out = {k: c.get(k) for k in ("n", "title", "question", "quote", "name", "age")}
    out["seat"] = seat
    return out


def start_album_api(app: Application) -> None:
    """Serve the Mini App's data from this process; writes run on the loop."""
    if not ALBUM_PORT:
        return

    async def style(user: dict, body: dict) -> dict:
        if body.get("style") not in cards.STYLES:
            return {"error": "style"}
        set_style(user["id"], body["style"])
        return {"ok": True}

    async def send(user: dict, body: dict) -> dict:
        c = album.card(user["id"], int(body.get("n", 0)))
        if c:
            await send_card(app.bot, user["id"], c)
        return {"ok": bool(c)}

    async def join(user: dict, body: dict) -> dict:
        if not album.seat_of(user["id"]) and str(user["id"]) != ADMIN_CHAT_ID:
            return {"error": "no seat"}
        app.user_data[user["id"]]["awaiting"] = "gift"  # the next message is the answer
        await app.bot.send_message(user["id"], GIFT_JOIN_PROMPT, parse_mode="HTML")
        return {"ok": True}

    async def step(user: dict, body: dict) -> dict:
        lesson = LESSONS.get(body.get("lesson_id") or "")
        name = body.get("step")
        if lesson is None or name not in APP_STEPS:
            return {"error": "step"}
        remember_app_user(user)
        detail = body.get("detail")
        record_step_for(user["id"], lesson, name, str(detail)[:40] if detail else None, via="app")
        if name == "done":
            record_completion_for(user["id"], lesson)
        return {"ok": True}

    async def note(user: dict, body: dict) -> dict:
        lesson = LESSONS.get(body.get("lesson_id") or "")
        text = (body.get("text") or "").strip()[:1000]
        if lesson is None or not text:
            return {"error": "note"}
        remember_app_user(user)
        branch = next((b for b in lesson["branches"] if b["id"] == body.get("branch")), {})
        with open(NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "chat_id": user["id"], "lesson_id": lesson["lesson_id"],
                "lesson_title": lesson["title"], "age_group": lesson["age_group"],
                "branch": branch.get("label"), "text": text, "via": "app",
            }, ensure_ascii=False) + "\n")
        if album.has_card_for(user["id"], lesson["lesson_id"]):
            return {"ok": True, "card": None}
        child = (load_users().get(str(user["id"])) or {}).get("child")
        if not child:
            _pending_app_cards[user["id"]] = {"lesson_id": lesson["lesson_id"], "quote": text}
            return {"ok": True, "needs_child": True}
        c, seat = await award_card(app.bot, user["id"], user.get("username"),
                                   user.get("first_name"), lesson, text, child)
        return {"ok": True, "card": card_json(c, seat)}

    async def child(user: dict, body: dict) -> dict:
        parsed = album.parse_child(body.get("text") or "")
        if parsed is None:
            return {"error": "name"}
        remember_app_user(user)
        set_child(user["id"], parsed)
        pending = _pending_app_cards.pop(user["id"], None)
        lesson = LESSONS.get((pending or {}).get("lesson_id") or "")
        if not pending or lesson is None or album.has_card_for(user["id"], lesson["lesson_id"]):
            return {"ok": True, "child": parsed, "card": None}
        c, seat = await award_card(app.bot, user["id"], user.get("username"),
                                   user.get("first_name"), lesson, pending["quote"], parsed)
        return {"ok": True, "child": parsed, "card": card_json(c, seat)}

    async def rate(user: dict, body: dict) -> dict:
        lesson = LESSONS.get(body.get("lesson_id") or "")
        rating = body.get("rating")
        if lesson is None or rating not in RATINGS:
            return {"error": "rate"}
        with open(FEEDBACK_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "chat_id": user["id"], "lesson_id": lesson["lesson_id"], "rating": rating,
                "via": "app",
            }, ensure_ascii=False) + "\n")
        return {"ok": True, "text": rating_reply(rating, lesson)}

    api = album.Api(
        app.bot.token, asyncio.get_running_loop(),
        reads={"home": app_home, "lesson": app_lesson},
        writes={"style": style, "send": send, "join": join, "step": step,
                "note": note, "child": child, "rate": rate},
    )
    album.serve(api, ALBUM_PORT)


# ── How the conversation went ────────────────────────────────────────
FEEDBACK_FILE = Path(__file__).parent / "feedback.jsonl"

RATE_PROMPT = _("Как прошёл разговор? Одно нажатие — так уроки становятся лучше.")

RATINGS = {
    "good": _("🔥 Разговорились"),
    "short": _("🙂 Отвечал коротко"),
    "bad": _("😕 Не получилось"),
}

REMIND_AFTER = timedelta(days=2)


def rating_reply(rating: str, lesson: dict) -> str:
    """What to try next, given how this one went."""
    if rating == "good":
        return (
            _("Здорово! Если ребёнок сказал что-то, что хочется сохранить, — "
            "запишите это кнопкой выше.\n\n"
            "Следующий разговор можно через несколько дней: регулярность важнее, "
            "чем длина.")
        )
    if rating == "short":
        return (
            _("Короткие ответы — это нормально, особенно в первых разговорах.\n\n"
            "В следующий раз дайте ребёнку подольше подумать после вопроса, а потом "
            "попробуйте уточнить, о чём он думает: «Что ты имеешь в виду?», "
            "«Почему ты так думаешь?», «Можешь привести пример?»\n\n"
            "Если ребёнок говорит «не знаю», попробуйте дать свой вариант ответа "
            "и спросить: «А ты как думаешь, так может быть?»\n\n"
            "Ещё можно нажать кнопку <b>{stuck}</b>: там подсказки и вопросы, "
            "которые помогут разговорить ребёнка. Она есть и под вопросами урока."
        ).format(stuck=BTN_STUCK))
    thought = (lesson.get("closing") or {}).get("thought_prompt")
    text = _("Так бывает, и это не провал: не каждый вечер подходит для разговора.\n\n")
    if thought:
        text += _(
            "Попробуйте мини-версию: в другой день, за ужином или по дороге, "
            "задайте только один вопрос — <b>«{thought}»</b> — и просто "
            "послушайте."
        ).format(thought=e(thought))
    else:
        text += _("Попробуйте в другой день задать только главный вопрос и просто послушать.")
    return text


async def rate_lesson(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Record how the conversation went and answer with what to try next.

    Works outside the conversation, so the buttons still answer after the
    parent has moved on to the menu or another lesson.
    """
    q = update.callback_query
    await q.answer()
    try:
        _kind, lesson_id, rating = q.data.split(":")
    except ValueError:
        return
    if rating not in RATINGS:
        return
    # Answered: what stays in its place is the reply, so it must not be removed.
    if ctx.user_data.get("rate_message") == q.message.message_id:
        ctx.user_data.pop("rate_message")
    lesson = LESSONS.get(lesson_id) or {}
    chat = update.effective_chat
    try:
        with open(FEEDBACK_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "chat_id": chat.id if chat else None,
                "lesson_id": lesson_id,
                "rating": rating,
            }, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("Could not record feedback: %s", exc)

    text = f"{RATINGS[rating]}\n\n{rating_reply(rating, lesson)}"
    buttons = [(_("⏰ Напомнить через два дня"), f"remind:{lesson_id}")]
    if rating == "short":  # the reply sends the parent there
        buttons.append((BTN_STUCK, "stuck"))
    markup = kbd(buttons)
    await q.edit_message_text(text, reply_markup=markup, parse_mode="HTML")


async def set_reminder(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Ask to be reminded: one message, two days later, then nothing more.

    Opt-in and one-off on purpose. Kept in users.json rather than in the job
    queue, so a restart of the bot does not forget it.
    """
    q = update.callback_query
    await q.answer()
    chat = update.effective_chat
    lesson_id = q.data.split(":", 1)[1]
    if chat is None:
        return
    try:
        users = load_users()
        record = users.get(str(chat.id))
        if record is None:
            return
        due = datetime.now(timezone.utc) + REMIND_AFTER
        record["remind_at"] = due.isoformat(timespec="seconds")
        record["remind_lesson"] = lesson_id
        save_users(users)
    except (OSError, ValueError) as exc:
        logger.warning("Could not set reminder for %s: %s", chat.id, exc)
        return
    await q.edit_message_text(
        _("⏰ Хорошо, напомню через два дня — один раз.\n\n"
        "Маленькая привычка работает лучше большой: пять минут разговора "
        "за ужином — уже достаточно.")
    )


def reminder_message(lesson: dict) -> tuple[str, InlineKeyboardMarkup]:
    """The reminder itself: a tiny version first, a whole lesson second."""
    text = _("🦉 <b>Напоминание</b>\n\nСегодня можно поговорить с ребёнком — хватит пяти минут.\n\n")
    thought = (lesson.get("closing") or {}).get("thought_prompt")
    if thought:
        text += _("Мини-версия — один вопрос за ужином или по дороге:\n<b>«{thought}»</b>\n\n").format(thought=e(thought))
    following = next_lesson_for(lesson) if lesson else None
    if following:
        text += _("А если есть время на целый урок — следующий: «{title}».").format(title=e(following['title']))
    return text, kbd([(_("🦉 Начать разговор"), "go_start")])


async def send_due_reminders(app: Application) -> None:
    """Deliver every reminder whose time has come.

    Due entries are cleared and saved before anything is sent, with no await
    in between, so a slow or failing send can never deliver one twice.
    """
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        users = load_users()
        due = [(cid, r.get("remind_lesson")) for cid, r in users.items()
               if r.get("remind_at") and r["remind_at"] <= now and not r.get("blocked")]
        if not due:
            return
        for cid, _when in due:
            users[cid].pop("remind_at", None)
            users[cid].pop("remind_lesson", None)
        save_users(users)
    except (OSError, ValueError) as exc:
        logger.warning("Could not read reminders: %s", exc)
        return

    for cid, lesson_id in due:
        text, markup = reminder_message(LESSONS.get(lesson_id or "") or {})
        try:
            await app.bot.send_message(int(cid), text, reply_markup=markup, parse_mode="HTML")
        except Exception as exc:  # a blocked chat must not stop the others
            logger.warning("Could not deliver reminder to %s: %s", cid, exc)


REMINDER_CHECK_SECONDS = 600


async def reminder_loop(app: Application) -> None:
    """Check for due reminders every few minutes, for as long as the bot runs."""
    while True:
        await asyncio.sleep(REMINDER_CHECK_SECONDS)
        try:
            await send_due_reminders(app)
        except Exception:  # the loop must outlive any one bad pass
            logger.exception("Reminder pass failed")


async def track_membership(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Record a block or an unblock the moment it happens.

    Telegram reports this as my_chat_member; without it the only way to learn
    that someone left is a failed broadcast, which can be months late.
    """
    member = update.my_chat_member
    chat = update.effective_chat
    if member is None or chat is None or chat.type != "private":
        return

    blocked = member.new_chat_member.status == "kicked"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        users = load_users()
        record = users.get(str(chat.id)) or {"first_seen": now, "starts": 0}
        record["blocked"] = blocked
        record["blocked_at" if blocked else "unblocked_at"] = now
        if member.from_user:
            record.setdefault("first_name", member.from_user.first_name)
            record.setdefault("username", member.from_user.username)
        users[str(chat.id)] = record
        save_users(users)
    except (OSError, ValueError) as exc:
        logger.warning("Could not record membership for %s: %s", chat.id, exc)
    logger.info("%s %s the bot", chat.id, "blocked" if blocked else "unblocked")


# ── Onboarding ───────────────────────────────────────────────────────
# The first /start shows only this; the three long screens below wait
# behind «Как это устроено» for whoever wants them.
INTRO_SHORT = (
    _("🦉 <b>Философия для детей</b>\n\n"
    "Короткие разговоры с ребёнком о дружбе, правде, страхе и красоте — 10–20 минут.\n\n"
    "Вы читаете вслух историю и задаёте вопрос. Отмечаете, что ответил ребёнок, — "
    "бот подсказывает, что спросить дальше. Правильных ответов здесь нет: "
    "важно, чтобы ребёнок думал сам.")
)
BTN_HOW_LONG = (_("📖 Как это устроено"), "onb:0:s")
# What the bot is, how the course climbs, and what matters most. Shown in
# full on the first /start and again under "Как это работает".
ONBOARDING = (
    _("🦉 <b>Философия для детей</b>\n\n"
    "Этот бот помогает вести с ребёнком философские разговоры: о дружбе, правде, "
    "страхе, красоте, о том, что честно, а что нет.\n\n"
    "Бот не разговаривает с ребёнком — разговариваете вы. Вы читаете вслух короткую "
    "историю, задаёте вопрос, отмечаете кнопкой, что ответил ребёнок, — и бот "
    "подсказывает, куда повести разговор дальше. Один разговор занимает 10–20 минут.\n\n"
    "🤝 <b>Здесь умышленно нет искусственного интеллекта.</b> Мне как автору курса "
    "важно, чтобы это был живой разговор родителя и ребёнка. Основа философской "
    "практики — умение думать самому, по-человечески, и учиться этому должны оба. "
    "Поэтому здесь нет готовых ответов: только схема и подсказки, как можно повести "
    "разговор. А все истории, вопросы, примеры и подсказки заранее подготовлены "
    "и проверены мной — автором курса и преподавателем философии.\n\n"
    "👂 <b>Слушайте ребёнка и не подводите его к «правильному» ответу</b> — такого ответа "
    "здесь нет. Цель не в том, чтобы ребёнок узнал, «как правильно», "
    "а в том, чтобы он научился думать сам: замечать свою мысль, объяснять её "
    "и проверять. И учится здесь не только ребёнок: вести такой разговор — тоже "
    "умение, и вы будете осваивать его от урока к уроку."),

    _("📚 <b>Уроки идут от простого к сложному</b>\n\n"
    "После каждого ответа ребёнка вы делаете два шага — так работают с детьми "
    "философы-практики:\n"
    "— просите раскрыть ответ: «Почему ты так думаешь?», а если ответ непонятен — "
    "«Что ты имеешь в виду?» "
    "Короткое «да» или «нет» — ещё не мысль;\n"
    "— повторяете объяснение ребёнка своими словами и уточняете: «Я правильно "
    "понимаю?» Ребёнок слышит, что его поняли, а не оценили, и сам замечает, "
    "что именно сказал.\n\n"
    "А дальше уроки идут ступенями, и каждая добавляет одно умение:\n\n"
    "1️⃣ <b>Пересказать ответ</b> (первые три урока) — те самые два шага.\n\n"
    "2️⃣ <b>Спросить «почему?» ещё раз</b> — к причине, которую назвал ребёнок. "
    "Так ответ становится рассуждением.\n\n"
    "3️⃣ <b>Попросить пример</b>: «А можешь привести пример?», «А бывает, что не так?» "
    "Пример показывает, что ребёнок имел в виду, а случай «не так» проверяет мысль "
    "на прочность.\n\n"
    "4️⃣ <b>Найти возражение</b> (последние три урока): «А кто мог бы с тобой не "
    "согласиться? Что бы он сказал?» Мысль становится крепче, когда её проверили "
    "чужим возражением, а не только согласием.\n\n"
    "Готовых реплик бот не даёт: на каждом шаге он объясняет, что сделать и зачем, "
    "а слова находите вы. Если ребёнок молчит, под спойлером есть пример рассуждения.\n\n"
    "Как устроен этот метод и кто его авторы — по кнопке «📖 Откуда этот метод»."),

    _("🎯 <b>Если пройти все уроки</b>\n\n"
    "<b>Ребёнок научится</b> объяснять, почему он так думает, подбирать примеры "
    "и замечать, где мысль не работает, слушать другое мнение и отвечать "
    "на возражения — и задавать свои вопросы.\n\n"
    "<b>Вы научитесь</b> вести разговор без готового сценария, задавать вопросы "
    "вместо ответов и не оценивать ответ ребёнка, а помогать ему думать дальше.\n\n"
    "🌱 <b>Главное правило: живой разговор важнее урока</b>\n\n"
    "Если история зацепила ребёнка, если у него сразу появились свои вопросы, если "
    "вы разговорились — идите за этим разговором. Вопросы в уроке нужны, чтобы помочь "
    "начать, а не чтобы пройти их все по порядку. Можно уйти в сторону, можно "
    "не дойти до конца: хороший разговор ценнее пройденного урока.\n\n"
    "А после разговора, когда будет время, загляните в «Подробнее для родителей» "
    "и «Подробнее о методе»: там философы, книги и приёмы, которые помогут "
    "в следующий раз."),
)


# Where the practice comes from, told once, so the skill texts need no names.
ORIGINS = (
    _("📖 <b>Откуда этот метод</b>\n\n"
    "Философию с детьми как отдельное направление придумал американский философ "
    "<b>Мэтью Липман</b> (1923–2010). Он заметил, что даже студенты университета "
    "плохо умеют рассуждать, и решил, что учиться этому нужно гораздо раньше — "
    "в детстве. Он написал для детей философскую повесть «Открытие Гарри "
    "Стоттлмейера», а в 1974 году вместе с <b>Энн Маргарет Шарп</b> основал "
    "Институт развития философии для детей. Их подход так и называется — "
    "«Философия для детей». Главное в нём — сообщество исследования: дети вместе "
    "с ведущим обсуждают вопросы, которые сами нашли в тексте.\n\n"
    "<b>Гарет Мэтьюз</b>, американский философ, показал, что дети сами задают "
    "настоящие философские вопросы — без подсказки взрослых. В книгах «Философия "
    "и маленький ребёнок» и «Диалоги с детьми» он записал свои разговоры с детьми "
    "о времени, знании, добре и зле.\n\n"
    "<b>Оскар Бренифье</b>, французский философ-практик, ведёт философские занятия "
    "с детьми и взрослыми во многих странах. Его метод строгий: ведущий просит "
    "уточнить мысль, обосновать её и найти к ней возражение — и не даёт отделаться "
    "общими словами. Для детей он написал серию книг с вопросами вроде «Что такое "
    "жизнь?» и «Что такое свобода?».\n\n"
    "<b>Питер Уорли</b> основал в Лондоне фонд The Philosophy Foundation, который "
    "проводит философские занятия в школах. Его книга «Машина „если“» (The If "
    "Machine) — готовые планы занятий для детей от 5 до 13 лет.\n\n"
    "<b>Томас Вартенберг</b>, профессор философии из американского колледжа "
    "Маунт-Холиок, предложил говорить с детьми о философии по книжкам с картинками. "
    "Об этом его книга «Большие идеи для маленьких детей».\n\n"
    "<b>Джана Мор Лоун</b> (Jana Mohr Lone) основала Центр философии для детей "
    "при Вашингтонском университете в Сиэтле и написала книгу «Философский ребёнок».\n\n"
    "Уроки этого бота опираются на то, что у них общее: правильных ответов нет; "
    "ведущий не оценивает, а спрашивает; ребёнок сам ищет причины, примеры "
    "и возражения; а лучший разговор начинается с вопроса, который зацепил ребёнка.")
)


async def show_origins(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Sent as a new message, so whatever the parent was reading stays put."""
    q = update.callback_query
    if q is not None:
        await q.answer()
        await q.message.reply_text(ORIGINS, parse_mode="HTML")
    elif update.message is not None:
        await update.message.reply_text(ORIGINS, parse_mode="HTML")


BTN_ORIGINS = (_("📖 Откуда этот метод"), "origins")


PROBES = (
    _("🧭 <b>Что спросить, если разговор ушёл в сторону</b>\n\n"
    "Эти вопросы работают в любой момент и с любым ответом ребёнка — "
    "в том числе с тем, которого нет в списке кнопок.\n\n"
    "<b>Чтобы понять, что он имел в виду:</b>\n"
    "«Что ты имеешь в виду?»\n"
    "«Можешь сказать это как-нибудь по-другому?»\n\n"
    "<b>Чтобы он сам поискал основание:</b>\n"
    "«А почему ты так думаешь?»\n"
    "«Что навело тебя на эту мысль?»\n\n"
    "<b>Чтобы проверить мысль на прочность:</b>\n"
    "«А это всегда так? Придумай случай, когда не так»\n"
    "«А если наоборот — что тогда?»\n\n"
    "<b>Чтобы стало конкретнее:</b>\n"
    "«Можешь привести пример?»\n"
    "«А с тобой такое было?»\n\n"
    "<b>Чтобы связать с уже сказанным:</b>\n"
    "«А как это связано с тем, что ты говорил раньше?»\n\n"
    "<b>И три вещи, которых лучше не делать:</b>\n"
    "— не подсказывать правильный ответ, даже когда очень хочется;\n"
    "— не соглашаться со всем подряд: «интересно, а почему?» работает лучше, чем «молодец»;\n"
    "— не бояться пауз. Ребёнку нужно время подумать, и тишина — это тоже работа.")
)


STUCK = (
    _("🤷 <b>Если ребёнок говорит «не знаю», молчит или шутит</b>\n\n"
    "Это нормально, особенно в первых разговорах.\n\n"
    "<b>«Не знаю»</b>\n"
    "— Подождите пять–десять секунд. Часто «не знаю» значит «я ещё думаю».\n"
    "— Сделайте вопрос меньше: «А если бы пришлось выбрать — да или нет?»\n"
    "— Дайте два варианта: «Одни думают так, а другие — так. Тебе что ближе?»\n"
    "— Скажите свою догадку и спросите: «А ты как думаешь, так может быть?»\n\n"
    "<b>Молчит</b>\n"
    "— Не повторяйте вопрос сразу: тишина — это тоже работа.\n"
    "— Спросите про героя истории, а не про самого ребёнка: про героя говорить легче.\n\n"
    "<b>Шутит</b>\n"
    "— Примите шутку всерьёз: «А если правда так — что тогда?» В шутке часто есть мысль.\n\n"
    "<b>Ребёнок устал или отвлекается</b>\n"
    "— Остановитесь. Хороший разговор на пять минут лучше, чем трудный на пятнадцать. "
    "К вопросу можно вернуться завтра за ужином.\n\n"
    "<b>Ответа нет среди кнопок</b>\n"
    "— Выберите самый похожий или «Другой ответ»: дальше подойдёт любой.")
)


# One facilitation skill per stretch of the course, so a parent learns to
# lead the talk instead of reading scripts. Each lesson names its skill in
# "skill"; branch_steps adds the skill's move after the steps all share.
SKILLS = {
    "rephrase": {
        "step": 1,
        "name": _("Пересказать ответ"),
        "how": _("Прежде чем идти дальше, повторите мысль ребёнка своими словами: "
               "«Ты говоришь, что…» — и проверьте: «Так?» Бот подскажет, как пересказать "
               "каждый ответ."),
        "why": _("Так ребёнок слышит, что его поняли, а не оценили, и сам замечает, "
               "что именно сказал."),
    },
    "why": {
        "step": 2,
        "name": _("Спросить «почему?»"),
        "how": _("После ответа ребёнка спросите: «А почему ты так думаешь?» — и подождите. "
               "Когда ребёнок назовёт причину, спросите «почему?» ещё раз: бот подскажет "
               "второй вопрос к каждому ответу. Готовая реплика в этом уроке — запасная."),
        "why": _("Причина, которую ребёнок нашёл сам, — это и есть рассуждение. "
               "Готовую он просто запомнит."),
    },
    "example": {
        "step": 3,
        "name": _("Попросить пример"),
        "how": _("Когда ребёнок говорит что-то общее — «всегда», «никогда», «все», — "
               "спросите: «А можешь привести пример?» или «А бывает, что не так?» "
               "В этом уроке бот подскажет пример к каждому ответу — если ребёнок "
               "свой не вспомнит."),
        "why": _("Пример показывает, что ребёнок имел в виду, а случай «не так» "
               "проверяет мысль на прочность."),
    },
    "objection": {
        "step": 4,
        "name": _("Найти возражение"),
        "how": _("Спросите: «А кто мог бы с тобой не согласиться? Что бы он сказал?» "
               "Бот подскажет возражение к каждому ответу, а в конце урока — "
               "как возражал бы философ. Готовые "
               "реплики в этом уроке спрятаны: откройте их, если понадобятся."),
        "why": _("Мысль становится крепче, когда её проверили чужим возражением, "
               "а не только согласием."),
    },
}


# The practice behind each skill, for the parent who wants to read up after
# a talk: where it comes from, how to do it, what to avoid, how to see it work.
METHOD = {
    "rephrase": (
        _("Философская практика начинается не со спора, а с понимания: прежде чем "
        "спорить с мыслью, её нужно услышать. И взрослые, и дети часто сами не замечают, "
        "что именно сказали, — пересказ помогает это увидеть."),
        [_("Повторите ответ ребёнка его словами или чуть короче: «Ты говоришь, что…»"),
         _("Проверьте: «Так?» — и дайте ребёнку себя поправить."),
         _("Если ответ длинный, спросите: «А если сказать это одной фразой?»")],
        [_("Не добавляйте в пересказ свою мысль: «Ты говоришь, что… и это правильно»."),
         _("Не хвалите и не оценивайте ответ. «Молодец» звучит приятно, но ребёнок "
         "быстро понимает, какой ответ вам нравится, и начинает угадывать.")],
        _("Ребёнок поправляет ваш пересказ: «Нет, не так!» Это хороший знак: он следит "
        "за своей мыслью."),
    ),
    "why": (
        _("Одно из главных умений мышления — давать основания, то есть объяснять, "
        "почему ты так думаешь. Мнение без причины — это ещё не мысль, а только ответ."),
        [_("Спрашивайте «А почему ты так думаешь?» после любого ответа — и того, "
         "с которым согласны, и того, с которым нет. Иначе ребёнок решит, что "
         "«почему» значит «ты ошибся»."),
         _("Подождите. Пауза в пять–десять секунд — это нормально."),
         _("Если причина названа, можно спросить ещё раз: «А почему это важно?»")],
        [_("Не подсказывайте причину сразу: сначала дайте ребёнку поискать её самому."),
         _("Не спорьте с причиной — сначала перескажите её.")],
        _("Ребёнок сам начинает говорить «потому что…», не дожидаясь вопроса."),
    ),
    "example": (
        _("Пример — мост между общей мыслью и жизнью. Он показывает, что человек имел "
        "в виду. А пример, где всё не так, — контрпример — проверяет, всегда ли мысль верна."),
        [_("Ловите общие слова: «всегда», «никогда», «все», «никто». После них "
         "спрашивайте: «А можешь привести пример?»"),
         _("Потом: «А бывает, что не так?»"),
         _("Если пример не находится, предложите свой и спросите, подходит ли он.")],
        [_("Не превращайте контрпример в ловушку: «Вот видишь, ты ошибся!» Если ребёнок "
         "нашёл случай «не так», он не проиграл, а уточнил мысль.")],
        _("Ребёнок начинает говорить «бывает, но не всегда» или «кроме…»."),
    ),
    "objection": (
        _("Мысль крепнет, когда её проверяют чужой точкой зрения: нужно представить того, "
        "кто не согласен, и ответить ему. Если после этого мысль изменилась, это не "
        "поражение, а работа мышления."),
        [_("«А кто мог бы с тобой не согласиться? Что бы он сказал?»"),
         _("«А что ты ему скажешь?»"),
         _("Если ребёнок не может придумать возражение, предложите своё — и честно "
         "выслушайте ответ.")],
        [_("Не выдавайте возражение за правильный ответ: это проверка, а не приговор."),
         _("Не обязательно приходить к согласию. Честное «мы так и не решили» — тоже "
         "хороший конец разговора.")],
        _("Ребёнок сам говорит «а кто-то сказал бы…» — или меняет мысль и объясняет почему."),
    ),
}


def method_text(skill_key: str) -> str:
    """The longer read on one skill, as a philosophical practitioner sees it."""
    skill, method = SKILLS[skill_key], METHOD[skill_key]
    about, how, avoid, sign = method
    return (
        _("🎓 <b>{name} — подробнее о методе</b>").format(name=e(skill['name'])) + f"\n\n{e(about)}\n\n"
        + _("<b>Как это делать</b>") + "\n" + "\n".join(f"— {e(t)}" for t in how) + "\n\n"
        + _("<b>Чего избегать</b>") + "\n" + "\n".join(f"— {e(t)}" for t in avoid) + "\n\n"
        + _("<b>Как понять, что получается</b>") + f"\n{e(sign)}"
    )


async def show_method(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Sent as a new message, so the lesson step stays where it was."""
    q = update.callback_query
    await q.answer()
    key = q.data.split(":", 1)[1]
    if key in METHOD:
        await q.message.reply_text(method_text(key), reply_markup=kbd([BTN_ORIGINS]),
                                   parse_mode="HTML")


def method_button(lesson: dict) -> list[tuple[str, str]]:
    key = lesson.get("skill") or ""
    return [(_("🎓 Подробнее о методе"), f"method:{key}")] if key in METHOD else []


NUMBERS = ("1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣")


# The skill each stage adds after the two steps every lesson shares, with
# the reason for it, so the parent learns the move rather than a script.
SKILL_STEP = {
    "why": (_("Спросите «почему?» ещё раз — к причине, которую назвал ребёнок."),
            _("Так ответ становится рассуждением: ребёнок объясняет не только что "
            "он думает, но и почему это важно.")),
    "example": (_("Попросите пример:"),
                _("Пример показывает, что ребёнок имел в виду, а случай «не так» "
                "проверяет мысль на прочность.")),
    "objection": (_("Найдите возражение:"),
                  _("Мысль становится крепче, когда её проверили чужим возражением, "
                  "а не только согласием.")),
}


OPEN_QUESTION = _("Почему ты так думаешь?")


def branch_steps(lesson: dict, branch: dict) -> list[str]:
    """What the parent does after the child's answer, in the order it happens.

    The way a philosophical practitioner works: first get the bare answer
    opened up, then say back what the child explained and check it, and only
    then go on. Each later stage adds one move of its own. The parent is
    given the move and its reason, not lines to read: the words come from
    the child. A ready reason stays hidden, for a child who says nothing.
    """
    if branch.get("id") == "other":
        return [
            f"1️⃣ <b>{e(branch['follow_up_1'])}</b>",
            _("2️⃣ <b>Повторите и уточните.</b> Перескажите своими словами то, что "
            "объяснил ребёнок, и спросите: «Я правильно понимаю?»"),
        ]
    skill = lesson.get("skill")
    # "What do you mean?" makes no sense after a plain yes or no, so a branch
    # asks for a reason unless its own answer calls for another question.
    opening = branch.get("open_question") or OPEN_QUESTION
    first = _("<b>Попросите раскрыть ответ:</b> «{q}»").format(q=e(opening))
    if branch.get("say"):
        first += ("\n" + _("<i>Если ребёнок молчит, пример рассуждения (нажмите, чтобы открыть):</i>") + " "
                  f"<tg-spoiler>{quote(e(branch['say']))}</tg-spoiler>")
    second = (_("<b>Повторите и уточните.</b> Перескажите своими словами то, что объяснил "
              "ребёнок, и спросите: «Я правильно понимаю?»"))
    if skill == "rephrase":
        second += (_("\n<i>Так ребёнок слышит, что его поняли, а не оценили, и сам замечает, "
                   "что именно сказал.</i>"))
    steps = [first, second]
    question = f"<b>{e(branch['follow_up_1'])}</b>"
    if branch.get("follow_up_1_hint"):
        question += f"\n<i>{e(branch['follow_up_1_hint'])}</i>"
    if skill in ("example", "objection"):
        # The lesson's own question is the practice itself.
        label, why = SKILL_STEP[skill]
        steps.append(f"<b>{label}</b> <i>{why}</i>\n{question}")
    else:
        if skill == "why":
            label, why = SKILL_STEP[skill]
            if _("очему") not in opening:  # nothing to ask "again" yet
                label = _("Спросите «почему?» — к тому, что объяснил ребёнок.")
            steps.append(f"<b>{label}</b>\n<i>{why}</i>")
        steps.append(_("<b>Потом спросите:</b>") + f"\n{question}")
    return [f"{NUMBERS[i]} {step}" for i, step in enumerate(steps)]


# ── Helpers ──────────────────────────────────────────────────────────
# The two help buttons share the last row, so help stays one tap away
# without doubling the height of every keyboard.
HELP_DATA = ("probes", "stuck")


def kbd(buttons: list[tuple[str, str]], columns: int = 1) -> InlineKeyboardMarkup:
    """Build an InlineKeyboardMarkup from (text, callback_data) pairs."""
    footer = [b for b in buttons if b[1] in HELP_DATA]
    buttons = [b for b in buttons if b[1] not in HELP_DATA]
    rows = []
    for i in range(0, len(buttons), columns):
        rows.append(
            [InlineKeyboardButton(t, callback_data=d) for t, d in buttons[i : i + columns]]
        )
    if footer:
        rows.append([InlineKeyboardButton(t, callback_data=d) for t, d in footer])
    return InlineKeyboardMarkup(rows)


# Sits at the bottom of the chat for good, so the way back and the probes
# are reachable without scrolling up through a long lesson.
BTN_START = _("🦉 Начать разговор")
BTN_PROBES = _("🧭 Что спросить")
BTN_STUCK = _("🤷 Если «не знаю»")
BTN_HELP = _("❓ Как это работает")

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        [KeyboardButton(BTN_START), KeyboardButton(BTN_HELP)],
        [KeyboardButton(BTN_PROBES), KeyboardButton(BTN_ORIGINS[0])],
    ],
    resize_keyboard=True,
    is_persistent=True,
)


def e(value: object) -> str:
    """Escape lesson text for HTML.

    Formatting lives in the code, content lives in the lessons, and this is
    the line between them. Telegram's HTML mode only reserves three
    characters, which Russian prose never contains — unlike Markdown, where
    a single asterisk in a story silently killed the whole message.
    """
    return html.escape(str(value), quote=True)


def with_probes(buttons: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Append the help buttons, so help is one tap away at every step."""
    return buttons + [(BTN_PROBES, "probes"), (BTN_STUCK, "stuck")]


def lessons_for_age(age_group: str) -> list[dict]:
    return [l for l in LESSONS.values() if l["age_group"] == age_group]


def current_lesson(ctx: ContextTypes.DEFAULT_TYPE) -> dict | None:
    """The lesson this family is in the middle of.

    Only the id is persisted. Keeping the whole lesson froze a copy of it
    per family: an edited lesson would never reach anyone already inside it,
    and every active family cost twelve kilobytes instead of a few dozen
    bytes. Conversations saved before this change are still understood.
    """
    lesson = LESSONS.get(ctx.user_data.get("lesson_id") or "")
    if lesson is not None:
        return lesson
    stale = ctx.user_data.get("lesson")
    if isinstance(stale, dict):
        return LESSONS.get(stale.get("lesson_id") or "") or stale
    return None


def current_branch(ctx: ContextTypes.DEFAULT_TYPE, lesson: dict) -> dict | None:
    """The branch the child's answer put them on."""
    branch_id = ctx.user_data.get("branch_id")
    if branch_id:
        return next((b for b in lesson.get("branches", []) if b["id"] == branch_id), None)
    stale = ctx.user_data.get("current_branch")
    return stale if isinstance(stale, dict) else None


def routes_for(branch: dict, level3_map: dict[str, dict]) -> list[dict]:
    """Normalise a branch's leads_to into [{label, to, say}].

    Canonical form is a list of {"when": "...", "to": "level3a"} so the
    parent picks by what the child actually said, not by an abstract topic
    name. A bare id is still accepted and falls back to the level3 title.
    """
    routes = []
    for item in branch.get("leads_to") or ["level3v"]:
        if isinstance(item, str):
            item = {"to": item}
        target = item.get("to")
        if target not in level3_map:
            continue
        routes.append(
            {
                "to": target,
                "label": item.get("when") or level3_map[target]["title"],
                "say": item.get("say"),
            }
        )
    if not routes and "level3v" in level3_map:
        routes.append({"to": "level3v", "label": _("Продолжить"), "say": None})
    return routes


def level3_parts(level3_item: dict, say: str | None = None,
                 split: bool = False) -> list[tuple[str, str]]:
    """Build the Level 3 prompt as blocks of (kind, text).

    Only 'title' is required. A node may carry the parent's own example, a
    question to ask, a reveal after the child answers, a line to read out,
    hints for the parent, or any mix — the open ending has no question at
    all, only text. The first block is the opening; each later block is
    'ask' or 'say', which is what a button leading to it should promise.
    With split, the blocks are worded to stand as screens of their own.
    """
    # What the parent says and asks reads as one plain passage, without a
    # title, labels or quotation marks: the example leads into the question.
    # The title stays in the data — it names the button when nothing else does.
    head = f"<i>{e(level3_item['hint'])}</i>\n\n" if level3_item.get("hint") else ""
    spoken = " ".join(x for x in (say, level3_item.get("say"), level3_item.get("question")) if x)
    if spoken:
        head += f"<b>{e(spoken)}</b>"
    parts = [("head", head.strip())]
    if level3_item.get("follow_up"):
        # On a screen of its own the question needs no label; on one shared
        # screen the parent still has to know to wait for the answer first.
        block = f"<b>{e(level3_item['follow_up'])}</b>"
        if not split:
            block = _("Подождите. Потом:") + f"\n\n{block}"
        if level3_item.get("follow_up_hint"):
            block += f"\n\n<i>{e(level3_item['follow_up_hint'])}</i>"
        parts.append(("ask", block))
    # The last step is one more question, not a conclusion handed to the child.
    if level3_item.get("reveal"):
        block = f"<b>{e(level3_item['reveal'])}</b>"
        if level3_item.get("reveal_hint"):
            block += f"\n\n<i>{e(level3_item['reveal_hint'])}</i>"
        parts.append(("ask", block))
    if level3_item.get("text"):
        parts.append(("say", f"<b>{e(level3_item['text'])}</b>"))
    return parts


def level3_text(level3_item: dict, say: str | None = None) -> str:
    """The whole Level 3 prompt on one screen."""
    return "\n\n".join(text for _, text in level3_parts(level3_item, say))


def level3_screens(lesson: dict, level3_item: dict, say: str | None) -> list[tuple[str, str]]:
    """One screen per question when the lesson asks for it, else one screen.

    A node without a question is only something to read out, so it stays
    whole either way.
    """
    if not (lesson.get("one_question_per_screen") and level3_item.get("question")):
        return [("head", level3_text(level3_item, say))]
    return level3_parts(level3_item, say, split=True)


NEXT_LABELS = {"ask": _("Следующий вопрос ➡️"), "say": _("Дальше ➡️")}


def next_lesson_for(lesson: dict) -> dict | None:
    """The following lesson in the same age group, in menu order."""
    siblings = lessons_for_age(lesson["age_group"])
    ids = [l["lesson_id"] for l in siblings]
    if lesson["lesson_id"] not in ids:
        return None
    i = ids.index(lesson["lesson_id"])
    return siblings[i + 1] if i + 1 < len(siblings) else None


# ── /start ───────────────────────────────────────────────────────────
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Greet the user and ask for the age group."""
    first_visit = remember_user(update)
    await drop_unanswered_rating(update, ctx)
    ctx.user_data.clear()

    greeting = GREETING

    if update.message and ALBUM_URL and update.message.text != BTN_START:
        # One question first: the app, or the chat. Both at once read as
        # two bots talking over each other. The standing "Начать разговор"
        # button has already answered it, so it goes straight to the chat.
        ctx.user_data["first_visit"] = first_visit
        await update.message.reply_text(APP_INVITE, parse_mode="HTML", reply_markup=InlineKeyboardMarkup([
            [album_button(_("🎨 Открыть приложение"), "home")],
            [InlineKeyboardButton(_("💬 Заниматься в чате"), callback_data="go_chat")],
        ] + ([[InlineKeyboardButton(_("🇬🇧 English version"), url=OTHER_BOT_URL)]] if OTHER_BOT_URL else [])))
        return CHOOSE_AGE

    if update.message:
        await send_chat_start(update.message, first_visit)
    elif update.callback_query:
        # The keyboard is already installed by now; edit in place instead of
        # piling up another pair of messages.
        await update.callback_query.edit_message_text(
            f"{greeting}\n\n{AGE_PROMPT}", reply_markup=kbd(AGE_BUTTONS), parse_mode="HTML"
        )
    return CHOOSE_AGE


async def send_chat_start(message, first_visit: bool) -> None:
    """The chat's own way in: the introduction once, then the age choice."""
    if first_visit:
        # A message carries either reply or inline markup, never both, so a
        # one-line welcome installs the standing keyboard, and the
        # introduction follows one screen at a time behind "Дальше".
        await message.reply_text(WELCOME, reply_markup=MAIN_KEYBOARD)
        await message.reply_text(
            INTRO_SHORT + gift_line(), parse_mode="HTML",
            reply_markup=kbd([(_("👉 Выбрать возраст"), "onb:age:s"), BTN_HOW_LONG]),
        )
    else:
        await message.reply_text(GREETING, reply_markup=MAIN_KEYBOARD, parse_mode="HTML")
        await message.reply_text(AGE_PROMPT, reply_markup=kbd(AGE_BUTTONS))


async def chat_path(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """«Пройти здесь, в чате»: keep the app button, go on in the chat."""
    q = update.callback_query
    await q.answer()
    try:
        await q.edit_message_reply_markup(
            InlineKeyboardMarkup([[album_button(_("🎨 Открыть приложение"), "home")]]))
    except BadRequest:
        pass
    await send_chat_start(q.message, bool(ctx.user_data.pop("first_visit", False)))
    return CHOOSE_AGE


GREETING = (
    _("🦉 <b>Философия для детей</b>\n\n"
    "Этот бот поможет вам провести философский разговор с ребёнком.")
)
WELCOME = _("Здравствуйте! 👋")
APP_INVITE = (
    _("🦉 <b>Философия для детей</b>\n\n"
    "Короткие философские разговоры с ребёнком: вы читаете ему историю и задаёте вопрос, "
    "а бот подсказывает, как вести разговор дальше.\n\n"
    "Заниматься можно двумя способами:\n"
    "🎨 <b>в приложении</b> — красиво и наглядно, там же альбом с мыслями ребёнка;\n"
    "💬 <b>прямо здесь, в чате</b> — если вам так удобнее.")
)
AGE_PROMPT = _("Выберите возрастную группу:")
AGE_BUTTONS = [
    (_("5–8 лет  ·  Первые вопросы"), "age:5-8"),
    (_("9–12 лет  ·  Глубже"), "age:9-12"),
    (_("❓ Как это работает"), "how"),
]
NEXT = _("Дальше ➡️")


# Telegram scrolls to the newest message, so several sent at once are read
# from the last one up. Each screen of the introduction therefore waits
# behind "Дальше" and arrives only once the one before has been read.
#   s  first /start: the age choice comes after the last screen
#   b  from the age menu: the last screen leads back to it
#   h  /help or the standing button: the last screen offers to start
def onboarding_markup(i: int, mode: str) -> InlineKeyboardMarkup:
    if i + 1 < len(ONBOARDING):
        return kbd([(NEXT, f"onb:{i + 1}:{mode}")])
    if mode == "s":
        return kbd([(NEXT, "onb:age:s"), BTN_ORIGINS])
    if mode == "b":
        return kbd([BTN_ORIGINS, (_("⬅️ Назад"), "back:start")])
    return kbd([BTN_ORIGINS, (_("🦉 Начать разговор"), "go_start")])


async def onboarding_step(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """The next screen of the introduction, as a new message below."""
    q = update.callback_query
    await q.answer()
    try:
        _kind, step, mode = q.data.split(":")
    except ValueError:
        return
    # The button has done its job; left in place it invites a second tap.
    await q.edit_message_reply_markup(None)
    if step == "age":
        await q.message.reply_text(AGE_PROMPT, reply_markup=kbd(AGE_BUTTONS))
        return
    i = int(step)
    if 0 <= i < len(ONBOARDING):
        text = ONBOARDING[i] + (gift_line() if i == len(ONBOARDING) - 1 else "")
        await q.message.reply_text(text, reply_markup=onboarding_markup(i, mode),
                                   parse_mode="HTML")


# ── Age selected ─────────────────────────────────────────────────────
async def choose_age(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    age = q.data.split(":")[1]  # "5-8" or "9-12"
    ctx.user_data["age_group"] = age

    available = lessons_for_age(age)
    if not available:
        await q.edit_message_text(_("Уроки для этой группы пока готовятся 🚧"))
        return ConversationHandler.END

    chat = update.effective_chat
    done = completed_lessons(chat.id) if chat else set()
    finished = sum(1 for l in available if l["lesson_id"] in done)

    group_name = _("Первые вопросы") if age == "5-8" else _("Глубже")
    text = _("📚 <b>{group}</b> ({age} лет)").format(group=e(group_name), age=e(age.replace('-', '–'))) + "\n\n"
    if finished:
        text += _("Пройдено: {done} из {total}").format(done=finished, total=len(available)) + "\n\n"
    if not finished:
        # The course climbs skill by skill; say so once more where the choice is made.
        text += _("Если вы здесь впервые, лучше начать с первого урока: умения ведущего идут по порядку.\n\n")
    text += _("Выберите урок:")
    buttons = [
        (("✅ " if l["lesson_id"] in done else "🔹 ") + l["title"], f"lesson:{l['lesson_id']}")
        for l in available
    ]
    buttons.append((_("⬅️ Назад"), "back:start"))
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="HTML")
    return CHOOSE_LESSON


# ── Lesson selected → show intro + story ─────────────────────────────
async def choose_lesson(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    if q.data == "back:start":
        return await start(update, ctx)

    lesson_id = q.data.split(":")[1]
    lesson = LESSONS.get(lesson_id)
    if lesson is None:  # a button kept in the chat after the lesson was withdrawn
        logger.warning("Unknown lesson %r", lesson_id)
        return await start(update, ctx)
    await drop_unanswered_rating(update, ctx)
    ctx.user_data["lesson_id"] = lesson_id
    ctx.user_data.pop("branch_id", None)
    ctx.user_data.pop("next_pending", None)
    ctx.user_data["branch_path"] = []  # track which branches child took
    record_step(update, lesson, "start")

    # The screens before the story arrive one at a time, like the
    # introduction, so each is read from its top.
    text, extra = lesson_intro_parts(lesson)[0]
    await q.edit_message_text(text, reply_markup=kbd([(NEXT, "ls:1")] + extra), parse_mode="HTML")
    return SHOW_STORY


def lesson_intro_parts(lesson: dict) -> list[tuple[str, list[tuple[str, str]]]]:
    """What the parent reads before the story, in order: (text, buttons)."""
    duration = lesson.get("duration_minutes", "10–15")
    parts = [(
        f"🦉 <b>{e(lesson['title'])}</b>\n"
        + _("Тема: {theme}  ·  {minutes} минут").format(theme=e(lesson['theme']), minutes=e(duration)) + "\n\n"
        + f"{e(lesson['intro_text'])}",
        [],
    )]
    # How to hold the conversation — for the parent's eyes, before the child joins
    if lesson.get("parent_setup"):
        parts.append((
            _("🧭 <b>Настройка на разговор</b>") + "\n\n"
            f"{e(lesson['parent_setup'])}",
            [],
        ))
    return parts


async def lesson_step(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """The next screen before the story, or the story itself."""
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    parts = lesson_intro_parts(lesson)
    try:
        i = int(q.data.split(":")[1])
    except (ValueError, IndexError):
        return SHOW_STORY
    # Drop "Дальше" from the screen just read, keeping its other buttons.
    extra = parts[i - 1][1] if 0 < i <= len(parts) else []
    await q.edit_message_reply_markup(kbd(extra) if extra else None)
    if i < len(parts):
        text, extra = parts[i]
        await q.message.reply_text(text, reply_markup=kbd([(NEXT, f"ls:{i + 1}")] + extra),
                                   parse_mode="HTML")
    else:
        await send_story(q.message, lesson)
    return SHOW_STORY


async def send_story(message, lesson: dict) -> None:
    """The text to read aloud, with the way on underneath."""
    # One way on and nothing else: the parent is mid-reading, and a row of
    # options here only distracts. Help stays in the standing menu, other
    # books are in the parent section.
    await message.reply_text(story_message(lesson), reply_markup=kbd([(_("К вопросу ➡️"), "story_read")]),
                             parse_mode="HTML")


def story_message(lesson: dict) -> str:
    """The text to read aloud, credited when it is an excerpt from a real book.

    Lessons with a `source` open with a known author's text instead of one
    written for the bot; the credit goes on top so the parent can say it.
    """
    src = lesson.get("source")
    if not src:
        return _("📖 <b>Прочитайте ребёнку вслух:</b>") + f"\n\n{e(lesson['story'])}"
    credit = f"{e(src['author'])}, {quote(e(src['title']))}"
    if src.get("part"):
        credit += f" — {e(src['part'])}"
    text = _("📖 <b>Прочитайте ребёнку вслух</b>") + f"\n{credit}\n\n{e(lesson['story'])}"
    if src.get("note"):
        text += f"\n\n<i>{e(src['note'])}</i>"
    return text


# ── Story read → Level 1 question ────────────────────────────────────
async def story_read(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    record_step(update, lesson, "story")

    # The buttons under the question are plainly the answers; no caption needed.
    text = f"<b>{e(lesson['main_question'])}</b>"
    # A main question that is really two needs to say which one the buttons answer.
    if lesson.get("main_question_hint"):
        text += f"\n\n<i>{e(lesson['main_question_hint'])}</i>"
    buttons = with_probes([(b["label"], f"branch:{b['id']}") for b in lesson["branches"]])
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="HTML")
    return LEVEL1


# ── Level 1 answer → Level 2 deepening ──────────────────────────────
async def level1_answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    branch_id = q.data.split(":")[1]

    branch = next((b for b in lesson["branches"] if b["id"] == branch_id), None)
    if branch is None:  # stale button from a previous version of the lesson
        logger.warning("Unknown branch %r in lesson %r", branch_id, lesson["lesson_id"])
        return await start(update, ctx)
    ctx.user_data["branch_id"] = branch_id
    ctx.user_data.setdefault("branch_path", []).append(branch_id)
    record_step(update, lesson, "branch", branch_id)

    text = branch_text(lesson, branch)
    if follow_up_on_own_screen(lesson, branch):
        await q.edit_message_text(text, reply_markup=next_keyboard(ctx, "next_q", "ask"),
                                  parse_mode="HTML")
        return LEVEL2
    await q.edit_message_text(text,
                              reply_markup=route_keyboard(lesson, branch), parse_mode="HTML")
    return LEVEL2


def follow_up_on_own_screen(lesson: dict, branch: dict) -> bool:
    """A question about the child's own life gets its own screen: nothing to
    branch on, just room to answer and a chance to keep what was said."""
    return bool(lesson.get("one_question_per_screen") and branch.get("follow_up_2"))


def branch_text(lesson: dict, branch: dict) -> str:
    """What the parent sees after marking the child's first answer."""
    text = ""
    if branch.get("reaction"):
        text += f"{e(branch['reaction'])}\n\n"
    if branch.get("parent_hint"):
        text += f"<i>{e(branch['parent_hint'])}</i>\n\n"
    # A child new to this often gives a bare answer with no reason, so the
    # parent supplies one before asking anything further.
    text += "\n\n".join(branch_steps(lesson, branch))
    if branch.get("follow_up_2") and not follow_up_on_own_screen(lesson, branch):
        text += "\n\n" + _("Подождите ответа. Потом:") + f"\n\n<b>{quote(e(branch['follow_up_2']))}</b>"
    return text


def follow_up_text(branch: dict) -> str:
    return f"<b>{e(branch['follow_up_2'])}</b>"


def next_keyboard(ctx: ContextTypes.DEFAULT_TYPE, data: str, kind: str) -> InlineKeyboardMarkup:
    """Record-or-continue buttons under a question that has nothing to branch on.

    Remembers the way on, so the note confirmation can offer it again.
    """
    label = NEXT_LABELS[kind]
    ctx.user_data["next_pending"] = {"data": data, "label": label}
    return kbd(with_probes([(_("✍️ Записать ответ"), "note"), (label, data)]))


def route_keyboard(lesson: dict, branch: dict) -> InlineKeyboardMarkup:
    """Buttons are labelled with what the child might have said, so the parent
    recognises the answer instead of guessing which topic fits it."""
    level3_map = {item["id"]: item for item in lesson["level3"]}
    routes = routes_for(branch, level3_map)
    buttons = [(f"➡️ {r['label']}", f"l3:{i}") for i, r in enumerate(routes)]
    if lesson.get("one_question_per_screen"):
        buttons.append((_("✍️ Записать ответ"), "note"))
    return kbd(with_probes(buttons))


async def follow_up_2(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Second question of a paused branch, after the child answered the first."""
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    branch = current_branch(ctx, lesson) if lesson else None
    if branch is None or not branch.get("follow_up_2"):
        return await start(update, ctx)
    ctx.user_data.pop("next_pending", None)
    await q.edit_message_text(follow_up_text(branch), reply_markup=route_keyboard(lesson, branch),
                              parse_mode="HTML")
    return LEVEL2


# ── Level 2 → Level 3 ───────────────────────────────────────────────
async def level2_answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    level3_map = {item["id"]: item for item in lesson["level3"]}
    routes = routes_for(current_branch(ctx, lesson) or {}, level3_map)

    try:
        route = routes[int(q.data.split(":")[1])]
    except (ValueError, IndexError):  # button from an older version of the lesson
        logger.warning("Unresolvable route %r in lesson %r", q.data, lesson["lesson_id"])
        return await show_closing(update, ctx)

    ctx.user_data["level3_id"] = route["to"]
    ctx.user_data["level3_say"] = route["say"]
    record_step(update, lesson, "level3", route["to"])
    return await show_level3_screen(update, ctx, 0)


async def next_level3_screen(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    return await show_level3_screen(update, ctx, ctx.user_data.get("level3_screen", 0) + 1)


async def show_level3_screen(update: Update, ctx: ContextTypes.DEFAULT_TYPE, index: int) -> int:
    q = update.callback_query
    lesson = current_lesson(ctx)
    level3_item = {item["id"]: item for item in (lesson or {}).get("level3", [])}.get(
        ctx.user_data.get("level3_id"))
    if level3_item is None:
        return await show_closing(update, ctx)
    screens = level3_screens(lesson, level3_item, ctx.user_data.get("level3_say"))
    index = min(index, len(screens) - 1)
    ctx.user_data["level3_screen"] = index

    if index + 1 < len(screens):
        markup = next_keyboard(ctx, "next_l3", screens[index + 1][0])
    else:
        ctx.user_data.pop("next_pending", None)
        markup = kbd(with_probes([(_("Завершить урок 🎯"), "closing")]))
    await q.edit_message_text(screens[index][1], reply_markup=markup, parse_mode="HTML")
    return LEVEL3


# ── Level 3 → Closing ───────────────────────────────────────────────
async def show_closing(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    ctx.user_data.pop("next_pending", None)
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    record_completion(update, lesson)
    text = closing_text(lesson, current_branch(ctx, lesson) or {})

    # The closing is still part of the talk: it is read to the child. What
    # comes after it — how it went, where to go next — waits for "Прочитали".
    ctx.user_data["closing_message"] = q.message.message_id
    ctx.user_data["next_pending"] = {"data": "read", "label": READ}
    await q.edit_message_text(text, reply_markup=kbd(CLOSING_NOTES + [(READ, "read")]),
                              parse_mode="HTML")
    return CLOSING


def closing_text(lesson: dict, branch: dict) -> str:
    """The ending, read to the child: matched to the branch the answer took."""
    closing = lesson["closing"]

    text = f"🎯 <b>{e(closing.get('celebration', _('Отлично!')))}</b>\n\n"

    # What we talked about, then the philosopher who matches the child's
    # answer — one passage, said aloud, like every line in quotation marks.
    today = closing.get("today") or _("Сегодня мы обсуждали: {theme}.").format(theme=lesson['theme'])
    phil_conclusions = lesson.get("philosopher_conclusions")
    conclusion, conclusion_key = {}, "open"
    if phil_conclusions:
        conclusion_keys = branch.get("child_conclusion_maps_to", ["open"])
        conclusion_key = conclusion_keys[0] if conclusion_keys else "open"
        conclusion = phil_conclusions.get(conclusion_key, phil_conclusions.get("open", {}))
    spoken = " ".join(x for x in (today, (conclusion or {}).get("text")) if x)
    text += f"<b>{e(spoken)}</b>\n\n"
    if phil_conclusions:
        if conclusion and conclusion.get("text"):
            text += objection_block(lesson, conclusion_key, conclusion)
        common = phil_conclusions.get("common_ending")
        if common:
            text += f"<i>{e(common)}</i>\n\n"

    # What we thought about, not what is right: one list serves every branch,
    # so a verdict here would tell some children they were wrong.
    takeaways = closing.get("takeaways", [])
    if takeaways:
        text += _("<b>О чём мы думали:</b>\n")
        for t in takeaways:
            text += f"💡 {e(t)}\n"
        text += "\n"

    # Until now every question came from the adult.
    text += (
        _("🙋 <b>Спросите напоследок:</b>") + "\n"
        f"<b>{quote(e(CHILD_QUESTION))}</b>\n"
        + _("<i>Отвечать сразу не нужно — можно подумать вместе в другой раз.</i>") + "\n\n"
    )

    thought = closing.get("thought_prompt") or closing.get("dinner_question")
    if thought:
        text += _("💬 <b>Вопрос на потом:</b>") + f"\n<i>{e(thought)}</i>\n\n"

    # ── Brief philosopher summary for parents ──
    parent = lesson.get("parent_section", {})
    philosophers = parent.get("philosophers", [])
    if philosophers:
        names = ", ".join(e(p["name"]) for p in philosophers[:4])
        text += _("<b>Кто из философов думал об этом:</b>") + f" {names}\n"
    return text


READ = _("Прочитали ➡️")
CLOSING_NOTES = [(_("✍️ Записать, что сказал ребёнок"), "note")]


async def closing_read(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """The closing has been read: offer the ways on, then ask how it went.

    The button may be the closing's own or the copy under a saved note, so
    the closing is found by its id rather than by what was tapped.
    """
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    closing_id = ctx.user_data.pop("closing_message", None)
    ctx.user_data.pop("next_pending", None)
    if q.message.message_id != closing_id:
        await q.edit_message_reply_markup(None)
    if closing_id is None:  # already read; the question has been asked
        return CLOSING

    chat = update.effective_chat
    buttons = list(CLOSING_NOTES)
    if GROUP_OPEN and chat and not has_signed_up(chat.id):
        buttons.append((_("🎓 Хочу записать ребёнка в группу"), "signup"))
    buttons.append((_("📚 Подробнее для родителей"), "parent"))
    following = next_lesson_for(lesson)
    if following:
        buttons.append((_("🔔 Следующий урок: {title}").format(title=following['title']), f"lesson:{following['lesson_id']}"))
    buttons.append((_("🏠 Главное меню"), "restart"))
    try:
        await ctx.bot.edit_message_reply_markup(
            chat_id=chat.id, message_id=closing_id, reply_markup=kbd(buttons))
    except BadRequest as exc:  # deleted by the parent: still ask how it went
        logger.warning("Could not update the closing: %s", exc)
    # A message of its own, so answering it leaves the closing untouched.
    rate = [(label, f"rate:{lesson['lesson_id']}:{key}") for key, label in RATINGS.items()]
    sent = await q.message.reply_text(RATE_PROMPT + progress_hint(chat.id), reply_markup=kbd(rate))
    ctx.user_data["rate_message"] = sent.message_id
    return CLOSING


async def drop_unanswered_rating(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Take the question away once the parent has moved on without answering.

    Left hanging above the next lesson it would look like part of it.
    """
    message_id = ctx.user_data.pop("rate_message", None)
    chat = update.effective_chat
    if message_id is None or chat is None:
        return
    try:
        await ctx.bot.delete_message(chat_id=chat.id, message_id=message_id)
    except TelegramError:
        # Too old to delete, or already gone: at least leave nothing to tap.
        try:
            await ctx.bot.edit_message_reply_markup(
                chat_id=chat.id, message_id=message_id, reply_markup=None)
        except TelegramError as exc:
            logger.warning("Could not remove the rating question: %s", exc)


CHILD_QUESTION = _("А у тебя какой вопрос появился после нашего разговора?")


def objection_block(lesson: dict, key: str, conclusion: dict) -> str:
    """Somebody who would disagree, so the philosopher does not close the talk.

    A philosopher agreeing with the child is an appeal to authority unless
    another can be heard objecting. Written-out objections come first; from
    the middle of the course on, a lesson without one still asks the child
    to find one. The open ending has nobody to object to.
    """
    if conclusion.get("objection"):
        objection = conclusion["objection"].strip()
        text = _("🤔 <b>А вот возражение:</b>") + f"\n<i>{e(objection)}</i>\n"
        # An objection that already ends in a question asks the child itself.
        if not objection.endswith("?"):
            text += _("<b>А что ты на это скажешь?</b>\n")
        return text + "\n"
    if key != "open" and SKILLS.get(lesson.get("skill") or "", {}).get("step", 0) >= 3:
        return _("🤔 <b>А кто мог бы с этим не согласиться? Что бы он сказал?</b>\n\n")
    return ""


# ── Parent section ───────────────────────────────────────────────────
def chunk_blocks(blocks: list[str], limit: int = 3500) -> list[str]:
    """Join blocks into messages, never splitting inside one.

    The parent section is the only screen that outgrows a single message.
    Cutting at a flat character count could land inside a tag and make
    Telegram reject the whole thing, so the seam goes between paragraphs.
    """
    chunks: list[str] = []
    current = ""
    for block in blocks:
        candidate = f"{current}\n\n{block}" if current else block
        if current and len(candidate) > limit:
            chunks.append(current)
            current = block
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


async def reply_lines(message, lines: list[str], limit: int = 3500) -> None:
    """Send plain lines as however many messages they need.

    What parents type has no length limit of its own, so a list of it can
    outgrow a message, and even one entry can.
    """
    chunk = ""
    for line in lines:
        while len(line) > limit:
            if chunk:
                await message.reply_text(chunk)
                chunk = ""
            await message.reply_text(line[:limit])
            line = line[limit:]
        if len(chunk) + len(line) + 1 > limit and chunk.strip():
            await message.reply_text(chunk)
            chunk = ""
        chunk = f"{chunk}\n{line}" if chunk else line
    if chunk.strip():
        await message.reply_text(chunk)


VIDEO_LANGUAGES = {"ru": _("рус."), "en": _("англ."), "none": _("без слов")}


def video_language(video: dict) -> str:
    """What the parent will hear, so an English video is no surprise.

    YouTube may auto-dub a video into Russian for a Russian viewer, so the
    original language alone would mislead; say what else is on offer.
    """
    label = VIDEO_LANGUAGES[video["lang"]]
    if video.get("subs_ru"):
        label += _(", есть русские субтитры")
    elif video.get("dub_ru"):
        label += _(", есть русская автоозвучка")
    return label


async def show_parent_section(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    blocks = parent_blocks(lesson)

    # After the talk is when there is time to read up on how to lead the next.
    buttons = method_button(lesson) + [(_("🏠 Главное меню"), "restart")]
    chunks = chunk_blocks(blocks)

    for i, chunk in enumerate(chunks):
        last = i == len(chunks) - 1
        markup = kbd(buttons) if last else None
        if i == 0:
            await q.edit_message_text(
                chunk, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True
            )
        else:
            await q.message.reply_text(
                chunk, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True
            )
    return PARENT_SECTION


def parent_blocks(lesson: dict) -> list[str]:
    """«Подробнее для родителей»: philosophers, uses, books, videos."""
    parent = lesson.get("parent_section", {})

    blocks = [_("📚 <b>Подробнее для родителей</b>")]

    philosophers = parent.get("philosophers", [])
    if philosophers:
        blocks.append(_("<b>Философы, которые думали об этом</b>"))
        blocks += [
            f"<b>{e(p['name'])}</b> ({e(p['years'])})\n{e(p['idea'])}"
            for p in philosophers
        ]

    apps = parent.get("modern_applications", [])
    if apps:
        blocks.append(_("<b>Современные применения</b>\n") + "\n".join(f"• {e(a)}" for a in apps))

    books = parent.get("books", [])
    if books:
        blocks.append(_("<b>Что почитать</b>\n") + "\n".join(f"📖 {e(b)}" for b in books))

    # Moved here from under the story, where it crowded the one button.
    works = lesson.get("stimulus") or []
    if works:
        blocks.append(_("<b>Что ещё почитать с ребёнком</b>\n") + "\n".join(
            f"📚 {quote(e(w['title']))}" + (f" — {e(w['author'])}" if w.get("author") else "")
            + (f". {e(w['why'])}" if w.get("why") else "") for w in works))

    videos = parent.get("videos", [])
    if videos:
        lines = []
        for v in videos:
            audience = f" · {e(v['audience'])}" if v.get("audience") else ""
            lines.append(f'• <a href="{e(v["url"])}">{e(v["title"])}</a>'
                         f' ({video_language(v)}){audience}')
        blocks.append(_("🎥 <b>Видео</b>\n") + "\n".join(lines))
    return blocks


# ── Ready-made stimulus ──────────────────────────────────────────────
async def show_stimulus(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Existing books that pose the same question as the lesson's own story.

    Some families would rather read something they already own, or already
    love. Sent as a new message so the story stays on screen.
    """
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    works = (lesson or {}).get("stimulus") or []
    if not works:
        return

    if lesson.get("source"):
        # The questions follow the excerpt, so these are for another evening.
        lines = [_("📚 <b>Что ещё почитать на эту тему</b>\n"),
                 _("Эти книги задают тот же вопрос — для другого вечера.\n")]
    else:
        lines = [_("📚 <b>Чем можно заменить историю</b>\n"),
                 _("Эти книги задают тот же вопрос. Прочитайте любую — и возвращайтесь "
                 "к кнопке «К вопросу».\n")]
    for w in works:
        author = f" — {e(w['author'])}" if w.get("author") else ""
        lines.append(f"<b>{quote(e(w['title']))}</b>{author}\n{e(w.get('why', ''))}\n")
    await q.message.reply_text("\n".join(lines), parse_mode="HTML")


# ── How it works ─────────────────────────────────────────────────────
async def show_how_it_works(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Explain the format before the parent commits to a lesson."""
    q = update.callback_query
    await q.answer()
    await q.edit_message_text(ONBOARDING[0], reply_markup=onboarding_markup(0, "b"),
                              parse_mode="HTML")
    return CHOOSE_AGE


async def help_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/help works anywhere, including in the middle of a lesson."""
    await update.message.reply_text(
        ONBOARDING[0], reply_markup=onboarding_markup(0, "h"), parse_mode="HTML"
    )


# ── Nothing reaches the parent as silence ────────────────────────────
async def nudge(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Reply to anything the conversation did not claim.

    Without this the bot simply ignores stray text and unknown commands,
    which reads as broken rather than as "wrong input".
    """
    if update.message is None:
        return

    awaiting = ctx.user_data.get("awaiting")
    text = (update.message.text or "").strip()
    if awaiting and not text:
        # A voice note or a photo: stay armed, or the typed retry is lost too.
        await update.message.reply_text(
            _("Пока я умею сохранять только текст. Напишите, пожалуйста, одним сообщением.")
        )
        return
    if awaiting and not text.startswith("/"):
        ctx.user_data.pop("awaiting", None)
        # Mid-lesson, carry the way on down here so the parent need not
        # scroll back up to the question for it.
        pending = ctx.user_data.get("next_pending")
        onward = kbd([(pending["label"], pending["data"])]) if isinstance(pending, dict) else None
        if awaiting in ("note", "question"):  # "question": armed before the two became one
            total = append_note(update, ctx, text)
            saved = _("Записала. Всего у вас сохранено ответов: {total}.\n\nПосмотреть — /notes").format(total=total)
            if card_waits_for_name(update, ctx, text):
                # One message: the name question above the button, not under it.
                await update.message.reply_text(f"{saved}\n\n🎨 {CHILD_PROMPT}", reply_markup=onward)
            else:
                await update.message.reply_text(saved, reply_markup=onward)
                await make_card(update, ctx, text)
        elif awaiting == "child":
            await got_child(update, ctx, text)
        elif awaiting == "gift":
            await got_gift_answer(update, ctx, text)
        elif awaiting == "signup" and not GROUP_OPEN:
            await update.message.reply_text(GROUP_CLOSED)
        elif awaiting == "signup":
            append_signup(update, ctx, text)
            await update.message.reply_text(
                _("Спасибо, заявка сохранена: «{text}»\n\n"
                  "Вам напишут лично, когда соберётся группа под ваше время.").format(text=text[:500])
            )
        return

    await update.message.reply_text(
        _("Я понимаю только кнопки и команды 🙂\n\n"
        "Нажмите «Начать разговор» или отправьте /start."),
        reply_markup=kbd([(_("🦉 Начать разговор"), "go_start")]),
    )


async def stale_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Answer a button whose conversation no longer exists.

    Conversation state lives in memory, so every restart orphans the
    buttons already sitting in people's chats. Unanswered, they spin
    forever; answered, they explain themselves.
    """
    q = update.callback_query
    await q.answer(_("Это сообщение устарело. Отправьте /start, чтобы начать заново."), show_alert=True)


# ── Probes ───────────────────────────────────────────────────────────
async def show_probes(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the probing questions as a new message.

    Deliberately not an edit: the parent needs the lesson step still on
    screen while they read these. Returning None keeps the conversation
    in whatever state it was in.
    """
    q = update.callback_query
    if q is not None:
        await q.answer()
        await q.message.reply_text(PROBES, parse_mode="HTML")
    elif update.message is not None:
        await update.message.reply_text(PROBES, parse_mode="HTML")


async def show_stuck(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """What to do when the child says "I don't know". Same rules as the probes."""
    q = update.callback_query
    if q is not None:
        await q.answer()
        await q.message.reply_text(STUCK, parse_mode="HTML")
    elif update.message is not None:
        await update.message.reply_text(STUCK, parse_mode="HTML")


# ── Notes ────────────────────────────────────────────────────────────
async def ask_for_note(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Arm the next plain message to be saved rather than nudged."""
    ctx.user_data["awaiting"] = "note"
    q = update.callback_query
    if q is not None:
        await q.answer()
        await q.message.reply_text(NOTE_PROMPT)
    elif update.message is not None:
        await update.message.reply_text(NOTE_PROMPT)


async def ask_for_signup(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Collect where the family lives before promising them a schedule."""
    q = update.callback_query
    if not GROUP_OPEN:  # a button or command remembered from before
        if q is not None:
            await q.answer()
        await update.effective_message.reply_text(GROUP_CLOSED)
        return
    ctx.user_data["awaiting"] = "signup"
    if q is not None:
        await q.answer()
        await q.message.reply_text(SIGNUP_PROMPT, parse_mode="HTML")
    elif update.message is not None:
        await update.message.reply_text(SIGNUP_PROMPT, parse_mode="HTML")


async def show_notes(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Let the parent see, and therefore trust, what has been kept."""
    chat = update.effective_chat
    notes = own_notes(chat.id) if chat else []
    if not notes:
        await update.message.reply_text(
            _("Пока ничего не записано.\n\n"
            "В конце урока есть кнопка «Записать, что сказал ребёнок» — "
            "или отправьте /note в любой момент.")
        )
        return

    lines = [_("✍️ Ваши записи — {n}").format(n=len(notes)) + "\n"]
    for note in notes[-20:]:
        where = note.get("lesson_title") or _("вне урока")
        lines.append(f"• {where}\n  {note['text']}\n")
    if len(notes) > 20:
        lines.append(_("…показаны последние 20 из {n}.").format(n=len(notes)))
    await reply_lines(update.message, lines)


# ── What is kept, and how to remove it ───────────────────────────────
MY_DATA = (
    _("🔐 <b>Что хранит бот</b>\n\n"
    "— ваше имя и ник в Telegram и номер чата — чтобы бот мог вам написать;\n"
    "— когда вы запускали бота, какие уроки открывали, докуда дошли и как оценили разговор;\n"
    "— то, что вы сами записали: ответы и вопросы ребёнка.\n\n"
    "Записи видит автор бота. Имя и возраст ребёнка бот спрашивает только для открыток.\n\n"
    "Всё это можно удалить. Вместе с записями исчезнут открытки, отметки о пройденных "
    "уроках и напоминание. В старых резервных копиях на сервере данные "
    "могут ещё остаться.")
)


async def my_data(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Say what is kept about this family, with the way to remove it."""
    if update.message is None:
        return
    await update.message.reply_text(
        MY_DATA, reply_markup=kbd([(_("🗑 Удалить мои данные"), "forget:ask")]), parse_mode="HTML"
    )


async def forget(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove everything kept about this family, once they confirm."""
    q = update.callback_query
    await q.answer()
    chat = update.effective_chat
    step = q.data.split(":")[1]
    if step == "ask":
        await q.edit_message_text(
            _("Удалить все ваши данные? Вернуть их будет нельзя."),
            reply_markup=kbd([(_("Да, удалить"), "forget:yes"), (_("Нет, оставить"), "forget:no")]),
        )
    elif step == "yes" and chat is not None:
        forget_chat(chat.id)
        ctx.user_data.clear()
        await q.edit_message_text(
            _("Готово, ваши данные удалены.\n\n"
            "Если снова нажать /start, бот начнёт с чистого листа.")
        )
    else:
        await q.edit_message_text(_("Хорошо, всё осталось как было."))


def forget_chat(chat_id: int) -> None:
    """Drop one family from every file. Errors propagate: a deletion that did
    not happen must never be reported as done."""
    for path in (NOTES_FILE, SIGNUPS_FILE, COMPLETIONS_FILE, STEPS_FILE, FEEDBACK_FILE,
                 album.CARDS_FILE, album.GIFTS_FILE):
        if not path.exists():
            continue
        kept = []
        for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
            try:
                if json.loads(line).get("chat_id") == chat_id:
                    continue
            except ValueError:
                pass  # a torn line belongs to nobody in particular
            kept.append(line)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text("".join(kept), encoding="utf-8")
        tmp.replace(path)
    # load_users() hides a damaged file as an empty one; saving that back
    # would wipe every other family, so read it directly here.
    if USERS_FILE.exists():
        users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
        if users.pop(str(chat_id), None) is not None:
            save_users(users)


# ── Double taps ──────────────────────────────────────────────────────
REPEAT_SECONDS = 2.0
_last_tap: dict[int, tuple[tuple, float]] = {}


async def drop_repeats(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Swallow the second half of a double tap.

    The first tap usually rewrites the screen, so the second one would be
    counted twice or answered with "this message is out of date".
    """
    q = update.callback_query
    if q is None or q.message is None:
        return
    key = (q.message.message_id, q.data)
    last, at = _last_tap.get(q.message.chat.id, (None, 0.0))
    now = time.monotonic()
    _last_tap[q.message.chat.id] = (key, now)
    if key == last and now - at < REPEAT_SECONDS:
        await q.answer()
        raise ApplicationHandlerStop


# ── Admin ────────────────────────────────────────────────────────────
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")


async def admin_report(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Everything the bot knows, in one message, for the author only."""
    chat = update.effective_chat
    if not chat or not ADMIN_CHAT_ID or str(chat.id) != ADMIN_CHAT_ID:
        await nudge(update, ctx)  # not an error, just not a command they have
        return

    users = load_users()
    signups = read_lines(SIGNUPS_FILE)
    notes = read_lines(NOTES_FILE)
    done = read_lines(COMPLETIONS_FILE)

    starts = sum(r.get("starts", 0) for r in users.values())
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    fresh = sum(1 for r in users.values() if (r.get("first_seen") or "") > week)

    left = [r for r in users.values() if r.get("blocked")]
    lines = [
        _("📊 Сводка"),
        "",
        f"Семей в боте: {len(users)}" + (f" (+{fresh} за неделю)" if fresh else ""),
        f"Из них заблокировали бота: {len(left)}",
        f"Запусков всего: {starts}",
        f"Уроков пройдено до конца: {len(done)}",
    ]
    if GROUP_OPEN or signups:
        lines += ["", f"🎓 Заявок в группу: {len(signups)}"]
    for r in signups[-10:]:
        who = r.get("first_name") or _("без имени")
        handle = f"@{r['username']}" if r.get("username") else f"id {r.get('chat_id')}"
        lines.append(f"  • {who} {handle} — {r.get('answer')}")

    seats = album.seats_given()
    answers = {g["chat_id"]: g["text"] for g in read_lines(album.GIFTS_FILE)
               if g.get("kind") == "answer"}
    made = read_lines(album.CARDS_FILE)
    lines += ["", f"🖼 Открыток отправлено: {len(made)}, семей с открытками: "
                  f"{len({c.get('chat_id') for c in made})}",
              f"🎁 Мест в мини-группе выдано: {len(seats)} из {album.GIFT_SEATS}"]
    for g in seats:
        handle = f"@{g['username']}" if g.get("username") else f"id {g.get('chat_id')}"
        lines.append(f"  • № {g['seat']} {g.get('first_name') or _('без имени')} {handle} — "
                     f"{answers.get(g.get('chat_id'), _('ещё не ответили'))}")

    lines += ["", f"✍️ Записанных детских ответов: {len(notes)}"]
    if notes:
        top = Counter(r.get("lesson_title") or _("вне урока") for r in notes).most_common(5)
        lines += [f"  • {title} — {n}" for title, n in top]

    if done:
        lines += ["", _("Чаще всего доходят до конца:")]
        top = Counter(r.get("lesson_title") or "?" for r in done).most_common(5)
        lines += [f"  • {title} — {n}" for title, n in top]

    lines += funnel_lines(read_lines(STEPS_FILE), done)
    lines += rating_lines(read_lines(FEEDBACK_FILE))

    ordered = sorted(users.items(), key=lambda kv: kv[1].get("first_seen") or "")
    lines += ["", f"👥 Кто запустил бота ({len(ordered)}):"]
    for cid, r in ordered[-20:]:
        handle = f"@{r['username']}" if r.get("username") else f"id {cid}"
        mark = _(" ⛔️ заблокировал") if r.get("blocked") else ""
        seen = (r.get("last_seen") or "")[:10]
        lines.append(
            f"  • {r.get('first_name') or _('без имени')} {handle} — "
            f"запусков {r.get('starts', 0)}, был {seen}{mark}"
        )
    if len(ordered) > 20:
        lines.append(f"  …показаны последние 20 из {len(ordered)}")

    # Plain text on purpose: usernames and whatever parents typed go straight
    # in, and none of it is worth escaping for the sake of bold headings.
    await reply_lines(update.message, lines)


def funnel_lines(steps: list[dict], done: list[dict]) -> list[str]:
    """Where each lesson loses families: started → answered → ending → finished.

    Counted in families, not in taps: one parent going back and forth must
    not look like five who left.
    """
    reached: dict[str, dict[str, set]] = {}
    for r in steps:
        per = reached.setdefault(r.get("lesson_id") or "?", {})
        per.setdefault(r.get("step"), set()).add(r.get("chat_id"))
    for r in done:
        per = reached.setdefault(r.get("lesson_id") or "?", {})
        per.setdefault("closing", set()).add(r.get("chat_id"))
    started = {lid: per for lid, per in reached.items() if per.get("start")}
    if not started:
        return []
    lines = ["", _("🪜 Где уходят (семей: начали → ответили → завершение → до конца):")]
    order = sorted(started.items(), key=lambda kv: -len(kv[1]["start"]))
    for lid, per in order[:12]:
        title = (LESSONS.get(lid) or {}).get("title", lid)
        counts = [len(per.get(s, ())) for s in ("start", "branch", "level3", "closing")]
        lines.append(f"  • {title}: " + " → ".join(map(str, counts)))
    return lines


def rating_lines(feedback: list[dict]) -> list[str]:
    """How the conversations went, by lesson, as the parents marked them."""
    if not feedback:
        return []
    by_lesson: dict[str, Counter] = {}
    for r in feedback:
        by_lesson.setdefault(r.get("lesson_id") or "?", Counter())[r.get("rating")] += 1
    lines = ["", _("Как прошло (🔥 / 🙂 / 😕):")]
    for lid, c in sorted(by_lesson.items(), key=lambda kv: -sum(kv[1].values()))[:12]:
        title = (LESSONS.get(lid) or {}).get("title", lid)
        lines.append(f"  • {title}: {c['good']} / {c['short']} / {c['bad']}")
    return lines


# ── Errors ───────────────────────────────────────────────────────────
async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Tell the parent something broke, instead of leaving a silent button.

    A callback was already answered by its handler before most failures, so
    an alert would not reach anyone — send a fresh message to the chat.
    """
    if isinstance(ctx.error, BadRequest) and "not modified" in str(ctx.error).lower():
        return  # the screen already shows what was asked for
    logger.error("Handler failed on %s", update, exc_info=ctx.error)
    chat = update.effective_chat if isinstance(update, Update) else None
    if chat is None:
        return
    try:
        await ctx.bot.send_message(
            chat.id,
            _("Что-то пошло не так 😕\n\nОтправьте /start, чтобы начать заново — "
            "разговор продолжится с начала урока."),
        )
    except Exception:  # never let the error handler raise another error
        logger.exception("Could not deliver the error notice to chat %s", chat.id)


# ── Restart ──────────────────────────────────────────────────────────
async def restart(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    return await start(update, ctx)


# ── Cancel ───────────────────────────────────────────────────────────
async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(_("До встречи! 🦉 Напишите /start, чтобы начать заново."))
    return ConversationHandler.END


# ── Main ─────────────────────────────────────────────────────────────
async def set_commands(app: Application) -> None:
    """Fill the in-app command menu so /start and /help are discoverable.

    Also starts the reminder loop, which needs the running event loop.
    """
    global _reminders
    _reminders = asyncio.create_task(reminder_loop(app))
    start_album_api(app)
    if ALBUM_URL:  # the button left of the message field opens the app
        try:
            await app.bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(_("Открыть"), WebAppInfo(ALBUM_URL + "/")))
        except TelegramError as exc:
            logger.warning("Could not set the menu button: %s", exc)
    await app.bot.set_my_commands(
        [
            BotCommand("start", _("Начать разговор")),
            BotCommand("help", _("Как это работает")),
            BotCommand("probes", _("Что спросить, если разговор ушёл в сторону")),
            BotCommand("stuck", _("Если ребёнок говорит «не знаю»")),
            BotCommand("method", _("Откуда этот метод")),
            BotCommand("note", _("Записать, что сказал ребёнок")),
            BotCommand("notes", _("Мои записи")),
            BotCommand("album", _("Альбом мыслей ребёнка")),
            BotCommand("mydata", _("Что хранит бот и как это удалить")),
        ]
        + ([BotCommand("group", _("Занятия с автором бота"))] if GROUP_OPEN else [])
    )


_reminders: asyncio.Task | None = None


async def stop_reminders(app: Application) -> None:
    """Cancel the reminder loop, so shutdown does not wait on its sleep."""
    if _reminders is not None:
        _reminders.cancel()


def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN not set. Create .env file with BOT_TOKEN=your_token")

    load_lessons()
    if not LESSONS:
        raise RuntimeError(f"No usable lessons found in {LESSONS_DIR} — refusing to start")
    logger.info("Loaded %d lessons", len(LESSONS))

    # Conversation state lived only in memory, so every restart orphaned the
    # buttons in people's chats mid-lesson. This keeps the place they were at.
    persistence = PicklePersistence(filepath=Path(__file__).parent / "conversations.pickle")
    app = (
        Application.builder()
        .token(token)
        .persistence(persistence)
        .post_init(set_commands)
        .post_stop(stop_reminders)
        .build()
    )

    conv = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            # Lets the buttons in /help and nudge actually open the conversation.
            CallbackQueryHandler(start, pattern=r"^go_start$"),
            MessageHandler(filters.Regex(f"^{BTN_START}$"), start),
        ],
        states={
            CHOOSE_AGE: [
                CallbackQueryHandler(choose_age, pattern=r"^age:"),
                CallbackQueryHandler(chat_path, pattern=r"^go_chat$"),
                CallbackQueryHandler(show_how_it_works, pattern=r"^how$"),
                CallbackQueryHandler(start, pattern=r"^back:start$"),
            ],
            CHOOSE_LESSON: [
                CallbackQueryHandler(choose_lesson, pattern=r"^(lesson:|back:)"),
            ],
            SHOW_STORY: [
                CallbackQueryHandler(lesson_step, pattern=r"^ls:"),
                CallbackQueryHandler(story_read, pattern=r"^story_read$"),
                CallbackQueryHandler(show_stimulus, pattern=r"^stimulus$"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
                CallbackQueryHandler(show_stuck, pattern=r"^stuck$"),
            ],
            LEVEL1: [
                CallbackQueryHandler(level1_answer, pattern=r"^branch:"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
                CallbackQueryHandler(show_stuck, pattern=r"^stuck$"),
            ],
            LEVEL2: [
                CallbackQueryHandler(level2_answer, pattern=r"^l3:"),
                CallbackQueryHandler(follow_up_2, pattern=r"^next_q$"),
                CallbackQueryHandler(ask_for_note, pattern=r"^note$"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
                CallbackQueryHandler(show_stuck, pattern=r"^stuck$"),
            ],
            LEVEL3: [
                CallbackQueryHandler(show_closing, pattern=r"^closing$"),
                CallbackQueryHandler(next_level3_screen, pattern=r"^next_l3$"),
                CallbackQueryHandler(ask_for_note, pattern=r"^note$"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
                CallbackQueryHandler(show_stuck, pattern=r"^stuck$"),
            ],
            CLOSING: [
                CallbackQueryHandler(closing_read, pattern=r"^read$"),
                CallbackQueryHandler(ask_for_note, pattern=r"^note$"),
                CallbackQueryHandler(ask_for_signup, pattern=r"^signup$"),
                CallbackQueryHandler(show_parent_section, pattern=r"^parent$"),
                CallbackQueryHandler(choose_lesson, pattern=r"^lesson:"),
                CallbackQueryHandler(restart, pattern=r"^restart$"),
            ],
            PARENT_SECTION: [
                CallbackQueryHandler(restart, pattern=r"^restart$"),
            ],
        },
        name="lesson",
        persistent=True,
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", start),
            # The buttons in /help, the nudge and the reminder, mid-lesson.
            CallbackQueryHandler(start, pattern=r"^go_start$"),
            CallbackQueryHandler(chat_path, pattern=r"^go_chat$"),
            # Checked while a lesson is running, so the standing button
            # restarts instead of falling through to the nudge.
            MessageHandler(filters.Regex(f"^{BTN_START}$"), start),
        ],
        per_message=False,
    )

    # Ahead of everything else, so a double tap reaches no handler twice.
    app.add_handler(TypeHandler(Update, drop_repeats), group=-1)
    app.add_handler(conv)
    # Checked only after the conversation declines an update, so these never
    # interfere with a lesson in progress.
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("probes", show_probes))
    app.add_handler(CommandHandler("stuck", show_stuck))
    app.add_handler(CommandHandler("method", show_origins))
    app.add_handler(CommandHandler("note", ask_for_note))
    app.add_handler(CommandHandler("notes", show_notes))
    app.add_handler(CommandHandler("album", show_album))
    app.add_handler(CommandHandler("group", ask_for_signup))
    app.add_handler(CommandHandler("mydata", my_data))
    # Not in the command menu: it is only for the author, and advertising it
    # to everyone else would invite poking at it.
    app.add_handler(CommandHandler("admin", admin_report))
    app.add_handler(ChatMemberHandler(track_membership, ChatMemberHandler.MY_CHAT_MEMBER))
    # Probes and help change no conversation state, so the standing buttons
    # work mid-lesson and leave the parent exactly where they were.
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_PROBES}$"), show_probes))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_STUCK}$"), show_stuck))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_ORIGINS[0]}$"), show_origins))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_HELP}$"), help_command))
    app.add_handler(MessageHandler(filters.ALL, nudge))
    # Before stale_button: these questions need no conversation state, so a
    # probes button from before a restart should still answer.
    app.add_handler(CallbackQueryHandler(show_probes, pattern=r"^probes$"))
    app.add_handler(CallbackQueryHandler(show_stuck, pattern=r"^stuck$"))
    app.add_handler(CallbackQueryHandler(ask_for_note, pattern=r"^note$"))
    app.add_handler(CallbackQueryHandler(ask_for_note, pattern=r"^question$"))
    app.add_handler(CallbackQueryHandler(rate_lesson, pattern=r"^rate:"))
    app.add_handler(CallbackQueryHandler(set_reminder, pattern=r"^remind:"))
    app.add_handler(CallbackQueryHandler(show_method, pattern=r"^method:"))
    app.add_handler(CallbackQueryHandler(show_origins, pattern=r"^origins$"))
    app.add_handler(CallbackQueryHandler(onboarding_step, pattern=r"^onb:"))
    app.add_handler(CallbackQueryHandler(ask_for_signup, pattern=r"^signup$"))
    app.add_handler(CallbackQueryHandler(forget, pattern=r"^forget:"))
    app.add_handler(CallbackQueryHandler(card_button, pattern=r"^card:(style|child):\d+$"))
    app.add_handler(CallbackQueryHandler(gift_join, pattern=r"^gift:join$"))
    app.add_handler(CallbackQueryHandler(stale_button))
    app.add_error_handler(on_error)

    logger.info("Bot started. Polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

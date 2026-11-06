"""
Философия для детей 🦉 — Telegram-бот
Ведёт родителей через философские диалоги с детьми.
"""

import html
import json
import logging
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    ChatMemberHandler,
    MessageHandler,
    PicklePersistence,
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
LESSONS_DIR = Path(__file__).parent / "lessons"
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


def remember_user(update: Update) -> None:
    """Record who talked to the bot, so they can be reached later.

    Telegram has no API for listing a bot's users: a chat_id is only
    learnable when the person writes first. Losing this file means losing
    the audience for good. Failures are logged, never raised — bookkeeping
    must not cost anyone their lesson.
    """
    user, chat = update.effective_user, update.effective_chat
    if user is None or chat is None:
        return

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        users = load_users()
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


# ── What the child said ──────────────────────────────────────────────
NOTES_FILE = Path(__file__).parent / "notes.jsonl"

NOTE_PROMPT = (
    "✍️ Напишите одним сообщением, что сказал ребёнок.\n\n"
    "Лучше дословно — дословные ответы и есть самое интересное. "
    "Имя ребёнка писать не нужно.\n\n"
    "Эти ответы собираются в коллекцию — из них вырастают новые уроки. "
    "Свои записи можно посмотреть командой /notes."
)


def append_note(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str) -> int:
    """Append one answer to the corpus. Returns how many this chat has saved.

    Append-only JSON Lines rather than one rewritten JSON: the file only ever
    grows, and a crash mid-write can cost the last line instead of the lot.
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
    """Note that a family reached the end of a lesson.

    Starts were already counted; finishes are the number that actually says
    whether a lesson works. Failures are swallowed: no statistic is worth
    interrupting the closing screen.
    """
    chat = update.effective_chat
    try:
        with open(COMPLETIONS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "chat_id": chat.id if chat else None,
                "lesson_id": lesson.get("lesson_id"),
                "lesson_title": lesson.get("title"),
                "age_group": lesson.get("age_group"),
            }, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("Could not record completion: %s", exc)

    # Also kept per family, so the menu can show what is already behind them.
    lesson_id = lesson.get("lesson_id")
    if not chat or not lesson_id:
        return
    try:
        users = load_users()
        record = users.get(str(chat.id))
        if record is None:
            return
        done = record.setdefault("completed", [])
        if lesson_id not in done:
            done.append(lesson_id)
            save_users(users)
    except (OSError, ValueError) as exc:
        logger.warning("Could not mark %s complete for %s: %s", lesson_id, chat.id, exc)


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

SIGNUP_PROMPT = (
    "🎓 <b>Занятия с автором бота</b>\n\n"
    "Это живые занятия онлайн: небольшая группа, раз в неделю, ведёт автор бота.\n\n"
    "Напишите одним сообщением <b>город или часовой пояс</b> и <b>возраст ребёнка</b>. "
    "Например: «Бали, 9 лет».\n\n"
    "Это ещё не запись и не оплата. Пока собираются заявки, чтобы понять, "
    "в каких часовых поясах живут семьи и какое время подойдёт всем. "
    "Когда группа соберётся, вам напишут лично."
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
HOW_IT_WORKS = (
    "🦉 <b>Как это работает</b>\n\n"
    "Бот не разговаривает с ребёнком — разговариваете вы. Бот даёт вам сценарий "
    "и подсказывает, куда вести разговор.\n\n"
    "1️⃣ Вы читаете ребёнку короткую историю вслух.\n"
    "2️⃣ Задаёте вопрос, который предложит бот.\n"
    "3️⃣ Отмечаете кнопкой, что ответил ребёнок — и получаете следующий вопрос, "
    "подобранный под его ответ.\n"
    "4️⃣ В конце — что вы обсудили, и раздел для родителей: философы, книги, видео.\n\n"
    "Один разговор занимает 10-20 минут. Правильных ответов здесь нет: "
    "думает ребёнок, а бот помогает вам не растеряться."
)


PROBES = (
    "🧭 <b>Что спросить, если разговор ушёл в сторону</b>\n\n"
    "Эти вопросы работают в любой момент и с любым ответом ребёнка — "
    "в том числе с тем, которого нет в списке кнопок.\n\n"
    "<b>Чтобы понять, что он имел в виду:</b>\n"
    "«Что ты имел в виду, когда сказал…?»\n"
    "«Можешь сказать это как-нибудь по-другому?»\n\n"
    "<b>Чтобы он сам поискал основание:</b>\n"
    "«А почему ты так думаешь?»\n"
    "«Как ты к этому пришёл?»\n\n"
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
    "— не бояться пауз. Ребёнку нужно время подумать, и тишина — это тоже работа."
)


# ── Helpers ──────────────────────────────────────────────────────────
def kbd(buttons: list[tuple[str, str]], columns: int = 1) -> InlineKeyboardMarkup:
    """Build an InlineKeyboardMarkup from (text, callback_data) pairs."""
    rows = []
    for i in range(0, len(buttons), columns):
        rows.append(
            [InlineKeyboardButton(t, callback_data=d) for t, d in buttons[i : i + columns]]
        )
    return InlineKeyboardMarkup(rows)


# Sits at the bottom of the chat for good, so the way back and the probes
# are reachable without scrolling up through a long lesson.
BTN_START = "🦉 Начать разговор"
BTN_PROBES = "🧭 Что спросить"
BTN_HELP = "❓ Как это работает"

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        [KeyboardButton(BTN_START)],
        [KeyboardButton(BTN_PROBES), KeyboardButton(BTN_HELP)],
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
    """Append the probes button, so help is one tap away at every step."""
    return buttons + [("🧭 Что спросить", "probes")]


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
        routes.append({"to": "level3v", "label": "Продолжить", "say": None})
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
    head = ""
    if say:
        head += f"Скажите ребёнку:\n\n<i>«{e(say)}»</i>\n\n"
    head += f"🌊 <b>{e(level3_item['title'])}</b>"
    if level3_item.get("hint"):
        head += f"\n\n<i>{e(level3_item['hint'])}</i>"
    # The parent's own example first: a child new to this finds a case of
    # their own more easily once they have heard one.
    if level3_item.get("say"):
        head += f"\n\nСкажите ребёнку:\n\n<i>«{e(level3_item['say'])}»</i>"
    if level3_item.get("question"):
        head += f"\n\nСпросите:\n\n<b>«{e(level3_item['question'])}»</b>"
    parts = [("head", head)]
    if level3_item.get("follow_up"):
        lead = "🌿 Спросите дальше:" if split else "Подождите. Потом:"
        block = f"{lead}\n\n<b>«{e(level3_item['follow_up'])}»</b>"
        if level3_item.get("follow_up_hint"):
            block += f"\n\n<i>{e(level3_item['follow_up_hint'])}</i>"
        parts.append(("ask", block))
    if level3_item.get("reveal"):
        block = f"Скажите ребёнку:\n\n<i>{e(level3_item['reveal'])}</i>"
        if level3_item.get("reveal_hint"):
            block = f"<i>{e(level3_item['reveal_hint'])}</i>\n\n{block}"
        parts.append(("say", block))
    if level3_item.get("text"):
        parts.append(("say", f"Скажите ребёнку:\n\n<i>{e(level3_item['text'])}</i>"))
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


NEXT_LABELS = {"ask": "Следующий вопрос ➡️", "say": "Дальше ➡️"}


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
    remember_user(update)
    ctx.user_data.clear()

    greeting = (
        "🦉 <b>Философия для детей</b>\n\n"
        "Этот бот поможет вам провести философский разговор с ребёнком."
    )
    age_prompt = "Выберите возрастную группу:"
    buttons = [
        ("5-8 лет  ·  Первые вопросы", "age:5-8"),
        ("9-12 лет  ·  Глубже", "age:9-12"),
        ("❓ Как это работает", "how"),
    ]

    if update.message:
        # A message carries either reply or inline markup, never both, so the
        # greeting installs the standing keyboard and the age prompt follows
        # with its own buttons. Two messages, both of them saying something.
        await update.message.reply_text(
            greeting, reply_markup=MAIN_KEYBOARD, parse_mode="HTML"
        )
        await update.message.reply_text(age_prompt, reply_markup=kbd(buttons))
    elif update.callback_query:
        # The keyboard is already installed by now; edit in place instead of
        # piling up another pair of messages.
        await update.callback_query.edit_message_text(
            f"{greeting}\n\n{age_prompt}", reply_markup=kbd(buttons), parse_mode="HTML"
        )
    return CHOOSE_AGE


# ── Age selected ─────────────────────────────────────────────────────
async def choose_age(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    age = q.data.split(":")[1]  # "5-8" or "9-12"
    ctx.user_data["age_group"] = age

    available = lessons_for_age(age)
    if not available:
        await q.edit_message_text("Уроки для этой группы пока готовятся 🚧")
        return ConversationHandler.END

    chat = update.effective_chat
    done = completed_lessons(chat.id) if chat else set()
    finished = sum(1 for l in available if l["lesson_id"] in done)

    group_name = "Первые вопросы" if age == "5-8" else "Глубже"
    text = f"📚 <b>{e(group_name)}</b> ({e(age)} лет)\n\n"
    if finished:
        text += f"Пройдено: {finished} из {len(available)}\n\n"
    text += "Выберите урок:"
    buttons = [
        (("✅ " if l["lesson_id"] in done else "🔹 ") + l["title"], f"lesson:{l['lesson_id']}")
        for l in available
    ]
    buttons.append(("⬅️ Назад", "back:start"))
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="HTML")
    return CHOOSE_LESSON


# ── Lesson selected → show intro + story ─────────────────────────────
async def choose_lesson(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    if q.data == "back:start":
        return await start(update, ctx)

    lesson_id = q.data.split(":")[1]
    lesson = LESSONS[lesson_id]
    ctx.user_data["lesson_id"] = lesson_id
    ctx.user_data.pop("branch_id", None)
    ctx.user_data.pop("next_pending", None)
    ctx.user_data["branch_path"] = []  # track which branches child took

    # Intro
    duration = lesson.get("duration_minutes", "10-15")
    intro = (
        f"🦉 <b>{e(lesson['title'])}</b>\n"
        f"Тема: {e(lesson['theme'])}  ·  {e(duration)} минут\n\n"
        f"{e(lesson['intro_text'])}"
    )
    await q.edit_message_text(intro, parse_mode="HTML")

    # How to hold the conversation — for the parent's eyes, before the child joins
    if lesson.get("parent_setup"):
        setup = (
            "🧭 <b>Настройка на разговор</b>\n"
            "<i>Сначала прочитайте это и отрывок сами, а потом садитесь разговаривать с ребёнком.</i>\n\n"
            f"{e(lesson['parent_setup'])}"
        )
        await q.message.reply_text(setup, parse_mode="HTML")

    # Story + button to proceed
    story_buttons = [("Готово, прочитали! ✅", "story_read")]
    if lesson.get("stimulus"):
        label = "📚 Что ещё почитать" if lesson.get("source") else "📚 Чем заменить историю"
        story_buttons.append((label, "stimulus"))
    buttons = with_probes(story_buttons)
    await q.message.reply_text(story_message(lesson), reply_markup=kbd(buttons), parse_mode="HTML")
    return SHOW_STORY


def story_message(lesson: dict) -> str:
    """The text to read aloud, credited when it is an excerpt from a real book.

    Lessons with a `source` open with a known author's text instead of one
    written for the bot; the credit goes on top so the parent can say it.
    """
    src = lesson.get("source")
    if not src:
        return f"📖 <b>Прочитайте ребёнку вслух:</b>\n\n{e(lesson['story'])}"
    credit = f"{e(src['author'])}, «{e(src['title'])}»"
    if src.get("part"):
        credit += f" — {e(src['part'])}"
    text = f"📖 <b>Прочитайте ребёнку вслух</b>\n{credit}\n\n{e(lesson['story'])}"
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

    text = f"❓ Спросите ребёнка:\n\n<b>«{e(lesson['main_question'])}»</b>\n\nВыберите, что ответил ребёнок:"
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

    # Build follow-up text
    text = ""
    if branch.get("reaction"):
        text += f"{e(branch['reaction'])}\n\n"
    if branch.get("parent_hint"):
        text += f"<i>{e(branch['parent_hint'])}</i>\n\n"
    # A child new to this often gives a bare answer with no reason, so the
    # parent agrees and supplies one before asking anything further.
    if branch.get("say"):
        text += f"💬 Скажите:\n\n<b>«{e(branch['say'])}»</b>\n\n"
    text += f"🌿 Спросите дальше:\n\n<b>«{e(branch['follow_up_1'])}»</b>"

    # A question about the child's own life gets its own screen: nothing to
    # branch on, just room to answer and a chance to keep what was said.
    if lesson.get("one_question_per_screen") and branch.get("follow_up_2"):
        if branch.get("follow_up_1_hint"):
            text += f"\n\n<i>{e(branch['follow_up_1_hint'])}</i>"
        await q.edit_message_text(text, reply_markup=next_keyboard(ctx, "next_q", "ask"),
                                  parse_mode="HTML")
        return LEVEL2

    if branch.get("follow_up_2"):
        text += f"\n\nПодождите ответа. Потом:\n\n<b>«{e(branch['follow_up_2'])}»</b>"
    await q.edit_message_text(text + "\n\nЧто ответил ребёнок?",
                              reply_markup=route_keyboard(lesson, branch), parse_mode="HTML")
    return LEVEL2


def next_keyboard(ctx: ContextTypes.DEFAULT_TYPE, data: str, kind: str) -> InlineKeyboardMarkup:
    """Record-or-continue buttons under a question that has nothing to branch on.

    Remembers the way on, so the note confirmation can offer it again.
    """
    label = NEXT_LABELS[kind]
    ctx.user_data["next_pending"] = {"data": data, "label": label}
    return kbd(with_probes([("✍️ Записать ответ", "note"), (label, data)]))


def route_keyboard(lesson: dict, branch: dict) -> InlineKeyboardMarkup:
    """Buttons are labelled with what the child might have said, so the parent
    recognises the answer instead of guessing which topic fits it."""
    level3_map = {item["id"]: item for item in lesson["level3"]}
    routes = routes_for(branch, level3_map)
    buttons = [(f"➡️ {r['label']}", f"l3:{i}") for i, r in enumerate(routes)]
    if lesson.get("one_question_per_screen"):
        buttons.append(("✍️ Записать ответ", "note"))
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
    text = (f"🌿 Спросите дальше:\n\n<b>«{e(branch['follow_up_2'])}»</b>"
            "\n\nЧто ответил ребёнок?")
    await q.edit_message_text(text, reply_markup=route_keyboard(lesson, branch), parse_mode="HTML")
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
        markup = kbd(with_probes([("Завершить урок 🎯", "closing")]))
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
    closing = lesson["closing"]

    text = f"🎯 <b>{e(closing.get('celebration', 'Отлично!'))}</b>\n\n"

    # ── Summary: what we discussed today ──
    text += f"<b>Сегодня мы обсуждали:</b> {e(lesson['theme'])}\n\n"

    # For 9-12 lessons with philosopher conclusions — show the matching one
    phil_conclusions = lesson.get("philosopher_conclusions")
    if phil_conclusions:
        branch = current_branch(ctx, lesson) or {}
        conclusion_keys = branch.get("child_conclusion_maps_to", ["open"])
        conclusion_key = conclusion_keys[0] if conclusion_keys else "open"
        conclusion = phil_conclusions.get(conclusion_key, phil_conclusions.get("open", {}))
        if conclusion and conclusion.get("text"):
            text += f"<b>Скажите ребёнку:</b>\n<i>{e(conclusion['text'])}</i>\n\n"
        common = phil_conclusions.get("common_ending")
        if common:
            text += f"<i>{e(common)}</i>\n\n"

    takeaways = closing.get("takeaways", [])
    if takeaways:
        text += "<b>Что мы узнали:</b>\n"
        for t in takeaways:
            text += f"💡 {e(t)}\n"
        text += "\n"

    thought = closing.get("thought_prompt") or closing.get("dinner_question")
    if thought:
        text += f"💬 <b>Вопрос на потом:</b>\n<i>{e(thought)}</i>\n\n"

    # ── Brief philosopher summary for parents ──
    parent = lesson.get("parent_section", {})
    philosophers = parent.get("philosophers", [])
    if philosophers:
        names = ", ".join(e(p["name"]) for p in philosophers[:4])
        text += f"<b>Философы за этой темой:</b> {names}\n"
        text += "Нажмите «Подробнее», чтобы узнать их идеи, книги и видео.\n"

    buttons = [("✍️ Записать, что сказал ребёнок", "note")]
    chat = update.effective_chat
    if chat and not has_signed_up(chat.id):
        buttons.append(("🎓 Хочу записать ребёнка в группу", "signup"))
    buttons.append(("📚 Подробнее для родителей", "parent"))
    following = next_lesson_for(lesson)
    if following:
        buttons.append((f"🔔 Следующий урок: {following['title']}", f"lesson:{following['lesson_id']}"))
    buttons.append(("🏠 Главное меню", "restart"))

    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="HTML")
    return CLOSING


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


VIDEO_LANGUAGES = {"ru": "рус.", "en": "англ.", "none": "без слов"}


def video_language(video: dict) -> str:
    """What the parent will hear, so an English video is no surprise.

    YouTube may auto-dub a video into Russian for a Russian viewer, so the
    original language alone would mislead; say what else is on offer.
    """
    label = VIDEO_LANGUAGES[video["lang"]]
    if video.get("subs_ru"):
        label += ", есть русские субтитры"
    elif video.get("dub_ru"):
        label += ", есть русская автоозвучка"
    return label


async def show_parent_section(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = current_lesson(ctx)
    if lesson is None:
        return await start(update, ctx)
    parent = lesson.get("parent_section", {})

    blocks = ["📚 <b>Подробнее для родителей</b>"]

    philosophers = parent.get("philosophers", [])
    if philosophers:
        blocks.append("<b>Философы за этим уроком</b>")
        blocks += [
            f"<b>{e(p['name'])}</b> ({e(p['years'])})\n{e(p['idea'])}"
            for p in philosophers
        ]

    apps = parent.get("modern_applications", [])
    if apps:
        blocks.append("<b>Современные применения</b>\n" + "\n".join(f"• {e(a)}" for a in apps))

    books = parent.get("books", [])
    if books:
        blocks.append("<b>Что почитать</b>\n" + "\n".join(f"📖 {e(b)}" for b in books))

    videos = parent.get("videos", [])
    if videos:
        lines = []
        for v in videos:
            audience = f" · {e(v['audience'])}" if v.get("audience") else ""
            lines.append(f'• <a href="{e(v["url"])}">{e(v["title"])}</a>'
                         f' ({video_language(v)}){audience}')
        blocks.append("🎥 <b>Видео</b>\n" + "\n".join(lines))

    buttons = [("🏠 Главное меню", "restart")]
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
        lines = ["📚 <b>Что ещё почитать на эту тему</b>\n",
                 "Эти книги задают тот же вопрос — для другого вечера.\n"]
    else:
        lines = ["📚 <b>Чем можно заменить историю</b>\n",
                 "Эти книги задают тот же вопрос. Прочитайте любую — и возвращайтесь "
                 "к кнопке «Готово, прочитали».\n"]
    for w in works:
        author = f" — {e(w['author'])}" if w.get("author") else ""
        lines.append(f"<b>«{e(w['title'])}»</b>{author}\n{e(w.get('why', ''))}\n")
    await q.message.reply_text("\n".join(lines), parse_mode="HTML")


# ── How it works ─────────────────────────────────────────────────────
async def show_how_it_works(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Explain the format before the parent commits to a lesson."""
    q = update.callback_query
    await q.answer()
    buttons = [("⬅️ Назад", "back:start")]
    await q.edit_message_text(HOW_IT_WORKS, reply_markup=kbd(buttons), parse_mode="HTML")
    return CHOOSE_AGE


async def help_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/help works anywhere, including in the middle of a lesson."""
    await update.message.reply_text(
        HOW_IT_WORKS,
        reply_markup=kbd([("🦉 Начать разговор", "go_start")]),
        parse_mode="HTML",
    )


# ── Nothing reaches the parent as silence ────────────────────────────
async def nudge(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Reply to anything the conversation did not claim.

    Without this the bot simply ignores stray text and unknown commands,
    which reads as broken rather than as "wrong input".
    """
    if update.message is None:
        return

    awaiting = ctx.user_data.pop("awaiting", None)
    text = (update.message.text or "").strip()
    if awaiting and text:
        if awaiting == "note":
            total = append_note(update, ctx, text)
            # Mid-lesson, carry the way on down here so the parent need not
            # scroll back up to the question for it.
            pending = ctx.user_data.get("next_pending")
            onward = kbd([(pending["label"], pending["data"])]) if isinstance(pending, dict) else None
            await update.message.reply_text(
                f"Записала. Всего у вас сохранено ответов: {total}.\n\n"
                f"Посмотреть — /notes",
                reply_markup=onward,
            )
        elif awaiting == "signup":
            append_signup(update, ctx, text)
            await update.message.reply_text(
                f"Спасибо, заявка сохранена: «{text}»\n\n"
                f"Вам напишут лично, когда соберётся группа под ваше время."
            )
        return

    await update.message.reply_text(
        "Я понимаю только кнопки и команды 🙂\n\n"
        "Нажмите «Начать разговор» или отправьте /start.",
        reply_markup=kbd([("🦉 Начать разговор", "go_start")]),
    )


async def stale_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Answer a button whose conversation no longer exists.

    Conversation state lives in memory, so every restart orphans the
    buttons already sitting in people's chats. Unanswered, they spin
    forever; answered, they explain themselves.
    """
    q = update.callback_query
    await q.answer("Это сообщение устарело. Отправьте /start, чтобы начать заново.", show_alert=True)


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
    ctx.user_data["awaiting"] = "signup"
    q = update.callback_query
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
            "Пока ничего не записано.\n\n"
            "В конце урока есть кнопка «Записать, что сказал ребёнок» — "
            "или отправьте /note в любой момент."
        )
        return

    lines = [f"✍️ Ваши записи — {len(notes)}\n"]
    for note in notes[-20:]:
        where = note.get("lesson_title") or "вне урока"
        lines.append(f"• {where}\n  {note['text']}\n")
    if len(notes) > 20:
        lines.append(f"…показаны последние 20 из {len(notes)}.")
    await update.message.reply_text("\n".join(lines))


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
        "📊 Сводка",
        "",
        f"Семей в боте: {len(users)}" + (f" (+{fresh} за неделю)" if fresh else ""),
        f"Из них заблокировали бота: {len(left)}",
        f"Запусков всего: {starts}",
        f"Уроков пройдено до конца: {len(done)}",
        "",
        f"🎓 Заявок в группу: {len(signups)}",
    ]
    for r in signups[-10:]:
        who = r.get("first_name") or "без имени"
        handle = f"@{r['username']}" if r.get("username") else f"id {r.get('chat_id')}"
        lines.append(f"  • {who} {handle} — {r.get('answer')}")

    lines += ["", f"✍️ Записанных детских ответов: {len(notes)}"]
    if notes:
        top = Counter(r.get("lesson_title") or "вне урока" for r in notes).most_common(5)
        lines += [f"  • {title} — {n}" for title, n in top]

    if done:
        lines += ["", "Чаще всего доходят до конца:"]
        top = Counter(r.get("lesson_title") or "?" for r in done).most_common(5)
        lines += [f"  • {title} — {n}" for title, n in top]

    ordered = sorted(users.items(), key=lambda kv: kv[1].get("first_seen") or "")
    lines += ["", f"👥 Кто запустил бота ({len(ordered)}):"]
    for cid, r in ordered[-20:]:
        handle = f"@{r['username']}" if r.get("username") else f"id {cid}"
        mark = " ⛔️ заблокировал" if r.get("blocked") else ""
        seen = (r.get("last_seen") or "")[:10]
        lines.append(
            f"  • {r.get('first_name') or 'без имени'} {handle} — "
            f"запусков {r.get('starts', 0)}, был {seen}{mark}"
        )
    if len(ordered) > 20:
        lines.append(f"  …показаны последние 20 из {len(ordered)}")

    # Plain text on purpose: usernames and whatever parents typed go straight
    # in, and none of it is worth escaping for the sake of bold headings.
    await update.message.reply_text("\n".join(lines))


# ── Errors ───────────────────────────────────────────────────────────
async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Tell the parent something broke, instead of leaving a silent button.

    A callback was already answered by its handler before most failures, so
    an alert would not reach anyone — send a fresh message to the chat.
    """
    logger.error("Handler failed on %s", update, exc_info=ctx.error)
    chat = update.effective_chat if isinstance(update, Update) else None
    if chat is None:
        return
    try:
        await ctx.bot.send_message(
            chat.id,
            "Что-то пошло не так 😕\n\nОтправьте /start, чтобы начать заново — "
            "разговор продолжится с начала урока.",
        )
    except Exception:  # never let the error handler raise another error
        logger.exception("Could not deliver the error notice to chat %s", chat.id)


# ── Restart ──────────────────────────────────────────────────────────
async def restart(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    return await start(update, ctx)


# ── Cancel ───────────────────────────────────────────────────────────
async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("До встречи! 🦉 Напишите /start, чтобы начать заново.")
    return ConversationHandler.END


# ── Main ─────────────────────────────────────────────────────────────
async def set_commands(app: Application) -> None:
    """Fill the in-app command menu so /start and /help are discoverable."""
    await app.bot.set_my_commands(
        [
            BotCommand("start", "Начать разговор"),
            BotCommand("help", "Как это работает"),
            BotCommand("probes", "Что спросить, если разговор ушёл в сторону"),
            BotCommand("note", "Записать, что сказал ребёнок"),
            BotCommand("notes", "Мои записи"),
            BotCommand("group", "Занятия с автором бота"),
        ]
    )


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
                CallbackQueryHandler(show_how_it_works, pattern=r"^how$"),
                CallbackQueryHandler(start, pattern=r"^back:start$"),
            ],
            CHOOSE_LESSON: [
                CallbackQueryHandler(choose_lesson, pattern=r"^(lesson:|back:)"),
            ],
            SHOW_STORY: [
                CallbackQueryHandler(story_read, pattern=r"^story_read$"),
                CallbackQueryHandler(show_stimulus, pattern=r"^stimulus$"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
            ],
            LEVEL1: [
                CallbackQueryHandler(level1_answer, pattern=r"^branch:"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
            ],
            LEVEL2: [
                CallbackQueryHandler(level2_answer, pattern=r"^l3:"),
                CallbackQueryHandler(follow_up_2, pattern=r"^next_q$"),
                CallbackQueryHandler(ask_for_note, pattern=r"^note$"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
            ],
            LEVEL3: [
                CallbackQueryHandler(show_closing, pattern=r"^closing$"),
                CallbackQueryHandler(next_level3_screen, pattern=r"^next_l3$"),
                CallbackQueryHandler(ask_for_note, pattern=r"^note$"),
                CallbackQueryHandler(show_probes, pattern=r"^probes$"),
            ],
            CLOSING: [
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
            # Checked while a lesson is running, so the standing button
            # restarts instead of falling through to the nudge.
            MessageHandler(filters.Regex(f"^{BTN_START}$"), start),
        ],
        per_message=False,
    )

    app.add_handler(conv)
    # Checked only after the conversation declines an update, so these never
    # interfere with a lesson in progress.
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("probes", show_probes))
    app.add_handler(CommandHandler("note", ask_for_note))
    app.add_handler(CommandHandler("notes", show_notes))
    app.add_handler(CommandHandler("group", ask_for_signup))
    # Not in the command menu: it is only for the author, and advertising it
    # to everyone else would invite poking at it.
    app.add_handler(CommandHandler("admin", admin_report))
    app.add_handler(ChatMemberHandler(track_membership, ChatMemberHandler.MY_CHAT_MEMBER))
    # Probes and help change no conversation state, so the standing buttons
    # work mid-lesson and leave the parent exactly where they were.
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_PROBES}$"), show_probes))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_HELP}$"), help_command))
    app.add_handler(MessageHandler(filters.ALL, nudge))
    # Before stale_button: these questions need no conversation state, so a
    # probes button from before a restart should still answer.
    app.add_handler(CallbackQueryHandler(show_probes, pattern=r"^probes$"))
    app.add_handler(CallbackQueryHandler(ask_for_note, pattern=r"^note$"))
    app.add_handler(CallbackQueryHandler(ask_for_signup, pattern=r"^signup$"))
    app.add_handler(CallbackQueryHandler(stale_button))
    app.add_error_handler(on_error)

    logger.info("Bot started. Polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

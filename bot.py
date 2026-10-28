"""
Философия для детей 🦉 — Telegram-бот
Ведёт родителей через философские диалоги с детьми.
"""

import json
import logging
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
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


# ── Helpers ──────────────────────────────────────────────────────────
def kbd(buttons: list[tuple[str, str]], columns: int = 1) -> InlineKeyboardMarkup:
    """Build an InlineKeyboardMarkup from (text, callback_data) pairs."""
    rows = []
    for i in range(0, len(buttons), columns):
        rows.append(
            [InlineKeyboardButton(t, callback_data=d) for t, d in buttons[i : i + columns]]
        )
    return InlineKeyboardMarkup(rows)


def lessons_for_age(age_group: str) -> list[dict]:
    return [l for l in LESSONS.values() if l["age_group"] == age_group]


# ── /start ───────────────────────────────────────────────────────────
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Greet the user and ask for the age group."""
    ctx.user_data.clear()
    text = (
        "🦉 *Философия для детей*\n\n"
        "Этот бот поможет вам провести философский разговор с ребёнком.\n\n"
        "Выберите возрастную группу:"
    )
    buttons = [
        ("5-8 лет  ·  Первые вопросы", "age:5-8"),
        ("9-12 лет  ·  Глубже", "age:9-12"),
    ]
    if update.message:
        await update.message.reply_text(text, reply_markup=kbd(buttons), parse_mode="Markdown")
    elif update.callback_query:
        await update.callback_query.edit_message_text(
            text, reply_markup=kbd(buttons), parse_mode="Markdown"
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

    group_name = "Первые вопросы" if age == "5-8" else "Глубже"
    text = f"📚 *{group_name}* ({age} лет)\n\nВыберите урок:"
    buttons = [(f"🔹 {l['title']}", f"lesson:{l['lesson_id']}") for l in available]
    buttons.append(("⬅️ Назад", "back:start"))
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="Markdown")
    return CHOOSE_LESSON


# ── Lesson selected → show intro + story ─────────────────────────────
async def choose_lesson(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    if q.data == "back:start":
        return await start(update, ctx)

    lesson_id = q.data.split(":")[1]
    lesson = LESSONS[lesson_id]
    ctx.user_data["lesson"] = lesson
    ctx.user_data["branch_path"] = []  # track which branches child took

    # Intro
    duration = lesson.get("duration_minutes", "10-15")
    intro = (
        f"🦉 *{lesson['title']}*\n"
        f"Тема: {lesson['theme']}  ·  {duration} минут\n\n"
        f"{lesson['intro_text']}"
    )
    await q.edit_message_text(intro, parse_mode="Markdown")

    # Story + button to proceed
    story_text = f"📖 *Прочитайте ребёнку вслух:*\n\n{lesson['story']}"
    buttons = [("Готово, прочитали! ✅", "story_read")]
    await q.message.reply_text(story_text, reply_markup=kbd(buttons), parse_mode="Markdown")
    return SHOW_STORY


# ── Story read → Level 1 question ────────────────────────────────────
async def story_read(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = ctx.user_data["lesson"]

    text = f"❓ Спросите ребёнка:\n\n*«{lesson['main_question']}»*\n\nВыберите, что ответил ребёнок:"
    buttons = [(b["label"], f"branch:{b['id']}") for b in lesson["branches"]]
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="Markdown")
    return LEVEL1


# ── Level 1 answer → Level 2 deepening ──────────────────────────────
async def level1_answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = ctx.user_data["lesson"]
    branch_id = q.data.split(":")[1]

    branch = next((b for b in lesson["branches"] if b["id"] == branch_id), None)
    if branch is None:  # stale button from a previous version of the lesson
        logger.warning("Unknown branch %r in lesson %r", branch_id, lesson["lesson_id"])
        return await start(update, ctx)
    ctx.user_data["current_branch"] = branch
    ctx.user_data["branch_path"].append(branch_id)

    # Build follow-up text
    text = f"🌿 Спросите дальше:\n\n*«{branch['follow_up_1']}»*"
    if branch.get("follow_up_2"):
        text += f"\n\nПодождите ответа. Потом:\n\n*«{branch['follow_up_2']}»*"

    # Determine available Level 3 options
    leads_to = branch.get("leads_to", ["level3v"])
    level3_map = {item["id"]: item for item in lesson["level3"]}
    buttons = []
    for l3_id in leads_to:
        if l3_id in level3_map:
            buttons.append((f"➡️ {level3_map[l3_id]['title']}", f"l3:{l3_id}"))

    # Add a "child answered, move on" fallback
    if not buttons:
        buttons.append(("Продолжить ➡️", "l3:level3v"))

    text += "\n\nКуда двигаемся дальше?"
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="Markdown")
    return LEVEL2


# ── Level 2 → Level 3 ───────────────────────────────────────────────
async def level2_answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = ctx.user_data["lesson"]
    l3_id = q.data.split(":")[1]

    level3_item = next((item for item in lesson["level3"] if item["id"] == l3_id), None)
    if level3_item is None:  # leads_to references an id that no longer exists
        logger.warning("Unknown level3 %r in lesson %r", l3_id, lesson["lesson_id"])
        return await show_closing(update, ctx)
    ctx.user_data["level3_id"] = l3_id

    text = f"🌊 *{level3_item['title']}*\n\nСпросите:\n\n*«{level3_item['question']}»*"

    if level3_item.get("follow_up"):
        text += f"\n\nПодождите. Потом:\n\n*«{level3_item['follow_up']}»*"
    if level3_item.get("reveal"):
        text += f"\n\nСкажите ребёнку:\n\n_{level3_item['reveal']}_"
    if level3_item.get("text"):
        text += f"\n\nСкажите ребёнку:\n\n_{level3_item['text']}_"

    buttons = [("Завершить урок 🎯", "closing")]
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="Markdown")
    return LEVEL3


# ── Level 3 → Closing ───────────────────────────────────────────────
async def show_closing(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = ctx.user_data["lesson"]
    closing = lesson["closing"]

    text = f"🎯 *{closing.get('celebration', 'Отлично!')}*\n\n"

    # ── Summary: what we discussed today ──
    text += f"*Сегодня мы обсуждали:* {lesson['theme']}\n\n"

    # For 9-12 lessons with philosopher conclusions — show the matching one
    phil_conclusions = lesson.get("philosopher_conclusions")
    if phil_conclusions:
        branch = ctx.user_data.get("current_branch", {})
        conclusion_keys = branch.get("child_conclusion_maps_to", ["open"])
        conclusion_key = conclusion_keys[0] if conclusion_keys else "open"
        conclusion = phil_conclusions.get(conclusion_key, phil_conclusions.get("open", {}))
        if conclusion and conclusion.get("text"):
            text += f"*Скажите ребёнку:*\n_{conclusion['text']}_\n\n"
        common = phil_conclusions.get("common_ending")
        if common:
            text += f"_{common}_\n\n"

    takeaways = closing.get("takeaways", [])
    if takeaways:
        text += "*Что мы узнали:*\n"
        for t in takeaways:
            text += f"💡 {t}\n"
        text += "\n"

    thought = closing.get("thought_prompt") or closing.get("dinner_question")
    if thought:
        text += f"💬 *Вопрос на потом:*\n_{thought}_\n\n"

    # ── Brief philosopher summary for parents ──
    parent = lesson.get("parent_section", {})
    philosophers = parent.get("philosophers", [])
    if philosophers:
        names = ", ".join(p["name"] for p in philosophers[:4])
        text += f"*Философы за этой темой:* {names}\n"
        text += "Нажмите «Подробнее», чтобы узнать их идеи, книги и видео.\n"

    buttons = [
        ("📚 Подробнее для родителей", "parent"),
        ("🏠 Главное меню", "restart"),
    ]
    await q.edit_message_text(text, reply_markup=kbd(buttons), parse_mode="Markdown")
    return CLOSING


# ── Parent section ───────────────────────────────────────────────────
async def show_parent_section(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lesson = ctx.user_data["lesson"]
    parent = lesson.get("parent_section", {})

    # Philosophers
    text = "📚 *Подробнее для родителей*\n\n"
    text += "*Философы за этим уроком:*\n\n"
    for p in parent.get("philosophers", []):
        text += f"*{p['name']}* ({p['years']})\n{p['idea']}\n\n"

    # Modern applications (if any)
    apps = parent.get("modern_applications", [])
    if apps:
        text += "*Современные применения:*\n"
        for a in apps:
            text += f"• {a}\n"
        text += "\n"

    # Books
    books = parent.get("books", [])
    if books:
        text += "*Что почитать:*\n"
        for b in books:
            text += f"📖 {b}\n"
        text += "\n"

    # Videos
    videos = parent.get("videos", [])
    if videos:
        text += "*🎥 Видео:*\n"
        for v in videos:
            audience = f" ({v['audience']})" if v.get("audience") else ""
            text += f"• [{v['title']}]({v['url']}){audience}\n"

    buttons = [("🏠 Главное меню", "restart")]

    # Telegram has 4096 char limit — split if needed
    if len(text) > 4000:
        # Send first part without buttons
        await q.edit_message_text(text[:4000], parse_mode="Markdown", disable_web_page_preview=True)
        await q.message.reply_text(
            text[4000:], reply_markup=kbd(buttons), parse_mode="Markdown", disable_web_page_preview=True
        )
    else:
        await q.edit_message_text(
            text, reply_markup=kbd(buttons), parse_mode="Markdown", disable_web_page_preview=True
        )
    return PARENT_SECTION


# ── Restart ──────────────────────────────────────────────────────────
async def restart(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    return await start(update, ctx)


# ── Cancel ───────────────────────────────────────────────────────────
async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("До встречи! 🦉 Напишите /start, чтобы начать заново.")
    return ConversationHandler.END


# ── Main ─────────────────────────────────────────────────────────────
def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN not set. Create .env file with BOT_TOKEN=your_token")

    load_lessons()
    if not LESSONS:
        raise RuntimeError(f"No usable lessons found in {LESSONS_DIR} — refusing to start")
    logger.info("Loaded %d lessons", len(LESSONS))

    app = Application.builder().token(token).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            CHOOSE_AGE: [CallbackQueryHandler(choose_age, pattern=r"^age:")],
            CHOOSE_LESSON: [
                CallbackQueryHandler(choose_lesson, pattern=r"^(lesson:|back:)"),
            ],
            SHOW_STORY: [CallbackQueryHandler(story_read, pattern=r"^story_read$")],
            LEVEL1: [CallbackQueryHandler(level1_answer, pattern=r"^branch:")],
            LEVEL2: [CallbackQueryHandler(level2_answer, pattern=r"^l3:")],
            LEVEL3: [CallbackQueryHandler(show_closing, pattern=r"^closing$")],
            CLOSING: [
                CallbackQueryHandler(show_parent_section, pattern=r"^parent$"),
                CallbackQueryHandler(restart, pattern=r"^restart$"),
            ],
            PARENT_SECTION: [
                CallbackQueryHandler(restart, pattern=r"^restart$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel), CommandHandler("start", start)],
        per_message=False,
    )

    app.add_handler(conv)
    logger.info("Bot started. Polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Check every lessons/*.json before deploying.

Run from the repo root:  python3 validate_lessons.py
Exit code 1 means at least one ERROR — do not deploy.

ERROR   breaks the lesson at runtime (bot skips the file, or the dialogue
        dead-ends, or Telegram refuses to send the message).
WARNING works, but drifts from the canonical lesson shape.
"""

import json
import re
import sys
import os
from pathlib import Path
from typing import Any

LESSONS_DIR = Path(__file__).parent / os.getenv("LESSONS_DIR", "lessons")  # lessons_en for the English bot

AGE_GROUPS = {"5-8", "9-12"}

# Fields bot.py dereferences directly, so a lesson without them breaks at
# runtime. Mirrors REQUIRED_FIELDS in bot.py — keep the two in step.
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

# Keys whose values never reach a message, so their content is unconstrained.
NOT_RENDERED = {
    "lesson_id",
    "id",
    "age_group",
    "duration_minutes",
    "to",
    "child_conclusion_maps_to",
    "design_principle",
    "philosopher",
    "audience",
    "url",
    "one_question_per_screen",
    "skill",
    "book",
    "lang",
    "subs_ru",
    "dub_ru",
}

TELEGRAM_LIMIT = 4096

# Marks a YouTube search-results page rather than a specific video.
SEARCH_URL = "results?search_query"

# Must match bot.VIDEO_LANGUAGES.
VIDEO_LANGS = {"ru", "en", "none"}

# Must match bot.SKILLS.
SKILLS = {"rephrase", "why", "example", "objection"}


class Report:
    """Collects findings for one file."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def print(self) -> None:
        mark = "FAIL" if self.errors else ("warn" if self.warnings else " ok ")
        print(f"[{mark}] {self.name}")
        for msg in self.errors:
            print(f"       ERROR    {msg}")
        for msg in self.warnings:
            print(f"       warning  {msg}")


# ── Text checks ──────────────────────────────────────────────────────
# There used to be a scan for Markdown characters here. bot.py now sends
# HTML and escapes every value it takes from a lesson, so no character in
# lesson text can break a message any more, and flagging asterisks would
# only reject legitimate prose.


def check_lengths(lesson: dict, rep: Report) -> None:
    """Flag text that would exceed Telegram's per-message limit."""
    src = lesson.get("source")
    if src is not None:
        if not isinstance(src, dict) or not all(src.get(k) for k in ("author", "title")):
            rep.error("source: needs 'author' and 'title' — the excerpt would go uncredited")
            src = {}
    else:
        src = {}
    # Mirrors story_message() in bot.py.
    story_block = (f"📖 *Прочитайте ребёнку вслух:*\n{src.get('author', '')}, «{src.get('title', '')}» — "
                   f"{src.get('part', '')}\n\n{lesson.get('story', '')}\n\n{src.get('note', '')}")
    if len(story_block) > TELEGRAM_LIMIT:
        rep.error(f"story: {len(story_block)} chars rendered, limit is {TELEGRAM_LIMIT}")

    # The closing screen carries the conclusion, its objection, the takeaways
    # and two questions; the longest conclusion is the one that counts.
    concl = lesson.get("philosopher_conclusions") or {}
    longest = max((len(v.get("text", "")) + len(v.get("objection", ""))
                   for v in concl.values() if isinstance(v, dict)), default=0)
    closing = lesson.get("closing") or {}
    closing_len = (longest + len(concl.get("common_ending", "") or "")
                   + sum(len(t) + 4 for t in closing.get("takeaways", []))
                   + len(closing.get("thought_prompt", "")) + len(closing.get("today", "")) + 900)
    if closing_len > TELEGRAM_LIMIT:
        rep.error(f"closing: about {closing_len} chars rendered, limit is {TELEGRAM_LIMIT}")

    setup = lesson.get("parent_setup", "")
    if len(setup) + 120 > TELEGRAM_LIMIT:
        rep.error(f"parent_setup: about {len(setup) + 120} chars rendered, limit is {TELEGRAM_LIMIT}")

    intro = (
        f"🦉 *{lesson.get('title', '')}*\n"
        f"Тема: {lesson.get('theme', '')}  ·  {lesson.get('duration_minutes', '')} минут\n\n"
        f"{lesson.get('intro_text', '')}"
    )
    if len(intro) > TELEGRAM_LIMIT:
        rep.error(f"intro_text: {len(intro)} chars rendered, limit is {TELEGRAM_LIMIT}")


# ── Structure checks ─────────────────────────────────────────────────
def check_structure(lesson: dict, rep: Report) -> None:
    """Verify the dialogue graph: branches, level3 targets, philosopher payoff."""
    if lesson.get("age_group") not in AGE_GROUPS:
        rep.error(f"age_group: {lesson.get('age_group')!r} is not one of {sorted(AGE_GROUPS)} — "
                  f"the lesson will never appear in a menu")

    # level3 nodes
    level3 = lesson.get("level3") or []
    if not isinstance(level3, list) or not level3:
        rep.error("level3: must be a non-empty list")
        return
    l3_ids: list[str] = []
    for i, item in enumerate(level3):
        if not isinstance(item, dict) or "id" not in item:
            rep.error(f"level3[{i}]: missing 'id'")
            continue
        l3_ids.append(item["id"])
        if "title" not in item:
            rep.error(f"level3[{item['id']}]: missing 'title' — the button would have no label")
        if not any(k in item for k in ("question", "text", "reveal")):
            rep.error(f"level3[{item['id']}]: none of question/text/reveal — "
                      f"the parent gets an empty prompt")
    for dup in {i for i in l3_ids if l3_ids.count(i) > 1}:
        rep.error(f"level3: duplicate id {dup!r}")

    # branches
    branches = lesson.get("branches") or []
    if not isinstance(branches, list) or not branches:
        rep.error("branches: must be a non-empty list")
        return
    branch_ids: list[str] = []
    for i, branch in enumerate(branches):
        if not isinstance(branch, dict) or "id" not in branch:
            rep.error(f"branches[{i}]: missing 'id'")
            continue
        bid = branch["id"]
        branch_ids.append(bid)
        for field in ("label", "follow_up_1"):
            if field not in branch:
                rep.error(f"branches[{bid}]: missing {field!r}")

        leads_to = branch.get("leads_to") or ["level3v"]
        unreachable = 0
        for j, item in enumerate(leads_to):
            if isinstance(item, str):  # bare id — still accepted by the bot
                target, when = item, None
            elif isinstance(item, dict):
                target, when = item.get("to"), item.get("when")
            else:
                rep.error(f"branches[{bid}]: leads_to[{j}] must be an id or "
                          f"an object with 'to'")
                unreachable += 1
                continue
            if target not in l3_ids:
                rep.error(f"branches[{bid}]: leads_to {target!r} is not a level3 id")
                unreachable += 1
            elif not when:
                rep.warn(f"branches[{bid}]: leads_to[{j}] has no 'when' — the button falls "
                         f"back to the level3 title, so the parent picks a topic instead "
                         f"of recognising the child's answer")
        if unreachable == len(leads_to) and "level3v" not in l3_ids:
            rep.error(f"branches[{bid}]: no reachable level3 — the dialogue dead-ends here")
    for dup in {i for i in branch_ids if branch_ids.count(i) > 1}:
        rep.error(f"branches: duplicate id {dup!r}")

    # philosopher payoff (the 9-12 shape)
    conclusions = lesson.get("philosopher_conclusions")
    if conclusions:
        for branch in branches:
            keys = branch.get("child_conclusion_maps_to") or []
            if not keys:
                rep.warn(f"branches[{branch.get('id')}]: no child_conclusion_maps_to — "
                         f"falls back to the 'open' conclusion")
            for key in keys:
                if key not in conclusions:
                    rep.error(f"branches[{branch.get('id')}]: child_conclusion_maps_to "
                              f"{key!r} has no entry in philosopher_conclusions")
        if "open" not in conclusions:
            rep.error("philosopher_conclusions: missing 'open' — used as the fallback")
        # A conclusion no branch maps to is never shown — usually left over
        # from a branch that was rewritten away.
        reached = {k for b in branches for k in b.get("child_conclusion_maps_to") or []}
        reached.add("open")
        for key in conclusions:
            if key != "common_ending" and key not in reached:
                rep.error(f"philosopher_conclusions[{key}]: no branch maps to it, "
                          f"so the bot never shows it")
    else:
        rep.warn("no philosopher_conclusions — the child never learns a philosopher "
                 "agreed with them")

    if lesson.get("skill") not in SKILLS:
        rep.warn(f"skill: {lesson.get('skill')!r} is not one of {sorted(SKILLS)} — the "
                 f"lesson teaches the parent no facilitation skill and shows every line")
    check_skill_practice(lesson, branches, rep)
    for key, v in (lesson.get("philosopher_conclusions") or {}).items():
        text = v.get("text", "") if isinstance(v, dict) else ""
        if any(p in text for p in AGREEMENT):
            rep.warn(f"philosopher_conclusions[{key}]: tells the child a philosopher agrees "
                     f"with them — an appeal to authority; say how the philosopher thought instead")

    # closing
    closing = lesson.get("closing") or {}
    if not closing.get("takeaways"):
        rep.warn("closing.takeaways: empty")
    if "dinner_question" in closing and "thought_prompt" not in closing:
        rep.warn("closing.dinner_question: older name for 'thought_prompt'")
    if not closing.get("today"):
        rep.warn("closing.today: missing — the closing falls back to the bare theme "
                 "instead of a sentence said to the child")
    if not (closing.get("thought_prompt") or closing.get("dinner_question")):
        rep.warn("closing: no thought_prompt — the lesson ends without a question for later")

    # parent section
    parent = lesson.get("parent_section") or {}
    if not parent.get("philosophers"):
        rep.warn("parent_section.philosophers: empty")
    for i, p in enumerate(parent.get("philosophers", [])):
        for field in ("name", "years", "idea"):
            if field not in p:
                rep.error(f"parent_section.philosophers[{i}]: missing {field!r}")
        if "book" in p:
            rep.warn(f"parent_section.philosophers[{p.get('name', i)}]: 'book' is never "
                     f"rendered — list it in parent_section.books instead")
    videos = parent.get("videos", [])
    for i, v in enumerate(videos):
        for field in ("title", "url", "lang"):
            if field not in v:
                rep.error(f"parent_section.videos[{i}]: missing {field!r}")
        # The bot names the language next to each link; an unknown code would crash it.
        if v.get("lang") not in VIDEO_LANGS:
            rep.error(f"parent_section.videos[{i}]: lang must be one of {sorted(VIDEO_LANGS)}")
        url = v.get("url", "")
        # A search-results page is a placeholder. A parent can work with one;
        # handing one to a child is handing them nothing.
        if SEARCH_URL in url and v.get("audience") == "ребёнок":
            rep.error(f"parent_section.videos[{i}]: a search-results link cannot be "
                      f"marked for a child — find an actual video or drop the entry")
    if videos and not any(SEARCH_URL not in v.get("url", "") for v in videos):
        rep.warn("parent_section.videos: every link is a search-results page, so the "
                 "lesson offers no actual video")


# What each skill needs written into every answer branch, so the lesson
# practises its skill rather than only naming it. "Другой ответ" takes any
# answer and is left generic.
# Rephrasing and asking why are the same moves in every lesson and the bot
# explains them itself; only these two stages need lesson-specific questions.
SKILL_PRACTICE: dict = {}
# "The philosopher thought just like you" closes the talk; the author asked
# for the philosopher's view to be told plainly, as one view among others.
AGREEMENT = ("Похожую мысль", "Похоже думал", "думал так же", "думал похоже",
             "согласился бы с тобой", "ровно это", "ровно этот", "то же самое")
EXAMPLE_ASK = ("пример", "вспомни", "example", "think of", "remember")
OBJECTION_ASK = ("не соглас", "мог бы сказать", "мог бы спросить",
                 "disagree", "could say", "could ask", "might say")
# «А бывает…» in Russian; in English the counter-case question after
# "Then ask:" uses "ever", "Is there…" or "Can…".
COUNTER_CASE = re.compile(r"А бывает|Then ask: “[^”]*\b(ever|Is there|Are there|Can)\b")


def check_skill_practice(lesson: dict, branches: list, rep: "Report") -> None:
    skill = lesson.get("skill")
    for b in branches:
        if not isinstance(b, dict) or b.get("id") == "other":
            continue
        bid, q1 = b.get("id"), (b.get("follow_up_1") or "").lower()
        if skill in SKILL_PRACTICE:
            field, what = SKILL_PRACTICE[skill]
            if not b.get(field):
                rep.warn(f"branches[{bid}]: no {field!r} — a {skill} lesson needs {what}")
        elif skill == "example":
            if not any(w in q1 for w in EXAMPLE_ASK) or not COUNTER_CASE.search(b.get("follow_up_1_hint") or ""):
                rep.warn(f"branches[{bid}]: an example lesson should ask for an example in "
                         f"follow_up_1 and a counter-case («А бывает…») in its hint")
        elif skill == "objection":
            if not any(w in q1 for w in OBJECTION_ASK):
                rep.warn(f"branches[{bid}]: an objection lesson should ask in follow_up_1 "
                         f"who could disagree")


# ── Main ─────────────────────────────────────────────────────────────
def main() -> int:
    paths = sorted(LESSONS_DIR.glob("*.json"))
    if not paths:
        print(f"No lessons found in {LESSONS_DIR}")
        return 1

    reports: list[Report] = []
    seen_ids: dict[str, str] = {}  # lesson_id → file name

    for path in paths:
        rep = Report(path.name)
        reports.append(rep)
        try:
            with open(path, encoding="utf-8") as f:
                lesson = json.load(f)
        except json.JSONDecodeError as exc:
            rep.error(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}")
            continue
        except OSError as exc:
            rep.error(f"cannot read: {exc}")
            continue

        if not isinstance(lesson, dict):
            rep.error("top level must be an object")
            continue

        missing = [f for f in REQUIRED_FIELDS if f not in lesson]
        if missing:
            rep.error(f"missing required field(s): {', '.join(missing)} — "
                      f"the bot will skip this file")

        lesson_id = lesson.get("lesson_id")
        if lesson_id:
            if lesson_id in seen_ids:
                rep.error(f"lesson_id {lesson_id!r} already used by {seen_ids[lesson_id]} — "
                          f"one lesson would silently replace the other")
            seen_ids[lesson_id] = path.name

        check_structure(lesson, rep)
        check_lengths(lesson, rep)

    for rep in reports:
        rep.print()

    errors = sum(len(r.errors) for r in reports)
    warnings = sum(len(r.warnings) for r in reports)
    print(f"\n{len(reports)} lesson(s), {errors} error(s), {warnings} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

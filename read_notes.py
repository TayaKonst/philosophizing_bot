#!/usr/bin/env python3
"""
Read the collection of what children actually said.

notes.jsonl is append-only and grows one line per saved answer. This groups
it by lesson so the corpus is readable as material rather than as a log.

Run it where the file lives:

    ssh sgkids 'cd /opt/philosophizing_bot && python3 read_notes.py'
    ssh sgkids 'cd /opt/philosophizing_bot && python3 read_notes.py --lesson fair_share'

Needs nothing but the standard library.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

NOTES_FILE = Path(__file__).parent / "notes.jsonl"


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    records = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except ValueError:
                print(f"  (строка {n} повреждена, пропущена)", file=sys.stderr)
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Коллекция детских ответов.")
    parser.add_argument("--lesson", help="только один урок, по lesson_id")
    parser.add_argument("--counts", action="store_true", help="только сводка по урокам")
    args = parser.parse_args()

    records = load(NOTES_FILE)
    if not records:
        print("Пока пусто. Записи появятся, когда родители начнут сохранять ответы.")
        return 0

    if args.lesson:
        records = [r for r in records if r.get("lesson_id") == args.lesson]
        if not records:
            print(f"По уроку {args.lesson!r} записей нет.")
            return 0

    by_lesson: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_lesson[r.get("lesson_title") or "вне урока"].append(r)

    families = len({r.get("chat_id") for r in records})
    dates = sorted(r["at"][:10] for r in records if r.get("at"))
    print(f"Ответов: {len(records)} · семей: {families} · с {dates[0]} по {dates[-1]}")
    print("=" * 66)

    for title, items in sorted(by_lesson.items(), key=lambda kv: -len(kv[1])):
        print(f"\n{title} — {len(items)}")
        if args.counts:
            continue
        for r in items:
            branch = f" [{r['branch']}]" if r.get("branch") else ""
            mark = "вопрос ребёнка: " if r.get("kind") == "question" else ""
            print(f"  · {mark}{r['text']}{branch}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

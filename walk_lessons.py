#!/usr/bin/env python3
"""
Render every path through every lesson, to catch a node shape the message
builder cannot handle.

validate_lessons.py checks the data against the schema; this checks it
against the actual renderer, which is how "Задумался" stayed broken: the
open-ending node carries only 'text', the builder demanded 'question'.

Needs the bot's dependencies, so run it where they are installed:

    ssh sgkids 'cd /opt/philosophizing_bot && venv/bin/python walk_lessons.py'

Exit code 1 means at least one path raises — do not deploy.
"""

import json
import sys

import bot


def main() -> int:
    bot.load_lessons()
    total = failed = 0

    for lesson in bot.LESSONS.values():
        level3_map = {item["id"]: item for item in lesson["level3"]}
        print(f'=== {lesson["title"]} ({lesson["age_group"]}) ===')
        for branch in lesson["branches"]:
            for route in bot.routes_for(branch, level3_map):
                total += 1
                try:
                    item = level3_map[route["to"]]
                    text = bot.level3_text(item, route["say"])
                    bot.level3_screens(lesson, item, route["say"])
                except Exception as exc:  # noqa: BLE001 — report, don't crash the walk
                    failed += 1
                    print(f'  FAIL {branch["id"]:<14} → {route["to"]:<9} '
                          f'{type(exc).__name__}: {exc}')
                    continue
                print(f'  ok   {branch["id"]:<14} → {route["to"]:<9} '
                      f'{text.splitlines()[0][:46]}')

        # The Mini App gets the same lesson as one graph of screens.
        total += 1
        try:
            graph = bot.lesson_graph(lesson)
            json.dumps(graph, ensure_ascii=False)
            assert graph["branches"] and all(b["routes"] for b in graph["branches"]), "empty graph"
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL app graph {type(exc).__name__}: {exc}")

    print(f"\n{total} path(s) walked, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

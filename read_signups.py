#!/usr/bin/env python3
"""
Read who asked to join a live group, and from where.

Every line in signups.jsonl is one family tapping the button after a
lesson. The point is the timezone column: the schedule should follow where
people actually are, not where you hope they are.

    ssh sgkids 'cd /opt/philosophizing_bot && python3 read_signups.py'

Needs nothing but the standard library.
"""

import json
import sys
from collections import Counter
from pathlib import Path

SIGNUPS_FILE = Path(__file__).parent / "signups.jsonl"


def main() -> int:
    if not SIGNUPS_FILE.exists():
        print("Заявок пока нет.")
        return 0

    records = []
    with open(SIGNUPS_FILE, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except ValueError:
                print(f"  (строка {n} повреждена, пропущена)", file=sys.stderr)

    if not records:
        print("Заявок пока нет.")
        return 0

    by_group = Counter(r.get("age_group") or "не из урока" for r in records)
    print(f"Заявок: {len(records)}")
    print("По возрастным группам: " + ", ".join(f"{k} — {v}" for k, v in by_group.most_common()))
    print("=" * 70)

    for r in records:
        who = r.get("first_name") or "без имени"
        handle = f"@{r['username']}" if r.get("username") else f"id {r.get('chat_id')}"
        after = r.get("after_lesson") or "—"
        print(f"\n{r['at'][:10]}  {who}  {handle}")
        print(f"  {r['answer']}")
        print(f"  (после урока: {after})")

    print("\n" + "=" * 70)
    print("Написать можно по @username, а если его нет — ответить этому chat_id")
    print("через broadcast.py или вручную из своего аккаунта.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

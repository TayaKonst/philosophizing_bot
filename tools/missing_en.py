#!/usr/bin/env python3
"""List the Russian strings that have no English yet.

Reads every _("…") in bot.py, album.py and cards.py and every T("…") in
webapp/app.js, and checks texts/en.py and webapp/i18n.js. Strings meant only
for the author are listed in texts/en.py RU_ONLY and skipped.
  python3 tools/missing_en.py          # what is missing
  python3 tools/missing_en.py --all    # every key, as a JSON skeleton
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from texts.en import EN, RU_ONLY  # noqa: E402


def py_keys() -> list[str]:
    keys = []
    for name in ("bot.py", "album.py", "cards.py"):
        tree = ast.parse((ROOT / name).read_text())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_"
                    and node.args and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                keys.append(node.args[0].value)
    return list(dict.fromkeys(keys))


def js_keys() -> list[str]:
    src = (ROOT / "webapp" / "app.js").read_text()
    out = []
    for m in re.finditer(r'\bT\(([^()]*?)(?:,\s*\{[^()]*\})?\)', src):
        out += [json.loads(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', m.group(1))]
    # T("…", { x: esc(y) }) — the vars hold parentheses the pattern above can't span
    out += [json.loads(s) for s in re.findall(r'\bT\(\s*("(?:[^"\\]|\\.)*")', src)]
    return [k for k in dict.fromkeys(out) if re.search("[А-Яа-яЁё]", k)]


def js_en() -> dict:
    src = (ROOT / "webapp" / "i18n.js").read_text()
    body = src[src.index("{"): src.rindex("}") + 1]
    return json.loads(body) if body.strip() != "{}" else {}


if __name__ == "__main__":
    py, js, jen = py_keys(), js_keys(), js_en()
    if "--all" in sys.argv:
        print(json.dumps({"py": py, "js": js}, ensure_ascii=False, indent=1))
        sys.exit()
    miss_py = [k for k in py if k not in EN and k not in RU_ONLY]
    miss_js = [k for k in js if k not in jen]
    for k in miss_py:
        print("py:", repr(k[:100]))
    for k in miss_js:
        print("js:", repr(k[:100]))
    print(f"python: {len(py) - len(miss_py)}/{len(py)} done, app: {len(js) - len(miss_js)}/{len(js)} done")
    sys.exit(1 if miss_py or miss_js else 0)

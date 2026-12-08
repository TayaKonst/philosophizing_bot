"""The bot's words, in the language this instance speaks.

Every user-facing string in the code is written in Russian and wrapped in
_(…). The Russian bot gets it back untouched; the English bot (BOT_LANG=en)
looks it up in texts/en.py. A string with no English yet comes back in
Russian — that is how messages meant only for the author (/admin, notices
to the admin chat) stay Russian in both bots — and is reported once in the
log, so `tools/missing_en.py` and the log show what is left to translate.
"""
import logging
import os

logger = logging.getLogger(__name__)
_missing: set[str] = set()


def lang() -> str:
    return os.getenv("BOT_LANG", "ru")


def _(text: str) -> str:
    if lang() == "ru":
        return text
    from texts.en import EN
    out = EN.get(text)
    if out is None:
        if text not in _missing:
            _missing.add(text)
            logger.info("No English for: %r", text[:80])
        return text
    return out


def quote(text: str) -> str:
    """«Russian» or “English” quotation marks around a phrase."""
    return f"«{text}»" if lang() == "ru" else f"\u201c{text}\u201d"

# Philosophy for Children 🦉 — Telegram bot

A Telegram bot that guides parents through philosophical dialogues with their children (ages 5–12). The parent reads a short story aloud, asks one big question, and the bot suggests where to take the conversation next, based on what the child answers.

The method comes from Philosophy for Children (P4C) and philosophical practice: no right answers, just reasons, examples and counter-examples.

## What it does

- **23 lessons in Russian and English**: Plato's cave, the ship of Theseus, the ring of Gyges, free will, fairness, friendship, lying, beauty, infinity and more. Each lesson has a story, a main question, answer branches, a deeper level, what philosophers concluded, and notes for the parent.
- **Branching dialogue**: the parent picks what the child said, and the bot offers the next question.
- **Help mid-conversation**: `/probes` gives follow-up questions when the talk drifts, and `/stuck` helps when the child says "I don't know".
- **Child's thought album**: the parent records the child's answers (`/note`), and the bot turns them into illustrated cards collected in an album (Pillow-generated images and a Telegram Mini App).
- **Privacy**: `/mydata` shows what the bot stores and how to delete it.
- **Two languages**: the bot texts and the Mini App are fully translated. The English lessons are built on English originals (Aesop, Lewis Carroll, Beatrix Potter) rather than translated from Russian.

## Stack

Python 3.12 · python-telegram-bot 21 · Pillow · Telegram Mini App (HTML, CSS, JavaScript) · Docker Compose

## Project structure

```
bot.py               # bot logic: lessons, branches, notes, album, admin tools
cards.py, album.py   # image cards and the thought album
texts/               # bot texts (English translation)
lessons/             # 23 lessons in Russian (JSON)
lessons_en/          # 23 lessons in English (JSON)
webapp/              # Telegram Mini App
validate_lessons.py  # checks lesson files for structure and missing fields
walk_lessons.py      # walks every branch of every lesson
tools/               # art generation, missing-translation checker
```

## Running locally

```bash
cp .env.example .env      # add BOT_TOKEN from @BotFather
docker compose up -d --build
```

Or without Docker:

```bash
pip install -r requirements.txt
python bot.py
```

Check lessons before deploying:

```bash
python validate_lessons.py
```

## Author

Taisiia Konstantinova: philosophy graduate (Kazan Federal University), trained in philosophical practice, and teaches philosophy and critical thinking to children.

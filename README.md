# Leitner Task Manager Bot (Bale)

An intelligent spaced-repetition assistant for **Bale Messenger**, based on the Leitner system with Jalali dates.

## Features

- Leitner review intervals: 1, 3, 7, 30, 90 days
- Priority-sorted task lists (1 → 2 → 3)
- Gamification: stage-based points, streaks, weekly summary
- Progress charts (last 7 days)
- Task management: rename, change priority, duplicate prevention
- **Subject files:** attach documents, photos, videos, and audio to each topic; retrieve them from today's list
- Daily reminder (configurable hour) with priority-1 highlights
- Automatic daily SQLite backup (safe copy via `sqlite3.backup`)
- Auto-reschedule overdue tasks to tomorrow
- Multi-user support via `BALE_ALLOWED_CHAT_IDS`
- Long polling (no webhook) for restricted networks

## Configuration

Copy `.env.example` to `.env`:

```env
BALE_BOT_TOKEN=your_token
BALE_CHAT_ID=your_chat_id
BALE_ALLOWED_CHAT_IDS=
TIMEZONE=Asia/Tehran
REMINDER_HOUR=8
REMINDER_MINUTE=0
LOG_LEVEL=INFO
```

**Security:** Never commit `.env` or `tasks.db`. If a token was exposed, rotate it in BotFather.

## Subject files

Each active topic (مبحث) can have multiple files linked to it. Files are stored by Bale `file_id` in the database (no local copy on disk).

### Upload

1. From the main menu, tap **📎 افزودن فایل**, or open **⚙️ مدیریت مبحث** and tap **📎 افزودن فایل** on a topic.
2. Select the topic.
3. Send one or more files (document, photo, video, audio, or voice).
4. When finished, send **✅ پایان آپلود**.

Supported from **⚙️ مدیریت مبحث** as well: rename, change priority, and add files from the same screen.

### Download (daily review)

1. Open **📅 لیست امروز**.
2. Under each topic, tap **📂 دریافت فایل‌ها**.
3. All files registered for that topic are sent to the chat, one by one.

Deleting a topic also removes its linked file records.

## Run locally

```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Linux:   source venv/bin/activate
pip install -r requirements.txt
python bot_polling.py
```

## Docker

```bash
docker-compose up -d --build
docker logs -f leitner_bot
```

Database is persisted with `./tasks.db:/app/tasks.db`.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Project layout

| Path | Role |
|------|------|
| `bot_polling.py` | Entry point, polling loop, graceful shutdown |
| `app/handlers.py` | Messages and inline callbacks |
| `app/database.py` | Async SQLite |
| `app/models.py` | Jalali dates, Leitner intervals, scoring |
| `app/scheduler.py` | Daily reminder + backup |
| `app/backup.py` | Safe DB snapshot |
| `app/files.py` | Parse incoming attachments; resend by `file_id` |
| `bot_utils.py` | Bale API (message, photo, document, callbacks) |
| `charts.py` | Activity chart |

## License

MIT

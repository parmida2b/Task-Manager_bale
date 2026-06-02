# app/database.py
import logging
from datetime import datetime

import aiosqlite

from app.models import add_days_jdate_str, compute_streak, today_jdate_str

logger = logging.getLogger(__name__)
DB_PATH = "tasks.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                user_id TEXT NOT NULL,
                next_review TEXT NOT NULL,
                stage INTEGER DEFAULT 0,
                priority INTEGER DEFAULT 2,
                is_active INTEGER DEFAULT 1,
                last_review_status TEXT
            )
        """)
        try:
            await db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_active_subject_per_user
                ON tasks(user_id, subject) WHERE is_active = 1
            """)
        except Exception as e:
            logger.warning("Unique subject index skipped: %s", e)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                subject TEXT,
                action_date TEXT,
                status TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_stats (
                chat_id TEXT PRIMARY KEY,
                score INTEGER DEFAULT 0,
                streak INTEGER DEFAULT 0,
                last_streak_date TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT,
                completion_date TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS task_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                user_id TEXT NOT NULL,
                file_id TEXT NOT NULL,
                file_unique_id TEXT,
                file_name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                mime_type TEXT,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
            )
        """)
        await db.commit()


async def log_activity(chat_id: str, date_str: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO activity_log (chat_id, completion_date) VALUES (?, ?)",
            (str(chat_id), date_str),
        )
        await db.commit()


async def get_activity_data(chat_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT completion_date, COUNT(id)
            FROM activity_log
            WHERE chat_id = ?
            GROUP BY completion_date
            ORDER BY completion_date DESC LIMIT 7
            """,
            (str(chat_id),),
        ) as cursor:
            return await cursor.fetchall()


async def task_exists(subject: str, user_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM tasks WHERE subject = ? AND user_id = ? AND is_active = 1",
            (subject, str(user_id)),
        ) as cursor:
            return await cursor.fetchone() is not None


async def add_task(subject: str, user_id: str, next_review: str, priority: int = 2) -> int | None:
    if await task_exists(subject, user_id):
        return None
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO tasks (subject, user_id, next_review, stage, priority) VALUES (?, ?, ?, ?, ?)",
            (subject, str(user_id), next_review, 0, priority),
        )
        await db.commit()
        return cursor.lastrowid


async def get_tasks_for_date(date_str: str, chat_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, subject, stage, priority FROM tasks
            WHERE next_review = ? AND user_id = ? AND is_active = 1
            ORDER BY priority ASC
            """,
            (date_str, str(chat_id)),
        ) as cursor:
            return await cursor.fetchall()


async def get_task_by_id(task_id: int, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, subject, stage, next_review, priority FROM tasks
            WHERE id = ? AND user_id = ? AND is_active = 1
            """,
            (task_id, str(user_id)),
        ) as cursor:
            return await cursor.fetchone()


async def get_task_by_subject(subject: str, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, subject, stage, next_review FROM tasks
            WHERE subject = ? AND user_id = ? AND is_active = 1
            """,
            (subject, str(user_id)),
        ) as cursor:
            return await cursor.fetchone()


async def update_task_after_review(task_id: int, next_review: str, stage: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET next_review = ?, stage = ?, last_review_status = ? WHERE id = ?",
            (next_review, stage, status, task_id),
        )
        await db.commit()


async def log_history(task_id: int, subject: str, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "INSERT INTO history (task_id, subject, action_date, status) VALUES (?, ?, ?, ?)",
            (task_id, subject, now, status),
        )
        await db.commit()


async def deactivate_task(task_id: int, status: str, subject: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET is_active = 0, last_review_status = ? WHERE id = ?",
            (status, task_id),
        )
        await db.commit()
    await log_history(task_id, subject, status)


async def delete_task_by_id(task_id: int, user_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM task_files WHERE task_id = ? AND user_id = ?",
            (task_id, str(user_id)),
        )
        cursor = await db.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, str(user_id)),
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_all_active_tasks(user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, subject, next_review, stage, priority FROM tasks
            WHERE user_id = ? AND is_active = 1
            ORDER BY priority ASC, subject ASC
            """,
            (str(user_id),),
        ) as cursor:
            return await cursor.fetchall()


async def get_all_finished_tasks(user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT subject, last_review_status FROM tasks
            WHERE user_id = ? AND is_active = 0 AND last_review_status = 'finished'
            """,
            (str(user_id),),
        ) as cursor:
            return await cursor.fetchall()


async def get_overdue_tasks(today_str: str, user_id: str | None = None):
    query = "SELECT id, subject, stage FROM tasks WHERE next_review < ? AND is_active = 1"
    params: list = [today_str]
    if user_id:
        query += " AND user_id = ?"
        params.append(str(user_id))
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(query, params) as cursor:
            return await cursor.fetchall()


async def reschedule_task_date(task_id: int, new_date: str, subject: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET next_review = ? WHERE id = ?",
            (new_date, task_id),
        )
        await db.commit()
    await log_history(task_id, subject, "auto_rescheduled")


async def update_task_priority(task_id: int, priority: int, user_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE tasks SET priority = ? WHERE id = ? AND user_id = ? AND is_active = 1",
            (priority, task_id, str(user_id)),
        )
        await db.commit()
        if cursor.rowcount:
            async with db.execute(
                "SELECT subject FROM tasks WHERE id = ?", (task_id,)
            ) as cur:
                row = await cur.fetchone()
                if row:
                    await log_history(task_id, row[0], f"priority_{priority}")
        return cursor.rowcount > 0


async def update_task_subject(task_id: int, new_subject: str, user_id: str) -> str | None:
    """Returns None on success, or an error message string."""
    if await task_exists(new_subject, user_id):
        other = await get_task_by_id(task_id, user_id)
        if other and other[1] != new_subject:
            return "duplicate"
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, str(user_id)),
        ) as cur:
            row = await cur.fetchone()
            if not row:
                return "not_found"
            old_subject = row[0]
        try:
            await db.execute(
                "UPDATE tasks SET subject = ? WHERE id = ? AND user_id = ?",
                (new_subject, task_id, str(user_id)),
            )
            await db.commit()
        except aiosqlite.IntegrityError:
            return "duplicate"
        await log_history(task_id, new_subject, f"renamed_from:{old_subject}")
        return None


async def get_user_stats(chat_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT score, streak, last_streak_date FROM user_stats WHERE chat_id = ?",
            (str(chat_id),),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return row
            await db.execute(
                "INSERT INTO user_stats (chat_id, score, streak) VALUES (?, 0, 0)",
                (str(chat_id),),
            )
            await db.commit()
            return (0, 0, None)


async def update_score(chat_id: str, points: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await get_user_stats(chat_id)
        await db.execute(
            "UPDATE user_stats SET score = score + ? WHERE chat_id = ?",
            (points, str(chat_id)),
        )
        await db.commit()


async def update_streak(chat_id: str, today_str: str) -> int:
    score, streak, last_date = await get_user_stats(chat_id)
    new_streak = compute_streak(last_date, today_str, streak)
    if last_date == today_str:
        return streak
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE user_stats SET streak = ?, last_streak_date = ? WHERE chat_id = ?",
            (new_streak, today_str, str(chat_id)),
        )
        await db.commit()
    return new_streak


async def get_weekly_summary(chat_id: str) -> dict:
    since = add_days_jdate_str(today_jdate_str(), -6)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT COUNT(id) FROM activity_log
            WHERE chat_id = ? AND completion_date >= ?
            """,
            (str(chat_id), since),
        ) as cursor:
            reviews = (await cursor.fetchone())[0]

        async with db.execute(
            """
            SELECT COUNT(*) FROM history h
            INNER JOIN tasks t ON t.id = h.task_id
            WHERE t.user_id = ? AND h.status = 'postponed'
            AND substr(h.action_date, 1, 10) >= ?
            """,
            (str(chat_id), since),
        ) as cursor:
            postpones = (await cursor.fetchone())[0]

        async with db.execute(
            """
            SELECT COUNT(*) FROM history h
            INNER JOIN tasks t ON t.id = h.task_id
            WHERE t.user_id = ? AND h.status = 'finished'
            AND substr(h.action_date, 1, 10) >= ?
            """,
            (str(chat_id), since),
        ) as cursor:
            completed = (await cursor.fetchone())[0]

    score, streak, _ = await get_user_stats(chat_id)
    return {
        "reviews": reviews,
        "postpones": postpones,
        "completed": completed,
        "score": score,
        "streak": streak,
        "since": since,
    }


async def add_task_file(
    task_id: int,
    user_id: str,
    file_id: str,
    file_unique_id: str,
    file_name: str,
    file_type: str,
    mime_type: str,
) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO task_files
            (task_id, user_id, file_id, file_unique_id, file_name, file_type, mime_type, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (task_id, str(user_id), file_id, file_unique_id, file_name, file_type, mime_type, now),
        )
        await db.commit()
        return cursor.lastrowid


async def get_task_files(task_id: int, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, file_id, file_name, file_type, mime_type, uploaded_at
            FROM task_files
            WHERE task_id = ? AND user_id = ?
            ORDER BY uploaded_at ASC
            """,
            (task_id, str(user_id)),
        ) as cursor:
            return await cursor.fetchall()


async def count_task_files(task_id: int, user_id: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(id) FROM task_files WHERE task_id = ? AND user_id = ?",
            (task_id, str(user_id)),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0


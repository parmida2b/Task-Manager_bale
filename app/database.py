# app/database.py
import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "tasks.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                user_id TEXT NOT NULL,
                next_review_date TEXT NOT NULL,
                stage INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                last_result TEXT
            );
            """
        )
        await db.commit()


async def add_task(subject: str, user_id: str, first_review_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO tasks (subject, user_id, next_review_date, stage, active)
            VALUES (?, ?, ?, 0, 1)
            """,
            (subject, user_id, first_review_date),
        )
        await db.commit()


async def get_tasks_for_date(date_str: str, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT id, subject, stage
            FROM tasks
            WHERE next_review_date = ?
              AND active = 1
              AND user_id = ?
            """,
            (date_str, user_id),
        )
        rows = await cursor.fetchall()
    return rows


async def update_task_after_review(task_id: int, next_date: str, new_stage: int, result: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE tasks
            SET next_review_date = ?, stage = ?, last_result = ?
            WHERE id = ?
            """,
            (next_date, new_stage, result, task_id),
        )
        await db.commit()


async def deactivate_task(task_id: int, result: str = "finished"):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE tasks
            SET active = 0, last_result = ?
            WHERE id = ?
            """,
            (result, task_id),
        )
        await db.commit()


async def get_task_by_subject(subject: str, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT id, subject, stage, next_review_date
            FROM tasks
            WHERE subject = ?
              AND user_id = ?
              AND active = 1
            ORDER BY id DESC
            LIMIT 1
            """,
            (subject, user_id),
        )
        row = await cursor.fetchone()
    return row

async def delete_task_by_subject(subject: str, user_id: str):
    """Deletes a task completely from the database."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM tasks WHERE subject = ? AND user_id = ?",
            (subject, user_id)
        )
        await db.commit()

async def get_all_active_tasks(user_id: str):
    """Returns all tasks that are still in the review cycle."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject, next_review, stage FROM tasks WHERE user_id = ? AND is_active = 1",
            (user_id,)
        ) as cursor:
            return await cursor.fetchall()

async def get_all_finished_tasks(user_id: str):
    """Returns all tasks that have completed the 90-day cycle."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject, last_review_status FROM tasks WHERE user_id = ? AND is_active = 0 AND last_review_status = 'finished'",
            (user_id,)
        ) as cursor:
            return await cursor.fetchall()

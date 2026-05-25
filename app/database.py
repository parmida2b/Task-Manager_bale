# app/database.py
import aiosqlite
import os

DB_PATH = "tasks.db"

async def init_db():
    """Initializes the database and creates the tasks table if it doesn't exist."""
    async with aiosqlite.connect(DB_PATH) as db:
        # We use 'next_review' to match the logic in bot_polling.py
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                user_id TEXT NOT NULL,
                next_review TEXT NOT NULL, 
                stage INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1,
                last_review_status TEXT
            )
        """)
        await db.commit()

async def add_task(subject: str, user_id: str, next_review: str):
    """Adds a new topic to the database."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO tasks (subject, user_id, next_review, stage) VALUES (?, ?, ?, ?)",
            (subject, user_id, next_review, 0)
        )
        await db.commit()

async def get_tasks_for_date(date_str: str, user_id: str):
    """Fetches tasks scheduled for a specific date."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, subject, stage FROM tasks WHERE next_review <= ? AND user_id = ? AND is_active = 1",
            (date_str, user_id)
        ) as cursor:
            return await cursor.fetchall()

async def get_task_by_subject(subject: str, user_id: str):
    """Finds a task by its subject name."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, subject, stage, next_review FROM tasks WHERE subject = ? AND user_id = ? AND is_active = 1",
            (subject, user_id)
        ) as cursor:
            return await cursor.fetchone()

async def update_task_after_review(task_id: int, next_review: str, stage: int, status: str):
    """Updates the task after a review is completed or postponed."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET next_review = ?, stage = ?, last_review_status = ? WHERE id = ?",
            (next_review, stage, status, task_id)
        )
        await db.commit()

async def deactivate_task(task_id: int, status: str):
    """Marks a task as finished (inactive)."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET is_active = 0, last_review_status = ? WHERE id = ?",
            (status, task_id)
        )
        await db.commit()

async def delete_task_by_subject(subject: str, user_id: str):
    """Deletes a task completely."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM tasks WHERE subject = ? AND user_id = ?", (subject, user_id))
        await db.commit()

async def get_all_active_tasks(user_id: str):
    """Returns all active tasks."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject, next_review, stage FROM tasks WHERE user_id = ? AND is_active = 1",
            (user_id,)
        ) as cursor:
            return await cursor.fetchall()

async def get_all_finished_tasks(user_id: str):
    """Returns all finished tasks."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject, last_review_status FROM tasks WHERE user_id = ? AND is_active = 0 AND last_review_status = 'finished'",
            (user_id,)
        ) as cursor:
            return await cursor.fetchall()

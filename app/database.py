# app/database.py
import aiosqlite
import os
from datetime import datetime

DB_PATH = "tasks.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # Table for tasks with priority
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                user_id TEXT NOT NULL,
                next_review TEXT NOT NULL, 
                stage INTEGER DEFAULT 0,
                priority INTEGER DEFAULT 2, -- 1: High, 2: Medium, 3: Low
                is_active INTEGER DEFAULT 1,
                last_review_status TEXT
            )
        """)
        # Table for history log
        await db.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                subject TEXT,
                action_date TEXT,
                status TEXT,
                FOREIGN KEY(task_id) REFERENCES tasks(id)
            )
        """)
        await db.commit()

async def add_task(subject: str, user_id: str, next_review: str, priority: int = 2):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO tasks (subject, user_id, next_review, stage, priority) VALUES (?, ?, ?, ?, ?)",
            (subject, user_id, next_review, 0, priority)
        )
        await db.commit()

async def get_tasks_for_date(date_str: str, user_id: str):
    """Fetches tasks sorted by Priority (1 is highest)"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, subject, stage, priority FROM tasks WHERE next_review <= ? AND user_id = ? AND is_active = 1 ORDER BY priority ASC",
            (date_str, user_id)
        ) as cursor:
            return await cursor.fetchall()

async def log_history(task_id: int, subject: str, status: str):
    """Logs every review action with a timestamp."""
    async with aiosqlite.connect(DB_PATH) as db:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "INSERT INTO history (task_id, subject, action_date, status) VALUES (?, ?, ?, ?)",
            (task_id, subject, now, status)
        )
        await db.commit()

# ... (Keep other functions like delete_task_by_subject, get_all_active_tasks from previous version)

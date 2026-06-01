# app/database.py
import aiosqlite
from datetime import datetime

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
        await db.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                subject TEXT,
                action_date TEXT,
                status TEXT
            )
        """)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS user_stats (
                chat_id TEXT PRIMARY KEY,
                score INTEGER DEFAULT 0,
                streak INTEGER DEFAULT 0,
                last_streak_date TEXT
            )
        ''')
        
        try:
            await db.execute("CREATE TABLE IF NOT EXISTS activity_log (id INTEGER PRIMARY KEY AUTOINCREMENT)")
            await db.execute("ALTER TABLE activity_log ADD COLUMN chat_id TEXT")
            await db.execute("ALTER TABLE activity_log ADD COLUMN completion_date TEXT")
        except:
            pass
            
        await db.commit()

async def log_activity(chat_id, date_str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO activity_log (chat_id, completion_date) VALUES (?, ?)",
            (str(chat_id), date_str)
        )
        await db.commit()

async def get_activity_data(chat_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('''
            SELECT completion_date, COUNT(id) 
            FROM activity_log 
            WHERE chat_id = ? 
            GROUP BY completion_date 
            ORDER BY completion_date DESC LIMIT 7
        ''', (str(chat_id),)) as cursor:
            return await cursor.fetchall()
        
async def add_task(subject: str, user_id: str, next_review: str, priority: int = 2):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO tasks (subject, user_id, next_review, stage, priority) VALUES (?, ?, ?, ?, ?)",
            (subject, str(user_id), next_review, 0, priority)
        )
        await db.commit()

async def get_tasks_for_date(date_str, chat_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, subject, stage, priority FROM tasks WHERE next_review = ? AND user_id = ? AND is_active = 1 ORDER BY priority ASC",
            (date_str, str(chat_id))
        ) as cursor:
            return await cursor.fetchall()

async def get_task_by_subject(subject: str, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, subject, stage, next_review FROM tasks WHERE subject = ? AND user_id = ? AND is_active = 1",
            (subject, str(user_id))
        ) as cursor:
            return await cursor.fetchone()

async def update_task_after_review(task_id: int, next_review: str, stage: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET next_review = ?, stage = ?, last_review_status = ? WHERE id = ?",
            (next_review, stage, status, task_id)
        )
        await db.commit()

async def log_history(task_id: int, subject: str, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "INSERT INTO history (task_id, subject, action_date, status) VALUES (?, ?, ?, ?)",
            (task_id, subject, now, status)
        )
        await db.commit()

async def deactivate_task(task_id: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE tasks SET is_active = 0, last_review_status = ? WHERE id = ?", (status, task_id))
        await db.commit()

async def delete_task_by_subject(subject: str, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM tasks WHERE subject = ? AND user_id = ?", (subject, str(user_id)))
        await db.commit()

async def get_all_active_tasks(user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject, next_review, stage, priority FROM tasks WHERE user_id = ? AND is_active = 1 ORDER BY priority ASC",
            (str(user_id),)
        ) as cursor:
            return await cursor.fetchall()

async def get_all_finished_tasks(user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT subject, last_review_status FROM tasks WHERE user_id = ? AND is_active = 0 AND last_review_status = 'finished'",
            (str(user_id),)
        ) as cursor:
            return await cursor.fetchall()

async def get_overdue_tasks(today_str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, subject, stage FROM tasks WHERE next_review < ? AND is_active = 1",
            (today_str,)
        ) as cursor:
            return await cursor.fetchall()

async def reschedule_task_date(task_id, new_date):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE tasks SET next_review = ? WHERE id = ?",
            (new_date, task_id)
        )
        await db.commit()

async def get_user_stats(chat_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT score, streak, last_streak_date FROM user_stats WHERE chat_id = ?", (str(chat_id),)) as cursor:
            row = await cursor.fetchone()
            if row: return row
            await db.execute("INSERT INTO user_stats (chat_id, score, streak) VALUES (?, 0, 0)", (str(chat_id),))
            await db.commit()
            return (0, 0, None)

async def update_score(chat_id, points):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE user_stats SET score = score + ? WHERE chat_id = ?", (points, str(chat_id)))
        await db.commit()

async def update_streak(chat_id, today_str):
    async with aiosqlite.connect(DB_PATH) as db:
        stats = await get_user_stats(chat_id)
        score, streak, last_date = stats
        
        if last_date == today_str: return streak
        
        from app.models import add_days_jdate_str
        yesterday = add_days_jdate_str(today_str, -1)
        
        new_streak = streak + 1 if last_date == yesterday else 1
        
        await db.execute(
            "UPDATE user_stats SET streak = ?, last_streak_date = ? WHERE chat_id = ?",
            (new_streak, today_str, str(chat_id))
        )
        await db.commit()
        return new_streak

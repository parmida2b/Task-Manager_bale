# app/backup.py
import os
import sqlite3
import tempfile

from app.database import DB_PATH


def create_safe_backup_file() -> str | None:
    """Create a consistent SQLite backup via the backup API. Caller must delete the file."""
    if not os.path.exists(DB_PATH):
        return None
    fd, path = tempfile.mkstemp(suffix=".db", prefix="tasks_backup_")
    os.close(fd)
    try:
        src = sqlite3.connect(DB_PATH)
        dst = sqlite3.connect(path)
        src.backup(dst)
        dst.close()
        src.close()
        return path
    except Exception:
        if os.path.exists(path):
            os.unlink(path)
        return None

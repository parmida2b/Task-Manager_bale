# app/scheduler.py
import asyncio
import logging
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.backup import create_safe_backup_file
from app.config import settings
from app.database import get_tasks_for_date
from app.models import today_jdate_str
from app.text_utils import escape_markdown
from bot_utils import send_document, send_message

logger = logging.getLogger(__name__)


def seconds_until_daily_run() -> float:
    tz = ZoneInfo(settings.TIMEZONE)
    now = datetime.now(tz)
    target = now.replace(
        hour=settings.REMINDER_HOUR,
        minute=settings.REMINDER_MINUTE,
        second=0,
        microsecond=0,
    )
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def send_db_backup(chat_id: str, caption: str | None = None) -> bool:
    today = today_jdate_str()
    if caption is None:
        caption = f"📦 بکاپ — {today}"
    backup_path = create_safe_backup_file()
    if not backup_path:
        return False
    filename = f"tasks_backup_{today}.db"
    try:
        ok = await send_document(chat_id, backup_path, filename, caption=caption)
        return ok
    finally:
        if os.path.exists(backup_path):
            os.unlink(backup_path)


def _priority_one_names(tasks) -> list[str]:
    return [sub for _tid, sub, _stg, prio in tasks if prio == 1]


async def run_daily_jobs_for_chat(chat_id: str):
    today = today_jdate_str()
    tasks = await get_tasks_for_date(today, chat_id)

    if tasks:
        p1 = _priority_one_names(tasks)
        extra = ""
        if p1:
            names = "، ".join(escape_markdown(s) for s in p1[:5])
            extra = f"\n\n🔴 اولویت ۱: {names}"
            if len(p1) > 5:
                extra += f" و {len(p1) - 5} مورد دیگر"
        await send_message(
            chat_id,
            f"☀️ صبح بخیر!\n\n"
            f"امروز ({today})، *{len(tasks)}* مبحث برای مرور داری ✅{extra}",
        )

    sent = await send_db_backup(chat_id, caption=f"📦 بکاپ روزانه خودکار — {today}")
    if sent:
        await send_message(chat_id, "✅ بکاپ روزانه با موفقیت ارسال شد.")
        logger.info("Daily backup sent to %s (%s)", chat_id, today)
    else:
        await send_message(chat_id, "⚠️ ارسال بکاپ روزانه ناموفق بود.")
        logger.warning("Daily backup failed for %s", chat_id)


async def daily_scheduled_task(shutdown: asyncio.Event):
    logger.info(
        "Daily scheduler active (tz=%s, at %02d:%02d)",
        settings.TIMEZONE,
        settings.REMINDER_HOUR,
        settings.REMINDER_MINUTE,
    )
    while not shutdown.is_set():
        wait = seconds_until_daily_run()
        logger.info("Next daily run in %.0f seconds", wait)
        try:
            await asyncio.wait_for(shutdown.wait(), timeout=wait)
            break
        except asyncio.TimeoutError:
            pass

        if shutdown.is_set():
            break

        for chat_id in settings.allowed_chat_ids():
            try:
                await run_daily_jobs_for_chat(chat_id)
            except Exception:
                logger.exception("Daily job failed for %s", chat_id)

        await asyncio.sleep(90)

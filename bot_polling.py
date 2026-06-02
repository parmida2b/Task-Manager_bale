# bot_polling.py
import asyncio
import logging
import signal

import httpx

from app.config import settings
from app.database import (
    get_overdue_tasks,
    init_db,
    reschedule_task_date,
)
from app.handlers import handle_update
from app.logging_config import setup_logging
from app.models import add_days_jdate_str, today_jdate_str
from app.scheduler import daily_scheduled_task
from app.text_utils import escape_markdown
from bot_utils import send_message, touch_heartbeat

logger = logging.getLogger(__name__)
BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"


async def auto_reschedule_overdue():
    today = today_jdate_str()
    tomorrow = add_days_jdate_str(today, 1)

    for chat_id in settings.allowed_chat_ids():
        overdue = await get_overdue_tasks(today, chat_id)
        if not overdue:
            continue
        logger.info("Rescheduling %d overdue tasks for %s", len(overdue), chat_id)
        for task_id, subject, _stage in overdue:
            await reschedule_task_date(task_id, tomorrow, subject)
        await send_message(
            chat_id,
            f"🔄 *{len(overdue)}* مبحث معوق به فردا ({tomorrow}) منتقل شد.",
        )


async def polling_loop(client: httpx.AsyncClient, shutdown: asyncio.Event):
    offset = 0
    while not shutdown.is_set():
        try:
            url = f"{BASE_URL}/getUpdates?offset={offset}&timeout=30"
            resp = await client.get(url, timeout=40)
            data = resp.json()
            touch_heartbeat()
            if data.get("ok"):
                for update in data.get("result", []):
                    if shutdown.is_set():
                        break
                    await handle_update(update)
                    offset = update["update_id"] + 1
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.exception("Polling error: %s", e)
            await asyncio.sleep(5)


async def main():
    setup_logging(settings.LOG_LEVEL)
    await init_db()
    await auto_reschedule_overdue()

    shutdown = asyncio.Event()

    def request_shutdown():
        logger.info("Shutdown requested, finishing current work...")
        shutdown.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, request_shutdown)
        except NotImplementedError:
            pass

    scheduler = asyncio.create_task(daily_scheduled_task(shutdown))
    logger.info("Bot is live (allowed chats: %s)", ", ".join(settings.allowed_chat_ids()))

    try:
        async with httpx.AsyncClient() as client:
            await polling_loop(client, shutdown)
    finally:
        shutdown.set()
        scheduler.cancel()
        try:
            await scheduler
        except asyncio.CancelledError:
            pass
        logger.info("Bot stopped gracefully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

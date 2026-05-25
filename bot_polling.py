# bot_polling.py
import asyncio
import httpx
import json
import os
from datetime import datetime
from app.database import (
    init_db, add_task, get_tasks_for_date, 
    get_task_by_subject, update_task_after_review, deactivate_task,
    delete_task_by_subject, get_all_active_tasks, get_all_finished_tasks, log_history
)
from app.models import today_jdate_str, next_review_date, add_days_jdate_str
from app.config import settings

BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"

# Main Menu Keyboard (displayed at the bottom of the screen)
MAIN_MENU = {
    "keyboard": [
        [{"text": "📅 لیست امروز"}, {"text": "📚 لیست کلی"}],
        [{"text": "🎓 لیست اتمام یافته"}, {"text": "📦 بکاپ"}]
    ],
    "resize_keyboard": True
}

async def send_message(chat_id, text, reply_markup=None):
    """Sends messages with Markdown and optional Keyboards."""
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": chat_id, 
        "text": text, 
        "parse_mode": "Markdown",
        "reply_markup": reply_markup or MAIN_MENU # Default to main menu if nothing else provided
    }
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

def create_inline_keyboard(subject):
    """Inline buttons for each task in 'Today's List'."""
    return {
        "inline_keyboard": [[
            {"text": "✅ مرور شد", "callback_data": f"done:{subject}"},
            {"text": "⏰ تعویق", "callback_data": f"delay:{subject}"},
            {"text": "🗑 حذف", "callback_data": f"delete:{subject}"}
        ]]
    }

async def handle_callback_query(callback_query):
    """Handles clicks on 'Done', 'Postpone', and 'Delete' buttons."""
    chat_id = str(callback_query["message"]["chat"]["id"])
    data = callback_query["data"]
    
    if ":" not in data: return
    action, subject = data.split(":", 1)
    
    if action == "done":
        task = await get_task_by_subject(subject, chat_id)
        if task:
            t_id, sub, stage, _ = task
            new_date, new_stage = next_review_date(stage, today_jdate_str())
            if new_stage == -1:
                await deactivate_task(t_id, "finished")
                await log_history(t_id, sub, "finished")
                await send_message(chat_id, f"🎉 مبحث *{sub}* با موفقیت به پایان رسید!")
            else:
                await update_task_after_review(t_id, new_date, new_stage, "done")
                await log_history(t_id, sub, f"stage_{new_stage}")
                await send_message(chat_id, f"✅ مرحله {new_stage} ثبت شد.\n📅 مرور بعدی: {new_date}")
        
    elif action == "delay":
        task = await get_task_by_subject(subject, chat_id)
        if task:
            t_id, sub, stage, _ = task
            tomorrow = add_days_jdate_str(today_jdate_str(), 1)
            await update_task_after_review(t_id, tomorrow, stage, "postponed")
            await send_message(chat_id, f"⏰ مبحث *{sub}* به فردا ({tomorrow}) موکول شد.")

    elif action == "delete":
        await delete_task_by_subject(subject, chat_id)
        await send_message(chat_id, f"🗑 مبحث *{subject}* حذف شد.")

async def handle_update(update):
    """Processes text commands and button interactions."""
    if "callback_query" in update:
        await handle_callback_query(update["callback_query"])
        return

    message = update.get("message")
    if not message or "text" not in message: return
    
    chat_id = str(message["chat"]["id"])
    text = message["text"].strip()
    if chat_id != str(settings.BALE_CHAT_ID): return

    if text == "📅 لیست امروز" or text == "لیست امروز":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks:
            await send_message(chat_id, "📅 برای امروز مبحثی جهت مرور ندارید.")
        else:
            await send_message(chat_id, f"📅 *لیست مرور امروز ({today_jdate_str()}):*")
            for _, sub, stg, prio in tasks:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                btn = create_inline_keyboard(sub)
                await send_message(chat_id, f"{icon} *{sub}* (مرحله {stg})", reply_markup=btn)

    elif text.startswith("ثبت مبحث:"):
        content = text.replace("ثبت مبحث:", "").strip()
        parts = content.split("|")
        subject = parts[0].strip()
        priority = int(parts[1].strip()) if len(parts) > 1 and parts[1].strip().isdigit() else 2
        
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review, priority)
        await send_message(chat_id, f"✅ مبحث *{subject}* ثبت شد.\n📅 اولین مرور: {first_review}")

    elif text == "📚 لیست کلی" or text == "لیست کلی":
        active = await get_all_active_tasks(chat_id)
        if not active: await send_message(chat_id, "📭 لیست شما فعلاً خالی است.")
        else:
            msg = "📚 *تمام مباحث فعال:*\n"
            for sub, nxt, stg, prio in active:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                msg += f"\n{icon} {sub} | مرحله: {stg} | بعدی: {nxt}"
            await send_message(chat_id, msg)

    elif text == "🎓 لیست اتمام یافته" or text == "لیست اتمام یافته":
        finished = await get_all_finished_tasks(chat_id)
        if not finished: await send_message(chat_id, "⏳ هنوز مبحثی را به اتمام نرسانده‌اید.")
        else:
            msg = "🎓 *مباحث اتمام یافته:*\n" + "\n".join([f"✅ {s[0]}" for s in finished])
            await send_message(chat_id, msg)

    elif text == "📦 بکاپ" or text == "بکاپ":
        if os.path.exists("tasks.db"):
            url = f"{BASE_URL}/sendDocument"
            async with httpx.AsyncClient() as client:
                with open("tasks.db", "rb") as f:
                    await client.post(url, data={"chat_id": chat_id}, files={"document": f})
            await send_message(chat_id, "📦 فایل دیتابیس با موفقیت ارسال شد.")

    else:
        # Improved Persian Help Message to avoid layout issues in Bale
        help_text = (
            "🤖 *راهنمای مدیریت تسک‌ها*\n\n"
            "🔹 *ثبت مبحث جدید:*\n"
            "`ثبت مبحث: نام | اولویت`\n"
            "_(اولویت ۱: مهم، ۲: معمولی، ۳: کم‌اهمیت)_\n\n"
            "🔹 *سایر دستورات:*\n"
            "از دکمه‌های زیر برای دسترسی سریع استفاده کنید."
        )
        await send_message(chat_id, help_text, reply_markup=MAIN_MENU)

async def main():
    await init_db()
    offset = 0
    print("🚀 Agent is online with Menu & Buttons...")
    async with httpx.AsyncClient() as client:
        while True:
            try:
                url = f"{BASE_URL}/getUpdates?offset={offset}&timeout=30"
                resp = await client.get(url, timeout=40)
                data = resp.json()
                if data.get("ok"):
                    for update in data.get("result", []):
                        await handle_update(update)
                        offset = update["update_id"] + 1
            except:
                await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())

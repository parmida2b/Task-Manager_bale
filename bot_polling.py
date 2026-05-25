# bot_polling.py
import asyncio
import httpx
import difflib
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

async def send_message(chat_id, text):
    url = f"{BASE_URL}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

async def send_backup(chat_id):
    if not os.path.exists("tasks.db"): return
    url = f"{BASE_URL}/sendDocument"
    async with httpx.AsyncClient() as client:
        with open("tasks.db", "rb") as f:
            await client.post(url, data={"chat_id": chat_id}, files={"document": f})

async def get_suggestions(chat_id, user_input):
    tasks = await get_all_active_tasks(chat_id)
    subjects = [t[0] for t in tasks]
    return difflib.get_close_matches(user_input, subjects, n=3, cutoff=0.5)

async def daily_reminder_task():
    while True:
        now = datetime.now()
        if now.hour == 8 and now.minute == 0:
            tasks = await get_tasks_for_date(today_jdate_str(), str(settings.BALE_CHAT_ID))
            if tasks:
                await send_message(settings.BALE_CHAT_ID, f"☀️ *یادآور روزانه*\nشما امروز {len(tasks)} مبحث برای مرور دارید.")
        await asyncio.sleep(60)

async def handle_update(update):
    message = update.get("message")
    if not message or "text" not in message: return
    chat_id = str(message["chat"]["id"])
    text = message["text"].strip()
    if chat_id != str(settings.BALE_CHAT_ID): return

    # --- Commands ---
    if text.startswith("ثبت مبحث:"):
        content = text.replace("ثبت مبحث:", "").strip()
        parts = content.split("|")
        subject = parts[0].strip()
        priority = int(parts[1].strip()) if len(parts) > 1 and parts[1].strip().isdigit() else 2
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review, priority)
        await send_message(chat_id, f"✅ مبحث «{subject}» با اولویت {priority} ثبت شد.\n📅 اولین مرور: {first_review}")

    elif text.startswith("مرور شد:"):
        sub_input = text.replace("مرور شد:", "").strip()
        task = await get_task_by_subject(sub_input, chat_id)
        if not task:
            sugg = await get_suggestions(chat_id, sub_input)
            msg = "❌ پیدا نشد."
            if sugg: msg += "\nشاید منظورتان این باشد:\n" + "\n".join([f"`مرور شد: {s}`" for s in sugg])
            await send_message(chat_id, msg)
        else:
            t_id, sub, stage, _ = task
            new_date, new_stage = next_review_date(stage, today_jdate_str())
            if new_stage == -1:
                await deactivate_task(t_id, "finished")
                await log_history(t_id, sub, "finished")
                await send_message(chat_id, f"🎉 چرخه مرور «{sub}» کامل شد!")
            else:
                await update_task_after_review(t_id, new_date, new_stage, "done")
                await log_history(t_id, sub, f"done_stage_{new_stage}")
                await send_message(chat_id, f"✅ مرحله {new_stage} ثبت شد. بعدی: {new_date}")

    elif text.startswith("تعویق:"):
        sub_input = text.replace("تعویق:", "").strip()
        task = await get_task_by_subject(sub_input, chat_id)
        if task:
            t_id, sub, stage, _ = task
            tomorrow = add_days_jdate_str(today_jdate_str(), 1)
            await update_task_after_review(t_id, tomorrow, stage, "postponed")
            await log_history(t_id, sub, "postponed")
            await send_message(chat_id, f"⏰ «{sub}» به فردا ({tomorrow}) موکول شد.")

    elif text == "لیست امروز":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks: await send_message(chat_id, "📅 مرور امروز خالی است.")
        else:
            msg = f"📅 *مرور امروز ({today_jdate_str()}):*\n"
            for _, sub, stg, prio in tasks:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                msg += f"\n{icon} *{sub}* (مرحله {stg})\n`مرور شد: {sub}`\n"
            await send_message(chat_id, msg)

    elif text == "لیست کلی":
        active = await get_all_active_tasks(chat_id)
        if not active: await send_message(chat_id, "📭 لیستی وجود ندارد.")
        else:
            msg = "📚 *تمام مباحث فعال:*\n"
            for sub, nxt, stg, prio in active:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                msg += f"\n{icon} {sub} | مرحله: {stg} | بعدی: {nxt}"
            await send_message(chat_id, msg)

    elif text == "لیست اتمام یافته":
        finished = await get_all_finished_tasks(chat_id)
        if not finished: await send_message(chat_id, "⏳ هنوز مبحثی تمام نشده.")
        else:
            msg = "🎓 *مباحث اتمام یافته:*\n" + "\n".join([f"✅ {s[0]}" for s in finished])
            await send_message(chat_id, msg)

    elif text == "بکاپ":
        await send_backup(chat_id)
        await send_message(chat_id, "📦 دیتابیس ارسال شد.")

    elif text.startswith("حذف مبحث:"):
        sub = text.replace("حذف مبحث:", "").strip()
        await delete_task_by_subject(sub, chat_id)
        await send_message(chat_id, f"🗑 مبحث «{sub}» حذف شد.")

    else:
        help_text = (
            "🤖 *راهنمای دستورات:*\n\n"
            "• `ثبت مبحث: نام | ۱` (۱:مهم، ۲:معمولی، ۳:کم‌اهمیت)\n"
            "• `مرور شد: نام`\n"
            "• `تعویق: نام`\n"
            "• `لیست امروز`\n"
            "• `لیست کلی`\n"
            "• `لیست اتمام یافته`\n"
            "• `بکاپ`\n"
            "• `حذف مبحث: نام`"
        )
        await send_message(chat_id, help_text)

async def main():
    await init_db()
    asyncio.create_task(daily_reminder_task())
    offset = 0
    print("🚀 Agent is online...")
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

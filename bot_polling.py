# bot_polling.py
import asyncio
import httpx
import os
from app.database import (
    init_db, add_task, get_tasks_for_date, 
    get_task_by_subject, update_task_after_review, deactivate_task,
    delete_task_by_subject, get_all_active_tasks, get_all_finished_tasks
)
from app.models import today_jdate_str, next_review_date, add_days_jdate_str
from app.config import settings

BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"

# State storage for user workflows
user_states = {}

# Main Menu Keyboard (displayed at the bottom)
MAIN_MENU = {
    "keyboard": [
        [{"text": "📅 لیست امروز"}, {"text": "➕ ثبت مبحث جدید"}],
        [{"text": "📚 لیست کلی"}, {"text": "⏰ تعویق سریع"}],
        [{"text": "🗑 حذف مبحث"}, {"text": "🎓 لیست اتمام یافته"}],
        [{"text": "📦 بکاپ"}]
    ],
    "resize_keyboard": True
}

async def send_message(chat_id, text, reply_markup=None):
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": chat_id, 
        "text": text, 
        "parse_mode": "Markdown",
        "reply_markup": reply_markup or MAIN_MENU
    }
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

def create_priority_keyboard(subject):
    return {
        "inline_keyboard": [[
            {"text": "🔴 فوری", "callback_data": f"setprio:1:{subject}"},
            {"text": "🟡 معمولی", "callback_data": f"setprio:2:{subject}"},
            {"text": "🟢 کم‌اهمیت", "callback_data": f"setprio:3:{subject}"}
        ]]
    }

def create_action_keyboard(subject, mode="standard"):
    if mode == "only_delay":
        return {"inline_keyboard": [[{"text": "⏰ تعویق به فردا", "callback_data": f"delay:{subject}"}]]}
    if mode == "only_delete":
        return {"inline_keyboard": [[{"text": "🗑 تایید حذف", "callback_data": f"delete:{subject}"}]]}
    
    return {
        "inline_keyboard": [[
            {"text": "✅ مرور شد", "callback_data": f"done:{subject}"},
            {"text": "⏰ تعویق", "callback_data": f"delay:{subject}"},
            {"text": "🗑 حذف", "callback_data": f"delete:{subject}"}
        ]]
    }

async def handle_callback_query(callback_query):
    chat_id = str(callback_query["message"]["chat"]["id"])
    data = callback_query["data"]
    
    if data.startswith("setprio:"):
        _, prio, subject = data.split(":", 2)
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review, int(prio))
        await send_message(chat_id, f"✅ مبحث *{subject}* با موفقیت ثبت شد.")
        return

    if ":" not in data: return
    action, subject = data.split(":", 1)
    
    if action == "done":
        task = await get_task_by_subject(subject, chat_id)
        if task:
            t_id, sub, stage, _ = task
            new_date, new_stage = next_review_date(stage, today_jdate_str())
            if new_stage == -1:
                await deactivate_task(t_id, "finished")
                await send_message(chat_id, f"🎉 تبریک! مبحث *{sub}* به طور کامل مرور شد.")
            else:
                await update_task_after_review(t_id, new_date, new_stage, "done")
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
    if "callback_query" in update:
        await handle_callback_query(update["callback_query"])
        return

    message = update.get("message")
    if not message or "text" not in message: return
    
    chat_id = str(message["chat"]["id"])
    text = message["text"].strip()
    
    # Check for Start Command
    if text == "/start":
        welcome_msg = (
            "👋 سلام! به دستیار هوشمند مرور (متد لایتنر) خوش آمدید.\n\n"
            "از دکمه‌های زیر برای مدیریت مباحث خود استفاده کنید."
        )
        await send_message(chat_id, welcome_msg, reply_markup=MAIN_MENU)
        return

    if chat_id != str(settings.BALE_CHAT_ID): return

    # State Handling
    if user_states.get(chat_id) == "waiting_for_subject_name":
        user_states[chat_id] = None
        await send_message(chat_id, f"حالا اولویت مبحث *{text}* را انتخاب کنید:", 
                           reply_markup=create_priority_keyboard(text))
        return

    # Menu Logic
    if text == "➕ ثبت مبحث جدید":
        user_states[chat_id] = "waiting_for_subject_name"
        await send_message(chat_id, "لطفاً نام مبحث جدید را وارد کنید:")

    elif text == "🗑 حذف مبحث":
        active = await get_all_active_tasks(chat_id)
        if not active:
            await send_message(chat_id, "مبحث فعالی برای حذف وجود ندارد.")
        else:
            await send_message(chat_id, "برای حذف هر مبحث روی دکمه زیر آن بزنید:")
            for sub, nxt, stg, _ in active:
                await send_message(chat_id, f"📍 {sub}", 
                                   reply_markup=create_action_keyboard(sub, mode="only_delete"))

    elif text == "📅 لیست امروز":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks:
            await send_message(chat_id, "📅 برای امروز برنامه‌ای ندارید.")
        else:
            for _, sub, stg, prio in tasks:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                await send_message(chat_id, f"{icon} *{sub}* (مرحله {stg})", 
                                   reply_markup=create_action_keyboard(sub))

    elif text == "⏰ تعویق سریع":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks:
            await send_message(chat_id, "تسک فعالی برای تعویق در لیست امروز نیست.")
        else:
            for _, sub, _, _ in tasks:
                await send_message(chat_id, f"📌 {sub}", 
                                   reply_markup=create_action_keyboard(sub, mode="only_delay"))

    elif text == "📚 لیست کلی":
        active = await get_all_active_tasks(chat_id)
        if not active: await send_message(chat_id, "لیست شما خالی است.")
        else:
            msg = "📚 *وضعیت تمام مباحث فعلی:*\n"
            for sub, nxt, stg, prio in active:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                msg += f"\n{icon} {sub} | م.{stg} | بعدی: {nxt}"
            await send_message(chat_id, msg)

    elif text == "🎓 لیست اتمام یافته":
        finished = await get_all_finished_tasks(chat_id)
        if not finished: await send_message(chat_id, "هنوز مبحثی را تمام نکرده‌اید.")
        else:
            msg = "🎓 *مباحث اتمام یافته:*\n" + "\n".join([f"✅ {s[0]}" for s in finished])
            await send_message(chat_id, msg)

    elif text == "📦 بکاپ":
        if os.path.exists("tasks.db"):
            url = f"{BASE_URL}/sendDocument"
            async with httpx.AsyncClient() as client:
                with open("tasks.db", "rb") as f:
                    await client.post(url, data={"chat_id": chat_id}, files={"document": f})
    
    else:
        # Fallback for unknown messages
        await send_message(chat_id, "لطفاً از دکمه‌های منو استفاده کنید:", reply_markup=MAIN_MENU)

async def main():
    await init_db()
    offset = 0
    print("🚀 Bot is running with /start support...")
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

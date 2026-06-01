# bot_polling.py
import asyncio
import httpx
import os
import datetime 
import jdatetime
from app.database import (
    init_db, add_task, get_tasks_for_date, 
    get_task_by_subject, update_task_after_review, deactivate_task,
    delete_task_by_subject, get_all_active_tasks, get_all_finished_tasks,
    reschedule_task_date, get_overdue_tasks,
    update_score, update_streak, get_user_stats,log_activity
)
from app.models import today_jdate_str, next_review_date, add_days_jdate_str
from app.config import settings
from charts import send_progress_chart
from bot_utils import send_message

BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"

# State storage for user workflows
user_states = {}

# Main Menu Keyboard (displayed at the bottom)
MAIN_MENU = {
    "keyboard": [
        [{"text": "📅 لیست امروز"}, {"text": "📅 لیست فردا"}], 
        [{"text": "➕ ثبت مبحث جدید"}, {"text": "⏰ تعویق سریع"}],
        [{"text": "📚 لیست کلی"}, {"text": "🎓 لیست اتمام یافته"}],
        [{"text": "🗑 حذف مبحث"},{"text": "📈 نمودار پیشرفت"}],
        [{"text": "🏆 امتیاز من"}, {"text": "📦 بکاپ"}]
    ],
    "resize_keyboard": True
}


def create_priority_keyboard(subject):
    return {
        "inline_keyboard": [[
            {"text": "🔴 الویت ۱", "callback_data": f"setprio:1:{subject}"},
            {"text": "🟡 الویت ۲", "callback_data": f"setprio:2:{subject}"},
            {"text": "🟢 الویت ۳", "callback_data": f"setprio:3:{subject}"}
        ]]
    }

        
def create_today_action_keyboard(subject):
    return {
        "inline_keyboard": [[
            {"text": "✅ مرور شد", "callback_data": f"done:{subject}"},
            {"text": "⏰ تعویق", "callback_data": f"delay:{subject}"}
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
    """Processes all interactions with Inline Buttons."""
    chat_id = str(callback_query["message"]["chat"]["id"])
    data = callback_query["data"]
    
    # 1. Handle Priority Selection (Adding Task)
    if data.startswith("setprio:"):
        _, prio, subject = data.split(":", 2)
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review, int(prio))
        await send_message(chat_id, f"✅ مبحث *{subject}* با موفقیت ثبت شد.")
        return

    if ":" not in data: return
    action, subject = data.split(":", 1)
    
    # 2. Handle 'Done' Action (Progress Leitner Stage)
    if action == "done":
            task = await get_task_by_subject(subject, chat_id)
            if task:
                t_id, sub, stage, _ = task
                today = today_jdate_str()
                new_date, new_stage = next_review_date(stage, today)

                today_str = str(jdatetime.date.today())
                await log_activity(chat_id, today_str)
                # score
                await update_score(chat_id, 10) # 10 is the score for each review
                
                if new_stage == -1:
                    await deactivate_task(t_id, "finished")
                    await send_message(chat_id, f"🎉 *{sub}* تمام شد! (+10 امتیاز)")
                else:
                    await update_task_after_review(t_id, new_date, new_stage, "done")
                    await send_message(chat_id, f"✅ مرحله {new_stage} ثبت شد. (+10 امتیاز)")
                
                remaining_tasks = await get_tasks_for_date(today, chat_id)
                if not remaining_tasks:
                    new_streak = await update_streak(chat_id, today)
                    await send_message(chat_id, f"🔥 فوق‌العاده است! تمام مرورهای امروز رو انجام دادی.\nزنجیره فعلی شما: *{new_streak} روز*")
 
    # 3. Handle 'Delay' Action (Move to Tomorrow)
    elif action == "delay":
        task = await get_task_by_subject(subject, chat_id)
        if task:
            t_id, sub, stage, _ = task
            tomorrow = add_days_jdate_str(today_jdate_str(), 1)
            await update_task_after_review(t_id, tomorrow, stage, "postponed")
            await send_message(chat_id, f"⏰ مبحث *{sub}* به فردا ({tomorrow}) موکول شد.")

    # 4. Handle 'Delete' Action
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
        score, streak, _ = await get_user_stats(chat_id)
        welcome_msg = (
            f"سلام! به دستیار لایتنر خوش آمدی.\n\n"
            f"🏆 امتیاز کل: *{score}*\n"
            f"🔥 زنجیره (Streak): *{streak} روز*\n\n"
            "از منوی زیر برای مدیریت مباحث استفاده کن:"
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
            await send_message(chat_id, "✅ برنامه‌ای برای امروز ندارید. عالیه!")
        else:
            await send_message(chat_id, "👇 لیست مباحث امروز شما:")
            for _, sub, stg, prio in tasks:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                await send_message(
                    chat_id, 
                    f"{icon} *{sub}*\nStage: {stg}", 
                    reply_markup=create_today_action_keyboard(sub)
                )
                
    elif text == "📅 لیست فردا":
        tomorrow = add_days_jdate_str(today_jdate_str(), 1)
        tasks = await get_tasks_for_date(tomorrow, chat_id)
        
        if not tasks:
            await send_message(chat_id, f"برنامه‌ای برای فردا ({tomorrow}) ندارید. استراحت کنید! 😎")
        else:
            msg = f"📅 *لیست مرور فردا ({tomorrow}):*\n"
            for _, sub, stg, prio in tasks:
                icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                msg += f"\n{icon} {sub} (مرحله {stg})"
            
            await send_message(chat_id, msg)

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

    elif text == "📈 نمودار پیشرفت":
        await send_progress_chart(chat_id)

    elif text == "🏆 امتیاز من":
        score, _, _ = await get_user_stats(chat_id)
        await send_message(chat_id, f"🏆 *امتیاز کل شما:* {score}")

    elif text == "📦 بکاپ":
        if os.path.exists("tasks.db"):
            url = f"{BASE_URL}/sendDocument"
            async with httpx.AsyncClient() as client:
                with open("tasks.db", "rb") as f:
                    await client.post(url, data={"chat_id": chat_id}, files={"document": f})
    
    else:
        # Fallback for unknown messages
        await send_message(chat_id, "لطفاً از دکمه‌های منو استفاده کنید:", reply_markup=MAIN_MENU)

async def auto_reschedule_overdue():
    """Identifies overdue tasks and moves them to tomorrow on startup."""
    today = today_jdate_str()
    tomorrow = add_days_jdate_str(today, 1)
    
    # Fetch tasks that were missed
    overdue_tasks = await get_overdue_tasks(today)
    
    if overdue_tasks:
        print(f"🔄 Found {len(overdue_tasks)} overdue tasks. Rescheduling...")
        for task_id, subject, stage in overdue_tasks:
            await reschedule_task_date(task_id, tomorrow)
        
        # Notify the user about the changes
        chat_id = settings.BALE_CHAT_ID
        notification = (
            f"🔄 *Auto-Reschedule Alert*\n\n"
            f"تعداد *{len(overdue_tasks)}* مبحث از زمان مرورشان گذشته بود.\n"
            f"همه موارد به فردا (*{tomorrow}*) منتقل شدند تا از برنامه عقب نمانید. 🚀"
        )
        await send_message(chat_id, notification)
    else:
        print("✅ No overdue tasks found.")

async def daily_reminder_task():
    """Background task that sends a notification at 08:00 AM if tasks are due."""
    print("⏰ Background Reminder task initialized...")
    while True:
        now = datetime.datetime.now()

        if now.hour == 8 and now.minute == 0:
            today = today_jdate_str()
            chat_id = settings.BALE_CHAT_ID

            tasks = await get_tasks_for_date(today, str(chat_id))

            if tasks:
                await send_message(
                    chat_id,
                    f"☀️ صبح بخیر!\n\n"
                    f"امروز ({today})، {len(tasks)} مبحث برای مرور داری ✅"
                )

            await asyncio.sleep(61)

        await asyncio.sleep(30)


async def main():
    """Initializes DB and runs everything."""
    await init_db()
    
    # 1. Run Auto-Reschedule on startup
    await auto_reschedule_overdue()
    
    offset = 0
    # 2. Start the background reminder
    asyncio.create_task(daily_reminder_task())
    
    print("🚀 Bot is live and system is synced...")
    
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
            except Exception as e:
                print(f"Polling Error: {e}")
                await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())

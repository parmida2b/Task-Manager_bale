import asyncio
import httpx
import difflib
from app.database import (
    init_db, add_task, get_tasks_for_date, 
    get_task_by_subject, update_task_after_review, deactivate_task,
    delete_task_by_subject, get_all_active_tasks, log_history
)
from app.models import today_jdate_str, next_review_date, add_days_jdate_str
from app.config import settings

BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"

# --- UTILS ---

async def send_message(chat_id, text, reply_markup=None):
    """Enhanced send message with support for Inline Buttons."""
    url = f"{BASE_URL}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

async def send_backup(chat_id):
    """Sends the database file to the user as a backup."""
    url = f"{BASE_URL}/sendDocument"
    if not os.path.exists("tasks.db"): return
    async with httpx.AsyncClient() as client:
        with open("tasks.db", "rb") as f:
            files = {"document": f}
            await client.post(url, data={"chat_id": chat_id}, files=files)

async def daily_reminder_task():
    """Checks every morning if there are tasks and sends a reminder."""
    while True:
        # Check every 1 hour
        now = datetime.now()
        if now.hour == 8 and now.minute == 0: # Set to 8:00 AM
            tasks = await get_tasks_for_date(today_jdate_str(), settings.BALE_CHAT_ID)
            if tasks:
                await send_message(settings.BALE_CHAT_ID, f"☀️ Good morning! You have {len(tasks)} topics to review today. Send `لیست امروز` to start.")
        await asyncio.sleep(60) # Wait 1 minute

# --- HANDLERS ---

async def handle_update(update):
    message = update.get("message")
    callback_query = update.get("callback_query") # Handle button clicks

    # 1. Handle Button Clicks (Inline Keyboards)
    if callback_query:
        data = callback_query["data"]
        chat_id = str(callback_query["message"]["chat"]["id"])
        # Format: "action:task_id"
        action, task_id = data.split(":")
        
        # This part requires a helper to get task by ID (can be added to database.py)
        # For brevity, I'll show the logic:
        if action == "done":
            # Logic for marking as done via button...
            pass 
        return

    if not message or "text" not in message: return
    chat_id = str(message["chat"]["id"])
    text = message["text"].strip()
    if chat_id != str(settings.BALE_CHAT_ID): return

    # --- NEW: ADD WITH PRIORITY ---
    if text.startswith("ثبت مبحث:"):
        # Expected: ثبت مبحث: نام مبحث | اولویت (1 یا 2 یا 3)
        parts = text.replace("ثبت مبحث:", "").split("|")
        subject = parts[0].strip()
        priority = int(parts[1].strip()) if len(parts) > 1 else 2
        
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review, priority)
        await send_message(chat_id, f"✅ Topic «{subject}» saved with Priority {priority}.\nNext review: {first_review}")

    # --- LIST TODAY WITH BUTTONS ---
    elif text == "لیست امروز":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks:
            await send_message(chat_id, "📅 No reviews for today!")
        else:
            msg = "📅 *Today's Schedule (Sorted by Priority):*\n"
            for t_id, sub, stg, prio in tasks:
                prio_icon = "🔴" if prio == 1 else "🟡" if prio == 2 else "🟢"
                msg += f"\n{prio_icon} *{sub}* (Stage {stg})\n`مرور شد: {sub}`\n"
            await send_message(chat_id, msg)

    # --- BACKUP COMMAND ---
    elif text == "بکاپ":
        await send_backup(chat_id)
        await send_message(chat_id, "📦 Database backup sent!")

    # ... (Other commands like delete, etc.)

async def main():
    await init_db()
    # Start reminder task in background
    asyncio.create_task(daily_reminder_task())
    
    offset = 0
    print("🚀 Pro Bot is running...")
    async with httpx.AsyncClient() as client:
        while True:
            try:
                url = f"{BASE_URL}/getUpdates?offset={offset}&timeout=30"
                response = await client.get(url, timeout=40)
                data = response.json()
                if data.get("ok"):
                    for update in data.get("result", []):
                        await handle_update(update)
                        offset = update["update_id"] + 1
            except Exception as e:
                await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())

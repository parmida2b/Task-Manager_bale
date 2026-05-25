import asyncio
import httpx
import difflib # Used for suggesting similar topic names if mistyped
from app.database import (
    init_db, add_task, get_tasks_for_date, 
    get_task_by_subject, update_task_after_review, deactivate_task,
    delete_task_by_subject, get_all_active_tasks, get_all_finished_tasks
)
from app.models import today_jdate_str, next_review_date, add_days_jdate_str
from app.config import settings

# Base URL for Bale Bot API
BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"

async def send_message(chat_id, text):
    """Sends a text message to a specific chat_id via Bale API."""
    url = f"{BASE_URL}/sendMessage"
    # Using parse_mode Markdown to support clickable/copyable text
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

async def get_suggestions(chat_id, user_input):
    """Finds similar subjects in the database to help the user with typos."""
    tasks = await get_all_active_tasks(chat_id)
    subjects = [t[0] for t in tasks]
    matches = difflib.get_close_matches(user_input, subjects, n=3, cutoff=0.5)
    return matches

async def handle_update(update):
    """Processes a single update/message received from Bale."""
    message = update.get("message")
    if not message or "text" not in message:
        return

    chat_id = str(message["chat"]["id"])
    text = message["text"].strip()
    
    # Security: Only respond to the authorized Admin (BALE_CHAT_ID)
    if chat_id != str(settings.BALE_CHAT_ID):
        print(f"Unauthorized access attempt by ID: {chat_id}")
        return

    # --- COMMAND: Register New Topic ---
    if text.startswith("ثبت مبحث:"):
        subject = text.replace("ثبت مبحث:", "", 1).strip()
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review)
        await send_message(chat_id, f"✅ Topic «{subject}» registered.\nNext review: {first_review}")

    # --- COMMAND: Mark as Done ---
    elif text.startswith("مرور شد:"):
        subject_input = text.replace("مرور شد:", "", 1).strip()
        task = await get_task_by_subject(subject_input, chat_id)
        
        if not task:
            suggestions = await get_suggestions(chat_id, subject_input)
            msg = f"❌ Topic «{subject_input}» not found."
            if suggestions:
                msg += "\nDid you mean:\n" + "\n".join([f"• `{s}`" for s in suggestions])
            await send_message(chat_id, msg)
        else:
            task_id, subject, stage, _ = task
            new_date, new_stage = next_review_date(stage, today_jdate_str())
            if new_stage == -1: # Cycle finished
                await deactivate_task(task_id, "finished")
                await send_message(chat_id, f"🎉 Cycle complete for «{subject}»!")
            else:
                await update_task_after_review(task_id, new_date, new_stage, "done")
                await send_message(chat_id, f"👌 Stage {new_stage} recorded. Next: {new_date}")

    # --- COMMAND: Postpone ---
    elif text.startswith("تعویق:"):
        subject_input = text.replace("تعویق:", "", 1).strip()
        task = await get_task_by_subject(subject_input, chat_id)
        if not task:
            await send_message(chat_id, "❌ Topic not found.")
        else:
            task_id, subject, stage, _ = task
            tomorrow = add_days_jdate_str(today_jdate_str(), 1)
            await update_task_after_review(task_id, tomorrow, stage, "postponed")
            await send_message(chat_id, f"⏰ «{subject}» postponed to {tomorrow}.")

    # --- COMMAND: Delete ---
    elif text.startswith("حذف مبحث:"):
        subject_input = text.replace("حذف مبحث:", "", 1).strip()
        await delete_task_by_subject(subject_input, chat_id)
        await send_message(chat_id, f"🗑 «{subject_input}» has been deleted from the database.")

    # --- COMMAND: List Today ---
    elif text == "لیست امروز":
        today = today_jdate_str()
        tasks = await get_tasks_for_date(today, chat_id)
        if not tasks:
            await send_message(chat_id, f"📅 No reviews for today ({today}).")
        else:
            lines = [f"📅 Today's Reviews ({today}):\n"]
            for _, sub, stg in tasks:
                lines.append(f"🔹 {sub} (Stage {stg})\n`مرور شد: {sub}`")
            await send_message(chat_id, "\n".join(lines))

    # --- COMMAND: List All Active ---
    elif text == "لیست کلی":
        active_tasks = await get_all_active_tasks(chat_id)
        if not active_tasks:
            await send_message(chat_id, "📭 No active topics.")
        else:
            report = "📚 All Active Topics:\n"
            for sub, nxt, stg in active_tasks:
                report += f"\n📖 {sub}\n   ▫️ Stage: {stg}/5\n   ▫️ Next: {nxt}\n"
            await send_message(chat_id, report)

    # --- COMMAND: List Finished ---
    elif text == "لیست اتمام یافته":
        finished = await get_all_finished_tasks(chat_id)
        if not finished:
            await send_message(chat_id, "⏳ No topics finished yet.")
        else:
            report = "🎓 Finished Topics (90-day cycle complete):\n"
            for sub, _ in finished:
                report += f"\n✅ {sub}"
            await send_message(chat_id, report)

    # --- DEFAULT: Help Message ---
    else:
        help_txt = (
            "🤖 *Study Agent Guide*\n\n"
            "• `ثبت مبحث: [Name]`\n"
            "• `مرور شد: [Name]`\n"
            "• `تعویق: [Name]`\n"
            "• `حذف مبحث: [Name]`\n"
            "• `لیست امروز`\n"
            "• `لیست کلی`\n"
            "• `لیست اتمام یافته`"
        )
        await send_message(chat_id, help_txt)

async def main():
    """Main loop for the polling bot."""
    await init_db()
    offset = 0
    print("🤖 Bot is polling for messages...")
    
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
                print(f"Connection Error: {e}")
                await asyncio.sleep(5)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped.")

import asyncio
import httpx
# Importing local modules from the 'app' package
from app.database import (
    init_db, add_task, get_tasks_for_date, 
    get_task_by_subject, update_task_after_review, deactivate_task
)
from app.models import today_jdate_str, next_review_date, add_days_jdate_str
from app.config import settings

# Base URL for Bale Bot API
BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"

async def send_message(chat_id, text):
    """Sends a text message to a specific chat_id via Bale API."""
    url = f"{BASE_URL}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

def parse_command(text: str):
    """
    Parses the incoming text message to identify the command and payload.
    Returns: (command_type, payload)
    """
    text = text.strip()
    if text.startswith("ثبت مبحث:"):
        return "new", text.replace("ثبت مبحث:", "", 1).strip()
    if text.startswith("مرور شد:"):
        return "done", text.replace("مرور شد:", "", 1).strip()
    if text.startswith("تعویق:"):
        return "postpone", text.replace("تعویق:", "", 1).strip()
    if text == "لیست امروز":
        return "list_today", None
    return "unknown", text

async def handle_update(update):
    """Processes a single update/message received from Bale."""
    message = update.get("message")
    if not message or "text" not in message:
        return

    chat_id = str(message["chat"]["id"])
    text = message["text"]
    
    # Security: Only respond to the authorized Admin (BALE_CHAT_ID)
    if chat_id != str(settings.BALE_CHAT_ID):
        print(f"Unauthorized access attempt by ID: {chat_id}")
        return

    cmd, payload = parse_command(text)

    # Command: Register a new study topic
    if cmd == "new":
        subject = payload
        today = today_jdate_str()
        # Set the first review date (usually 1 day after registration)
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review)
        await send_message(chat_id, f"✅ Topic «{subject}» registered.\nFirst review scheduled for: {first_review}")

    # Command: Mark a review as completed
    elif cmd == "done":
        subject = payload
        task = await get_task_by_subject(subject, chat_id)
        if not task:
            await send_message(chat_id, f"⛔️ Topic «{subject}» not found or not active.")
        else:
            task_id, _, stage, _ = task
            new_date, new_stage = next_review_date(stage, today_jdate_str())
            # If new_stage is -1, all 5 stages are completed
            if new_stage == -1:
                await deactivate_task(task_id, "finished")
                await send_message(chat_id, f"🎉 Spaced repetition for «{subject}» is complete!")
            else:
                await update_task_after_review(task_id, new_date, new_stage, "done")
                await send_message(chat_id, f"👌 Recorded. Next review ({new_stage}/5): {new_date}")

    # Command: Postpone a review to tomorrow
    elif cmd == "postpone":
        subject = payload
        task = await get_task_by_subject(subject, chat_id)
        if not task:
            await send_message(chat_id, "⛔️ Topic not found.")
        else:
            task_id, _, stage, _ = task
            tomorrow = add_days_jdate_str(today_jdate_str(), 1)
            await update_task_after_review(task_id, tomorrow, stage, "postponed")
            await send_message(chat_id, f"⏰ Postponed to tomorrow ({tomorrow}).")

    # Command: Get today's review list
    elif cmd == "list_today":
        today = today_jdate_str()
        tasks = await get_tasks_for_date(today, chat_id)
        if not tasks:
            await send_message(chat_id, f"📅 No reviews scheduled for today ({today}).")
        else:
            lines = [f"📅 Today's Reviews ({today}):"]
            for _, sub, stg in tasks:
                lines.append(f"• «{sub}» (Stage {stg})")
            await send_message(chat_id, "\n".join(lines))

    # Fallback: Show help message
    else:
        help_txt = (
            "Guide:\n"
            "• ثبت مبحث: [Topic Name]\n"
            "• مرور شد: [Topic Name]\n"
            "• تعویق: [Topic Name]\n"
            "• لیست امروز"
        )
        await send_message(chat_id, help_txt)

async def main():
    """Main loop for the polling bot."""
    # Initialize database tables
    await init_db()
    offset = 0
    print("🤖 Bot started in Polling mode... (Press Ctrl+C to stop)")
    
    async with httpx.AsyncClient() as client:
        while True:
            try:
                # Long polling: wait for new updates
                url = f"{BASE_URL}/getUpdates?offset={offset}&timeout=30"
                response = await client.get(url, timeout=40)
                data = response.json()

                if data.get("ok"):
                    for update in data.get("result", []):
                        await handle_update(update)
                        # Ensure we don't process the same message again
                        offset = update["update_id"] + 1
                
            except Exception as e:
                print(f"Error encountered: {e}")
                # Wait briefly before retrying in case of network issues
                await asyncio.sleep(5)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped manually.")

# app/bale_client.py
import httpx
from .config import settings

BALE_API_BASE = "https://tapi.bale.ai"


async def send_message(chat_id: str, text: str):
    url = f"{BALE_API_BASE}/bot{settings.BALE_BOT_TOKEN}/sendMessage"
    async with httpx.AsyncClient() as client:
        await client.post(url, json={"chat_id": chat_id, "text": text})


async def reply_to_update(update: dict, text: str):
    message = update.get("message") or update.get("edited_message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id") or settings.BALE_CHAT_ID
    await send_message(str(chat_id), text)

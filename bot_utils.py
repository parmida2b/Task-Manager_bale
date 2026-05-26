# bot_utils.py
import httpx
from app.config import settings

TOKEN = settings.BALE_BOT_TOKEN
BASE_URL = f"https://tapi.bale.ai/bot{TOKEN}"

async def send_message(chat_id, text, reply_markup=None):
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": chat_id, 
        "text": text, 
        "parse_mode": "Markdown"
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
        
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)

async def send_photo(chat_id, photo_buf):
    url = f"{BASE_URL}/sendPhoto" 
    data = {"chat_id": chat_id}
    files = {"photo": ("chart.png", photo_buf, "image/png")}
    async with httpx.AsyncClient() as client:
        await client.post(url, data=data, files=files)

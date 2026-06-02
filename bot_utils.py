# bot_utils.py — Bale API helpers (single module)
import logging
import os

import httpx

from app.config import settings

logger = logging.getLogger(__name__)
BASE_URL = f"https://tapi.bale.ai/bot{settings.BALE_BOT_TOKEN}"


async def send_message(chat_id, text, reply_markup=None, parse_mode: str = "Markdown"):
    url = f"{BASE_URL}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload)
        if not resp.is_success:
            logger.warning("sendMessage failed: %s %s", resp.status_code, resp.text)


async def send_photo(chat_id, photo_buf):
    url = f"{BASE_URL}/sendPhoto"
    data = {"chat_id": chat_id}
    files = {"photo": ("chart.png", photo_buf, "image/png")}
    async with httpx.AsyncClient() as client:
        await client.post(url, data=data, files=files)


async def send_document(chat_id, file_path: str, filename: str, caption: str | None = None) -> bool:
    url = f"{BASE_URL}/sendDocument"
    data = {"chat_id": chat_id}
    if caption:
        data["caption"] = caption
    try:
        async with httpx.AsyncClient() as client:
            with open(file_path, "rb") as f:
                resp = await client.post(
                    url,
                    data=data,
                    files={"document": (filename, f)},
                )
            return resp.is_success
    except Exception as e:
        logger.exception("sendDocument failed: %s", e)
        return False


async def answer_callback_query(callback_query_id: str, text: str | None = None):
    url = f"{BASE_URL}/answerCallbackQuery"
    payload = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text[:200]
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)


_SEND_METHOD = {
    "photo": "sendPhoto",
    "document": "sendDocument",
    "video": "sendVideo",
    "audio": "sendAudio",
    "voice": "sendVoice",
}

_FILE_KEY = {
    "photo": "photo",
    "document": "document",
    "video": "video",
    "audio": "audio",
    "voice": "voice",
}


async def send_file_by_id(
    chat_id: str,
    file_type: str,
    file_id: str,
    caption: str | None = None,
) -> bool:
    method = _SEND_METHOD.get(file_type, "sendDocument")
    key = _FILE_KEY.get(file_type, "document")
    url = f"{BASE_URL}/{method}"
    payload: dict = {"chat_id": chat_id, key: file_id}
    if caption:
        payload["caption"] = caption
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload)
            if not resp.is_success:
                logger.warning("%s failed: %s %s", method, resp.status_code, resp.text)
            return resp.is_success
    except Exception as e:
        logger.exception("send_file_by_id failed: %s", e)
        return False


def touch_heartbeat(path: str = "/tmp/bot_heartbeat"):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("ok")
    except OSError:
        try:
            with open("bot_heartbeat", "w", encoding="utf-8") as f:
                f.write("ok")
        except OSError as e:
            logger.debug("heartbeat write skipped: %s", e)

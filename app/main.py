# app/main.py
from fastapi import FastAPI, Request
import uvicorn
from .database import (
    init_db,
    add_task,
    get_tasks_for_date,
    get_task_by_subject,
    update_task_after_review,
    deactivate_task,
)
from .models import today_jdate_str, next_review_date
from .bale_client import send_message
from .config import settings

app = FastAPI(title="Bale Study Agent")


@app.on_event("startup")
async def on_startup():
    await init_db()


def parse_command(text: str):
    """
    خروجی: (command, payload)
    command یکی از: new, done, postpone, unknown
    payload معمولاً subject است.
    """
    text = text.strip()
    if text.startswith("ثبت مبحث:"):
        return "new", text.replace("ثبت مبحث:", "", 1).strip()
    if text.startswith("مرور شد:"):
        return "done", text.replace("مرور شد:", "", 1).strip()
    if text.startswith("تعویق:"):
        return "postpone", text.replace("تعویق:", "", 1).strip()
    return "unknown", text


@app.post("/webhook")
async def webhook(request: Request):
    update = await request.json()
    message = update.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = str(chat.get("id", settings.BALE_CHAT_ID))
    text = message.get("text", "").strip()

    if not text:
        return {"ok": True}

    cmd, payload = parse_command(text)

    if cmd == "new":
        subject = payload
        # تاریخ اولین مرور (فردا نسبت به امروز)
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        await add_task(subject, chat_id, first_review)
        await send_message(
            chat_id,
            f"✅ مبحث «{subject}» ثبت شد.\nاولین مرور در تاریخ {first_review} برنامه‌ریزی شد.",
        )

    elif cmd == "done":
        subject = payload
        task = await get_task_by_subject(subject, chat_id)
        if not task:
            await send_message(chat_id, f"⛔️ مبحثی با عنوان «{subject}» برای مرور فعال پیدا نشد.")
        else:
            task_id, _, stage, next_date = task
            new_next_date, new_stage = next_review_date(stage, today_jdate_str())
            if new_stage == -1:
                await deactivate_task(task_id, result="finished")
                await send_message(
                    chat_id, f"🎉 مرورهای مبحث «{subject}» کامل شد. از برنامه مرور خارج شد."
                )
            else:
                await update_task_after_review(task_id, new_next_date, new_stage, "done")
                await send_message(
                    chat_id,
                    f"👌 مرور «{subject}» ثبت شد.\n"
                    f"مرحله جدید: {new_stage} از {len([1,3,7,30,90])}\n"
                    f"مرور بعدی در تاریخ: {new_next_date}",
                )

    elif cmd == "postpone":
        subject = payload
        task = await get_task_by_subject(subject, chat_id)
        if not task:
            await send_message(chat_id, f"⛔️ مبحثی با عنوان «{subject}» برای تعویق پیدا نشد.")
        else:
            from .models import add_days_jdate_str
            task_id, _, stage, next_date = task
            tomorrow = add_days_jdate_str(today_jdate_str(), 1)
            await update_task_after_review(task_id, tomorrow, stage, "postponed")
            await send_message(
                chat_id,
                f"⏰ مرور مبحث «{subject}» به فردا ({tomorrow}) موکول شد.",
            )

    else:
        # پیام‌های راهنما
        help_text = (
            "دستورهای قابل استفاده:\n"
            "• ثبت مبحث: عنوان مبحث\n"
            "مثال: ثبت مبحث: ریاضی فصل ۱\n\n"
            "• مرور شد: عنوان مبحث\n"
            "مثال: مرور شد: ریاضی فصل ۱\n\n"
            "• تعویق: عنوان مبحث\n"
            "مثال: تعویق: ریاضی فصل ۱"
        )
        await send_message(chat_id, help_text)

    return {"ok": True}


# یک endpoint برای تست دستی ارسال تسک‌های امروز (فعلاً بدون scheduler واقعی)
@app.get("/send-today")
async def send_today():
    today = today_jdate_str()
    chat_id = settings.BALE_CHAT_ID
    tasks = await get_tasks_for_date(today, chat_id)
    if not tasks:
        await send_message(chat_id, f"امروز ({today}) مبحثی برای مرور برنامه‌ریزی نشده است.")
        return {"sent": False}

    lines = [f"📅 مرورهای امروز ({today}):"]
    for task_id, subject, stage in tasks:
        total_stages = 5
        lines.append(f"• «{subject}» - مرحله {stage} از {total_stages}")

    lines.append(
        "\nوقتی هر مبحث را مرور کردید، دستور زیر را برایش بفرستید:\n"
        "مرور شد: عنوان مبحث\n"
        "برای تعویق:\n"
        "تعویق: عنوان مبحث"
    )

    await send_message(chat_id, "\n".join(lines))
    return {"sent": True}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)

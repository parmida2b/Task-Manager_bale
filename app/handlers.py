# app/handlers.py
import logging

import jdatetime

from app.config import settings
from app.database import (
    add_task,
    add_task_file,
    deactivate_task,
    delete_task_by_id,
    get_all_active_tasks,
    get_all_finished_tasks,
    get_task_by_id,
    get_task_files,
    get_tasks_for_date,
    get_user_stats,
    get_weekly_summary,
    log_activity,
    log_history,
    task_exists,
    update_score,
    update_streak,
    update_task_after_review,
    update_task_priority,
    update_task_subject,
)
from app.files import extract_file_from_message
from app.keyboards import (
    MAIN_MENU,
    create_action_keyboard,
    create_change_priority_keyboard,
    create_manage_keyboard,
    create_new_priority_keyboard,
    create_today_action_keyboard,
    create_upload_pick_keyboard,
    priority_icon,
)
from app.models import add_days_jdate_str, next_review_date, points_for_review, today_jdate_str
from app.scheduler import send_db_backup
from app.text_utils import escape_markdown
from bot_utils import answer_callback_query, send_file_by_id, send_message
from charts import send_progress_chart

logger = logging.getLogger(__name__)

user_states: dict[str, dict] = {}


def _clear_state(chat_id: str):
    user_states.pop(chat_id, None)


async def _send_task_files(chat_id: str, task_id: int, subject: str) -> int:
    files = await get_task_files(task_id, chat_id)
    if not files:
        return 0
    await send_message(chat_id, f"📂 فایل‌های *{escape_markdown(subject)}* ({len(files)} فایل):")
    sent = 0
    for _fid, bale_file_id, fname, ftype, _mime, _at in files:
        caption = escape_markdown(fname)
        if await send_file_by_id(chat_id, ftype, bale_file_id, caption=caption):
            sent += 1
        else:
            await send_message(chat_id, f"⚠️ ارسال فایل *{escape_markdown(fname)}* ناموفق بود.")
    return sent


async def handle_callback_query(callback_query: dict):
    chat_id = str(callback_query["message"]["chat"]["id"])
    data = callback_query.get("data", "")
    cq_id = callback_query.get("id", "")

    if not settings.is_allowed(chat_id):
        await answer_callback_query(cq_id, "دسترسی ندارید.")
        return

    try:
        await _process_callback(chat_id, data, cq_id)
    except Exception:
        logger.exception("Callback error: %s", data)
        await answer_callback_query(cq_id, "خطا در پردازش.")


async def _process_callback(chat_id: str, data: str, cq_id: str):
    if data.startswith("newprio:"):
        prio = int(data.split(":")[1])
        state = user_states.get(chat_id) or {}
        subject = state.get("subject")
        if not subject or state.get("flow") != "new_task":
            await answer_callback_query(cq_id, "ابتدا نام مبحث را وارد کنید.")
            return
        if await task_exists(subject, chat_id):
            _clear_state(chat_id)
            await send_message(chat_id, f"مبحث *{escape_markdown(subject)}* قبلاً ثبت شده است.")
            await answer_callback_query(cq_id)
            return
        today = today_jdate_str()
        first_review, _ = next_review_date(0, today)
        task_id = await add_task(subject, chat_id, first_review, prio)
        _clear_state(chat_id)
        if task_id is None:
            await send_message(chat_id, "ثبت مبحث انجام نشد (احتمالاً تکراری است).")
        else:
            await log_history(task_id, subject, "created")
            await send_message(
                chat_id,
                f"✅ مبحث *{escape_markdown(subject)}* با موفقیت ثبت شد.",
            )
        await answer_callback_query(cq_id, "ثبت شد ✅")
        return

    if data.startswith("chprio:"):
        _, prio, tid = data.split(":")
        ok = await update_task_priority(int(tid), int(prio), chat_id)
        task = await get_task_by_id(int(tid), chat_id)
        if ok and task:
            await send_message(
                chat_id,
                f"اولویت *{escape_markdown(task[1])}* به {priority_icon(int(prio))} تغییر کرد.",
            )
        await answer_callback_query(cq_id, "اولویت به‌روز شد" if ok else "خطا")
        return

    if data.startswith("pickprio:"):
        tid = int(data.split(":")[1])
        await send_message(chat_id, "اولویت جدید را انتخاب کنید:", reply_markup=create_change_priority_keyboard(tid))
        await answer_callback_query(cq_id)
        return

    if data.startswith("rename:"):
        tid = int(data.split(":")[1])
        user_states[chat_id] = {"flow": "rename", "task_id": tid}
        await send_message(chat_id, "نام جدید مبحث را بنویسید:")
        await answer_callback_query(cq_id)
        return

    if data.startswith("upfile:"):
        tid = int(data.split(":")[1])
        task = await get_task_by_id(tid, chat_id)
        if not task:
            await answer_callback_query(cq_id, "مبحث پیدا نشد.")
            return
        user_states[chat_id] = {"flow": "upload_file", "task_id": tid, "subject": task[1]}
        await send_message(
            chat_id,
            f"📎 فایل‌های مبحث *{escape_markdown(task[1])}* را بفرستید.\n"
            "پشتیبانی: سند، عکس، ویدیو، صدا.\n"
            "برای پایان: *✅ پایان آپلود*",
        )
        await answer_callback_query(cq_id, "آماده دریافت فایل")
        return

    if data.startswith("files:"):
        tid = int(data.split(":")[1])
        task = await get_task_by_id(tid, chat_id)
        if not task:
            await answer_callback_query(cq_id, "مبحث پیدا نشد.")
            return
        count = await _send_task_files(chat_id, tid, task[1])
        if count == 0:
            await send_message(chat_id, f"برای *{escape_markdown(task[1])}* فایلی ثبت نشده است.")
        await answer_callback_query(cq_id, f"{count} فایل ارسال شد" if count else "فایلی نیست")
        return

    if ":" not in data:
        await answer_callback_query(cq_id)
        return

    action, tid_str = data.split(":", 1)
    try:
        task_id = int(tid_str)
    except ValueError:
        await answer_callback_query(cq_id, "دکمه نامعتبر.")
        return

    task = await get_task_by_id(task_id, chat_id)
    if not task:
        await answer_callback_query(cq_id, "مبحث پیدا نشد.")
        return

    t_id, sub, stage, _nxt, _prio = task

    if action == "done":
        today = today_jdate_str()
        new_date, new_stage = next_review_date(stage, today)
        pts = points_for_review(stage)
        today_str = str(jdatetime.date.today())
        await log_activity(chat_id, today_str)
        await update_score(chat_id, pts)

        if new_stage == -1:
            await deactivate_task(t_id, "finished", sub)
            await send_message(
                chat_id,
                f"🎉 *{escape_markdown(sub)}* تمام شد! (+{pts} امتیاز)",
            )
        else:
            await update_task_after_review(t_id, new_date, new_stage, "done")
            await log_history(t_id, sub, "done")
            await send_message(
                chat_id,
                f"✅ مرحله {new_stage} ثبت شد. (+{pts} امتیاز)",
            )

        remaining = await get_tasks_for_date(today, chat_id)
        if not remaining:
            new_streak = await update_streak(chat_id, today)
            await send_message(
                chat_id,
                f"🔥 فوق‌العاده است! تمام مرورهای امروز انجام شد.\n"
                f"زنجیره: *{new_streak}* روز",
            )
        await answer_callback_query(cq_id, f"+{pts} امتیاز")

    elif action == "delay":
        tomorrow = add_days_jdate_str(today_jdate_str(), 1)
        await update_task_after_review(t_id, tomorrow, stage, "postponed")
        await log_history(t_id, sub, "postponed")
        await send_message(
            chat_id,
            f"⏰ *{escape_markdown(sub)}* به فردا ({tomorrow}) موکول شد.",
        )
        await answer_callback_query(cq_id, "به فردا موکول شد")

    elif action == "delete":
        await delete_task_by_id(task_id, chat_id)
        await log_history(task_id, sub, "deleted")
        await send_message(chat_id, f"🗑 *{escape_markdown(sub)}* حذف شد.")
        await answer_callback_query(cq_id, "حذف شد")

    else:
        await answer_callback_query(cq_id)


async def handle_update(update: dict):
    if "callback_query" in update:
        await handle_callback_query(update["callback_query"])
        return

    message = update.get("message")
    if not message:
        return

    chat_id = str(message["chat"]["id"])

    if chat_id != str(settings.BALE_CHAT_ID) and not settings.is_allowed(chat_id):
        if "text" in message and message["text"].strip() == "/start":
            pass
        else:
            return

    state = user_states.get(chat_id)

    if state and state.get("flow") == "upload_file":
        if "text" in message and message["text"].strip() == "✅ پایان آپلود":
            subject = state.get("subject", "")
            _clear_state(chat_id)
            await send_message(chat_id, f"آپلود فایل برای *{escape_markdown(subject)}* پایان یافت.")
            return
        file_info = extract_file_from_message(message)
        if file_info:
            task_id = state["task_id"]
            await add_task_file(
                task_id,
                chat_id,
                file_info["file_id"],
                file_info["file_unique_id"],
                file_info["file_name"],
                file_info["file_type"],
                file_info["mime_type"],
            )
            await send_message(
                chat_id,
                f"✅ *{escape_markdown(file_info['file_name'])}* ذخیره شد.",
            )
            return
        if "text" in message:
            await send_message(chat_id, "لطفاً فایل بفرستید یا *✅ پایان آپلود* را بزنید.")
        return

    if "text" not in message:
        return

    text = message["text"].strip()

    if text == "/start":
        score, streak, _ = await get_user_stats(chat_id)
        await send_message(
            chat_id,
            f"سلام! به دستیار لایتنر خوش آمدی.\n\n"
            f"🏆 امتیاز کل: *{score}*\n"
            f"🔥 زنجیره: *{streak}* روز\n\n"
            "از منوی زیر استفاده کن:",
            reply_markup=MAIN_MENU,
        )
        return

    if not settings.is_allowed(chat_id):
        return

    state = user_states.get(chat_id)

    if state and state.get("flow") == "new_task" and state.get("awaiting") == "subject":
        subject = text
        if await task_exists(subject, chat_id):
            await send_message(chat_id, f"مبحث *{escape_markdown(subject)}* قبلاً وجود دارد.")
            _clear_state(chat_id)
            return
        user_states[chat_id] = {"flow": "new_task", "subject": subject}
        await send_message(
            chat_id,
            f"اولویت *{escape_markdown(subject)}* را انتخاب کنید:",
            reply_markup=create_new_priority_keyboard(),
        )
        return

    if state and state.get("flow") == "rename":
        task_id = state["task_id"]
        err = await update_task_subject(task_id, text, chat_id)
        _clear_state(chat_id)
        if err == "duplicate":
            await send_message(chat_id, "این نام قبلاً برای مبحث دیگری ثبت شده است.")
        elif err == "not_found":
            await send_message(chat_id, "مبحث پیدا نشد.")
        else:
            await send_message(chat_id, f"نام به *{escape_markdown(text)}* تغییر کرد.")
        return

    await _handle_menu(chat_id, text)


async def _handle_menu(chat_id: str, text: str):
    if text == "➕ ثبت مبحث جدید":
        user_states[chat_id] = {"flow": "new_task", "awaiting": "subject"}
        await send_message(chat_id, "نام مبحث جدید را وارد کنید:")
        return

    if text == "🗑 حذف مبحث":
        active = await get_all_active_tasks(chat_id)
        if not active:
            await send_message(chat_id, "مبحث فعالی برای حذف وجود ندارد.")
            return
        await send_message(chat_id, "برای حذف، دکمه زیر هر مبحث را بزنید:")
        for tid, sub, _nxt, _stg, prio in active:
            icon = priority_icon(prio)
            await send_message(
                chat_id,
                f"{icon} {escape_markdown(sub)}",
                reply_markup=create_action_keyboard(tid, mode="only_delete"),
            )
        return

    if text == "📅 لیست امروز":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks:
            await send_message(chat_id, "✅ برنامه‌ای برای امروز ندارید.")
            return
        await send_message(chat_id, "👇 لیست مباحث امروز:")
        for tid, sub, stg, prio in tasks:
            icon = priority_icon(prio)
            await send_message(
                chat_id,
                f"{icon} *{escape_markdown(sub)}*\nStage: {stg}",
                reply_markup=create_today_action_keyboard(tid),
            )
        return

    if text == "📅 لیست فردا":
        tomorrow = add_days_jdate_str(today_jdate_str(), 1)
        tasks = await get_tasks_for_date(tomorrow, chat_id)
        if not tasks:
            await send_message(chat_id, f"برنامه‌ای برای فردا ({tomorrow}) ندارید.")
            return
        msg = f"📅 *لیست فردا ({tomorrow}):*\n"
        for _tid, sub, stg, prio in tasks:
            msg += f"\n{priority_icon(prio)} {escape_markdown(sub)} (مرحله {stg})"
        await send_message(chat_id, msg)
        return

    if text == "⏰ تعویق سریع":
        tasks = await get_tasks_for_date(today_jdate_str(), chat_id)
        if not tasks:
            await send_message(chat_id, "تسکی در لیست امروز نیست.")
            return
        for tid, sub, _stg, prio in tasks:
            await send_message(
                chat_id,
                f"{priority_icon(prio)} {escape_markdown(sub)}",
                reply_markup=create_action_keyboard(tid, mode="only_delay"),
            )
        return

    if text == "📚 لیست کلی":
        active = await get_all_active_tasks(chat_id)
        if not active:
            await send_message(chat_id, "لیست شما خالی است.")
            return
        msg = "📚 *وضعیت مباحث فعال:*\n"
        for _tid, sub, nxt, stg, prio in active:
            msg += f"\n{priority_icon(prio)} {escape_markdown(sub)} | م.{stg} | بعدی: {nxt}"
        await send_message(chat_id, msg)
        return

    if text == "🎓 لیست اتمام یافته":
        finished = await get_all_finished_tasks(chat_id)
        if not finished:
            await send_message(chat_id, "هنوز مبحثی تمام نشده.")
            return
        msg = "🎓 *اتمام‌یافته:*\n" + "\n".join(f"✅ {escape_markdown(s[0])}" for s in finished)
        await send_message(chat_id, msg)
        return

    if text == "⚙️ مدیریت مبحث":
        active = await get_all_active_tasks(chat_id)
        if not active:
            await send_message(chat_id, "مبحث فعالی نیست.")
            return
        await send_message(chat_id, "مبحث را برای ویرایش انتخاب کنید:")
        for tid, sub, nxt, stg, prio in active:
            await send_message(
                chat_id,
                f"{priority_icon(prio)} *{escape_markdown(sub)}* (م.{stg}، بعدی: {nxt})",
                reply_markup=create_manage_keyboard(tid),
            )
        return

    if text == "📎 افزودن فایل":
        active = await get_all_active_tasks(chat_id)
        if not active:
            await send_message(chat_id, "ابتدا یک مبحث ثبت کنید.")
            return
        await send_message(chat_id, "مبحث مورد نظر را برای آپلود فایل انتخاب کنید:")
        for tid, sub, _nxt, _stg, prio in active:
            await send_message(
                chat_id,
                f"{priority_icon(prio)} {escape_markdown(sub)}",
                reply_markup=create_upload_pick_keyboard(tid),
            )
        return

    if text == "📊 خلاصه هفتگی":
        s = await get_weekly_summary(chat_id)
        await send_message(
            chat_id,
            f"📊 *خلاصه ۷ روز اخیر* (از {s['since']})\n\n"
            f"✅ مرورها: *{s['reviews']}*\n"
            f"⏰ تعویق‌ها: *{s['postpones']}*\n"
            f"🎓 اتمام‌ها: *{s['completed']}*\n\n"
            f"🏆 امتیاز کل: *{s['score']}*\n"
            f"🔥 زنجیره: *{s['streak']}* روز",
        )
        return

    if text == "📈 نمودار پیشرفت":
        await send_progress_chart(chat_id)
        return

    if text == "🏆 امتیاز من":
        score, streak, _ = await get_user_stats(chat_id)
        await send_message(chat_id, f"🏆 *امتیاز کل:* {score}\n🔥 *زنجیره:* {streak} روز")
        return

    if text == "📦 بکاپ":
        if await send_db_backup(chat_id):
            await send_message(chat_id, "✅ فایل بکاپ ارسال شد.")
        else:
            await send_message(chat_id, "⚠️ ارسال بکاپ ناموفق بود.")
        return

    await send_message(chat_id, "از دکمه‌های منو استفاده کنید:", reply_markup=MAIN_MENU)

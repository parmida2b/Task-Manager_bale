# app/keyboards.py

MAIN_MENU = {
    "keyboard": [
        [{"text": "📅 لیست امروز"}, {"text": "📅 لیست فردا"}],
        [{"text": "➕ ثبت مبحث جدید"}, {"text": "⏰ تعویق سریع"}],
        [{"text": "📚 لیست کلی"}, {"text": "🎓 لیست اتمام یافته"}],
        [{"text": "⚙️ مدیریت مبحث"}, {"text": "📊 خلاصه هفتگی"}],
        [{"text": "📎 افزودن فایل"}, {"text": "🗑 حذف مبحث"}],
        [{"text": "📈 نمودار پیشرفت"}],
        [{"text": "🏆 امتیاز من"}, {"text": "📦 بکاپ"}],
    ],
    "resize_keyboard": True,
}


def priority_icon(prio: int) -> str:
    if prio == 1:
        return "🔴"
    if prio == 2:
        return "🟡"
    return "🟢"


def create_new_priority_keyboard():
    return {
        "inline_keyboard": [[
            {"text": "🔴 الویت ۱", "callback_data": "newprio:1"},
            {"text": "🟡 الویت ۲", "callback_data": "newprio:2"},
            {"text": "🟢 الویت ۳", "callback_data": "newprio:3"},
        ]]
    }


def create_change_priority_keyboard(task_id: int):
    return {
        "inline_keyboard": [[
            {"text": "🔴 ۱", "callback_data": f"chprio:1:{task_id}"},
            {"text": "🟡 ۲", "callback_data": f"chprio:2:{task_id}"},
            {"text": "🟢 ۳", "callback_data": f"chprio:3:{task_id}"},
        ]]
    }


def create_today_action_keyboard(task_id: int):
    return {
        "inline_keyboard": [
            [
                {"text": "✅ مرور شد", "callback_data": f"done:{task_id}"},
                {"text": "⏰ تعویق", "callback_data": f"delay:{task_id}"},
            ],
            [
                {"text": "📂 دریافت فایل‌ها", "callback_data": f"files:{task_id}"},
            ],
        ]
    }


def create_action_keyboard(task_id: int, mode: str = "standard"):
    if mode == "only_delay":
        return {
            "inline_keyboard": [[
                {"text": "⏰ تعویق به فردا", "callback_data": f"delay:{task_id}"},
            ]]
        }
    if mode == "only_delete":
        return {
            "inline_keyboard": [[
                {"text": "🗑 تایید حذف", "callback_data": f"delete:{task_id}"},
            ]]
        }
    return {
        "inline_keyboard": [[
            {"text": "✅ مرور شد", "callback_data": f"done:{task_id}"},
            {"text": "⏰ تعویق", "callback_data": f"delay:{task_id}"},
            {"text": "🗑 حذف", "callback_data": f"delete:{task_id}"},
        ]]
    }


def create_manage_keyboard(task_id: int):
    return {
        "inline_keyboard": [
            [
                {"text": "✏️ تغییر نام", "callback_data": f"rename:{task_id}"},
                {"text": "🎯 تغییر اولویت", "callback_data": f"pickprio:{task_id}"},
            ],
            [
                {"text": "📎 افزودن فایل", "callback_data": f"upfile:{task_id}"},
            ],
        ]
    }


def create_upload_pick_keyboard(task_id: int):
    return {
        "inline_keyboard": [[
            {"text": "📎 انتخاب برای آپلود", "callback_data": f"upfile:{task_id}"},
        ]]
    }


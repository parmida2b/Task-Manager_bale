import matplotlib.pyplot as plt
import io
from app.database import get_activity_data 
from bot_utils import send_photo, send_message 

async def send_progress_chart(chat_id):
    data = await get_activity_data(chat_id)
    if not data:
        await send_message(chat_id, "هنوز داده‌ای برای نمایش نمودار وجود ندارد.")
        return

    data.reverse()
    dates = [row[0][-5:] for row in data] 
    counts = [row[1] for row in data]

    plt.figure(figsize=(8, 5))
    plt.plot(dates, counts, marker='o', color='skyblue', linewidth=2, markersize=8)
    plt.fill_between(dates, counts, color='skyblue', alpha=0.3)
    plt.title("Progress Over Last 7 Days", fontsize=14)
    plt.xlabel("Date", fontsize=12)
    plt.ylabel("Completed Tasks", fontsize=12)
    plt.grid(axis='y', linestyle='--', alpha=0.7)

    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close()

    await send_photo(chat_id, buf)

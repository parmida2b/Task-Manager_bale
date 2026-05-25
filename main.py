import jdatetime
import sqlite3
import requests

# the Bale information
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"  # bale's token
CHAT_ID = "YOUR_CHANNEL_OR_USER_ID" # channel or user id

def send_to_bale(subject):
    url = f"https://tapi.bale.ai/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": f"🔔 زمان مرور مبحث: {subject}\nآیا این مبحث را مرور کردید؟"
    }
    requests.post(url, json=payload)

def check_tasks():
    today = jdatetime.date.today().strftime('%Y-%m-%d')
    conn = sqlite3.connect('tasks.db')
    cursor = conn.cursor()
    
    # the tasks should be review for today
    cursor.execute("SELECT id, subject, stage FROM tasks WHERE next_review_date = ?", (today,))
    tasks = cursor.fetchall()
    
    intervals = [1, 3, 7, 30, 90] # periods
    
    for task in tasks:
        task_id, subject, stage = task
        send_to_bale(subject)
        
        # computing the next steps
        if stage < len(intervals):
            next_stage = stage + 1
            next_date = jdatetime.date.today() + jdatetime.timedelta(days=intervals[stage])
            cursor.execute("UPDATE tasks SET next_review_date = ?, stage = ? WHERE id = ?", 
                           (next_date.strftime('%Y-%m-%d'), next_stage, task_id))
        else:
            # the tasks have done
            cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            
    conn.commit()
    conn.close()

if __name__ == "__main__":
    check_tasks()

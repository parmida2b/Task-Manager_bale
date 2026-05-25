import requests
from app.config import settings

BOT_TOKEN = settings.BALE_BOT_TOKEN 

APP_URL = "https://your-app-name.liara.run" 

def set_webhook():
    webhook_url = f"{APP_URL}/webhook"
    url = f"https://tapi.bale.ai/bot{BOT_TOKEN}/setWebhook"
    
    response = requests.post(url, data={"url": webhook_url})
    
    print(f"ارسال درخواست به: {url}")
    print("پاسخ بله:", response.json())

if __name__ == "__main__":
    set_webhook()

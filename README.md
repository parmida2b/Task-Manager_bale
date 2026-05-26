
# 🚀 Leitner Task Manager Bot (Bale)




An intelligent time-management and spaced-repetition assistant based on the **Leitner System**, specifically optimized for the **Bale Messenger** platform.




## 📜 Developer's Note (Project Context)




This project was developed during times of war and under severe internet restrictions. To overcome international connectivity issues and limitations imposed by the "National Intranet," the bot utilizes the **Long Polling** method instead of Webhooks. This ensures stable and reliable operation, even when connectivity is unstable or external webhooks are blocked.




## ✨ Key Features

- **Automated Leitner System:** Manages review schedules across multiple stages (Stage 1 to Completion).
- **Gamification:** Integrated scoring system and daily "Streaks" to keep users motivated.
- **Visual Analytics:** Generates 7-day activity progress charts using Matplotlib.
- **Smart Reminders:** Automatically sends a daily task summary at 8:00 AM.
- **Auto-Rescheduling:** Overdue tasks are automatically moved to the next day if missed.
- **Flexibility:** Supports postponing tasks, priority management, and task deletion.
- **Data Portability:** Command to receive a direct backup of the SQLite database within the chat.

## 🐳 Docker Deployment (Recommended)

To run the bot in an isolated environment without worrying about dependencies:

### 1. Build and Run
$ docker-compose up -d --build

### 2. Management Commands
- View Logs: docker logs -f leitner_bot
- Stop Bot: docker-compose stop
- Restart: docker-compose restart

> Note: The database (tasks.db) is persisted outside the container using volumes, ensuring your data remains safe.



## 🛠 Prerequisites


- Python 3.10+



## 🚀 Getting Started




### 1. Obtain Token and Chat ID




1. **Bot Token:**




    - Open **BotFather** (`بازوی‌ساز`) in Bale Messenger.




    - Create a new bot and copy the provided API Token.




2. **Chat ID:**




    - You need your unique numerical Chat ID so that the bot responds only to you.




    - Use the `@userinfobot` in Bale to get your ID, or check the console logs once you send your first message to your bot.




### 2. Configuration




Edit the `.env` file and enter your credentials:




```python




BALE_BOT_TOKEN = "YOUR_BALE_BOT_TOKEN_HERE"




BALE_CHAT_ID = "YOUR_NUMERIC_CHAT_ID_HERE"




```




### 3. Installation & Execution




```bash




# Create a virtual environment




python -m venv venv




source venv/bin/activate  # On Windows: venv\Scripts\activate




# Install dependencies




pip install -r requirements.txt




# Run the bot




python bot_polling.py




```




## 📊 Project Structure




- `bot_polling.py`: The core engine handling message processing and the Polling loop.




- `app/database.py`: Asynchronous SQLite database management.




- `app/models.py`: Jalali (Persian) date logic and Leitner algorithm implementation.




- `charts.py`: Generates visual activity reports.




- `bot_utils.py`: Helper functions for Bale API communication (Message/Photo/Document).


## 📸 Screenshots


| Tomorrow List | Total List | Delete a Task |
| :---: | :---: | :---: |
| ![Bot Demo 1](screenshots/bot_demo/demo_7.png) | ![Bot Demo 2](screenshots/bot_demo/demo_9.png) | ![Bot Demo 3](screenshots/bot_demo/demo_8.png) |

## 🛡 License




This project is released under the MIT License. Feel free to use and modify it for personal or educational purposes.




---
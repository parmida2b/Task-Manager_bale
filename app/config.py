# app/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    BALE_BOT_TOKEN: str
    BALE_CHAT_ID: str   #  channel or user id
    TIMEZONE: str = "Asia/Tehran"

    class Config:
        env_file = ".env"


settings = Settings()

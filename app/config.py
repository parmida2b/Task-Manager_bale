# app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BALE_BOT_TOKEN: str
    BALE_CHAT_ID: str
    BALE_ALLOWED_CHAT_IDS: str = ""
    TIMEZONE: str = "Asia/Tehran"
    REMINDER_HOUR: int = 8
    REMINDER_MINUTE: int = 0
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def allowed_chat_ids(self) -> set[str]:
        if self.BALE_ALLOWED_CHAT_IDS.strip():
            ids = {x.strip() for x in self.BALE_ALLOWED_CHAT_IDS.split(",") if x.strip()}
            ids.add(str(self.BALE_CHAT_ID))
            return ids
        return {str(self.BALE_CHAT_ID)}

    def is_allowed(self, chat_id: str) -> bool:
        return str(chat_id) in self.allowed_chat_ids()


settings = Settings()

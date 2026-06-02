# app/text_utils.py
"""Escape dynamic text for Bale/Telegram Markdown parse mode."""


def escape_markdown(text: str) -> str:
    for char in ("\\", "*", "_", "`", "["):
        text = text.replace(char, f"\\{char}")
    return text

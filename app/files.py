# app/files.py
"""Extract and resend Bale/Telegram file attachments by file_id."""


def extract_file_from_message(message: dict) -> dict | None:
    """Return file metadata from an incoming message, or None."""
    if "document" in message:
        doc = message["document"]
        return {
            "file_id": doc["file_id"],
            "file_unique_id": doc.get("file_unique_id", ""),
            "file_name": doc.get("file_name", "document"),
            "mime_type": doc.get("mime_type", "application/octet-stream"),
            "file_type": "document",
        }
    if "photo" in message:
        photo = message["photo"][-1]
        return {
            "file_id": photo["file_id"],
            "file_unique_id": photo.get("file_unique_id", ""),
            "file_name": "photo.jpg",
            "mime_type": "image/jpeg",
            "file_type": "photo",
        }
    if "video" in message:
        vid = message["video"]
        return {
            "file_id": vid["file_id"],
            "file_unique_id": vid.get("file_unique_id", ""),
            "file_name": vid.get("file_name", "video.mp4"),
            "mime_type": vid.get("mime_type", "video/mp4"),
            "file_type": "video",
        }
    if "audio" in message:
        aud = message["audio"]
        return {
            "file_id": aud["file_id"],
            "file_unique_id": aud.get("file_unique_id", ""),
            "file_name": aud.get("file_name", "audio.mp3"),
            "mime_type": aud.get("mime_type", "audio/mpeg"),
            "file_type": "audio",
        }
    if "voice" in message:
        voice = message["voice"]
        return {
            "file_id": voice["file_id"],
            "file_unique_id": voice.get("file_unique_id", ""),
            "file_name": "voice.ogg",
            "mime_type": voice.get("mime_type", "audio/ogg"),
            "file_type": "voice",
        }
    return None

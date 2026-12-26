# Centralized Telegram inline-button styling. Requires pyTelegramBotAPI with Bot API 9.4 support.
from telebot.types import InlineKeyboardButton as _TelegramInlineKeyboardButton


def InlineKeyboardButton(*args, **kwargs):
    """Create every inline button with a supported color unless explicitly styled."""
    if "style" not in kwargs or not kwargs.get("style"):
        text = str(kwargs.get("text", args[0] if args else "")).lower()
        callback = str(kwargs.get("callback_data", "")).lower()
        label = f"{text} {callback}"

        danger_words = (
            "delete", "remove", "cancel", "reject", "restrict",
            "ban", "danger", "🗑", "🚫", "❌",
        )
        success_words = (
            "verify", "verified", "confirm", "approve", "unrestrict",
            "add", "join", "success", "✅", "🟢",
        )

        if any(word in label for word in danger_words):
            kwargs["style"] = "danger"
        elif any(word in label for word in success_words):
            kwargs["style"] = "success"
        else:
            kwargs["style"] = "primary"

    return _TelegramInlineKeyboardButton(*args, **kwargs)

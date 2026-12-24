# ==========================================
# FORCE JOIN MANAGER BOT
# MAIN FILE
# ==========================================

import logging
import telebot
import sys

from configuration import (
    BOT_TOKEN,
    BOT_NAME,
    LOG_LEVEL
)

from database.database import init_database


# ==========================================
# LOGGING
# ==========================================

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# ==========================================
# BOT INITIALIZATION
# ==========================================

if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN":
    logger.error("Bot token is missing!")
    sys.exit(1)

bot = telebot.TeleBot(
    BOT_TOKEN,
    parse_mode="HTML",
    threaded=True
)


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

try:
    init_database()
    logger.info("Database initialized successfully!")

except Exception as error:
    logger.exception("Database initialization failed: %s", error)
    sys.exit(1)


# ==========================================
# BOT INFORMATION
# ==========================================

@bot.message_handler(commands=["ping"])
def ping_command(message):

    bot.reply_to(
        message,
        "🟢 <b>Bot is Online!</b>\n\n"
        f"🤖 {BOT_NAME}"
    )


# ==========================================
# STARTUP
# ==========================================

def main():

    logger.info("%s is starting...", BOT_NAME)

    try:

        bot.remove_webhook()

        bot.infinity_polling(
            skip_pending=True,
            timeout=30,
            long_polling_timeout=30
        )

    except KeyboardInterrupt:

        logger.info("Bot stopped manually.")

    except Exception as error:

        logger.exception("Bot stopped due to error: %s", error)


# ==========================================
# RUN BOT
# ==========================================

if __name__ == "__main__":
    main()

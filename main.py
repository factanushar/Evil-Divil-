# ==========================================
# FORCE JOIN MANAGER BOT
# MAIN FILE
# ==========================================

import logging
import sys
import telebot

from configuration import (
    BOT_TOKEN,
    BOT_NAME,
    LOG_LEVEL
)

from database.database import init_database
from handlers.admin import register_admin_handlers
from handlers.groups import register_group_handlers


# ------------------------------------------
# LOGGING
# ------------------------------------------

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# ------------------------------------------
# BOT INITIALIZATION
# ------------------------------------------

bot = telebot.TeleBot(
    BOT_TOKEN,
    parse_mode="HTML",
    threaded=True
)


# ------------------------------------------
# DATABASE INITIALIZATION
# ------------------------------------------

try:
    init_database()
    logger.info("Database initialized successfully.")

except Exception as error:
    logger.exception("Database initialization failed: %s", error)
    sys.exit(1)


# ------------------------------------------
# HANDLERS REGISTRATION
# ------------------------------------------

register_admin_handlers(bot)
register_group_handlers(bot)


# ------------------------------------------
# START COMMAND
# ------------------------------------------

@bot.message_handler(commands=["start"])
def start_command(message):

    bot.send_message(
        message.chat.id,
        f"👋 Welcome to <b>{BOT_NAME}</b>!\n\n"
        "Bot is running successfully."
    )


# ------------------------------------------
# PING COMMAND
# ------------------------------------------

@bot.message_handler(commands=["ping"])
def ping_command(message):

    bot.reply_to(
        message,
        "🟢 Bot is Online!"
    )


# ------------------------------------------
# BOT RUNNER
# ------------------------------------------

if __name__ == "__main__":

    try:
        bot.remove_webhook()

        logger.info("%s started successfully.", BOT_NAME)

        bot.infinity_polling(
            skip_pending=True,
            timeout=30,
            long_polling_timeout=30
        )

    except KeyboardInterrupt:
        logger.info("Bot stopped manually.")

    except Exception as error:
        logger.exception("Bot stopped due to an error: %s", error)

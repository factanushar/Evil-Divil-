import logging
import sys
import telebot

from configuration import BOT_TOKEN, BOT_NAME, LOG_LEVEL

from database.database import init_database

# Admin handlers
from handlers.admin import register_admin_handlers
from handlers.backup import register_backup_handlers
from handlers.recovery import register_recovery_handlers
from handlers.broadcast import register_broadcast_handlers

# Group management handlers
from handlers.groups import register_group_handlers
from handlers.channels import register_channel_handlers
from handlers.required_groups import register_required_group_handlers
from handlers.source_groups import register_source_group_handlers

# User management handlers
from handlers.user_management import register_user_management_handlers
from handlers.restricted_users import register_restricted_user_handlers
from handlers.statistics import register_statistics_handlers

# Backup scheduler
from services.backup_scheduler import start_backup_scheduler, stop_backup_scheduler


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
    logger.info("Database initialized successfully.")

except Exception as error:
    logger.exception("Database initialization failed: %s", error)
    sys.exit(1)


# ==========================================
# REGISTER ALL HANDLERS
# ==========================================

register_admin_handlers(bot)

register_group_handlers(bot)
register_channel_handlers(bot)
register_required_group_handlers(bot)
register_source_group_handlers(bot)

register_user_management_handlers(bot)
register_restricted_user_handlers(bot)
register_statistics_handlers(bot)

register_backup_handlers(bot)
register_recovery_handlers(bot)
register_broadcast_handlers(bot)


# ==========================================
# START COMMAND
# ==========================================

@bot.message_handler(commands=["start"])
def start_command(message):

    bot.send_message(
        message.chat.id,
        f"👋 Welcome to <b>{BOT_NAME}</b>!\n\n"
        "Your membership verification assistant is ready.\n\n"
        "Use the buttons provided in your target group "
        "to complete membership verification."
    )


# ==========================================
# PING COMMAND
# ==========================================

@bot.message_handler(commands=["ping"])
def ping_command(message):

    bot.reply_to(
        message,
        "🟢 Bot is Online!"
    )


# ==========================================
# BOT START
# ==========================================

if __name__ == "__main__":

    try:
        bot.remove_webhook()

        start_backup_scheduler()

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

    finally:
        stop_backup_scheduler()

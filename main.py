# ==========================================
# FORCE JOIN MANAGER
# MAIN BOT FILE
# ==========================================

import logging
import sys
import telebot

from configuration import BOT_TOKEN, BOT_NAME, LOG_LEVEL

from database.database import init_database, save_user

# Recovery service
from services.recovery_service import apply_pending_restore

# Admin handlers
from handlers.admin import register_admin_handlers
from handlers.backup import register_backup_handlers
from handlers.recovery import register_recovery_handlers
from handlers.broadcast import register_broadcast_handlers

# Target and Source management
from handlers.groups import register_group_handlers
from handlers.source_groups import register_source_group_handlers
from handlers.verification import register_verification_handlers, send_verification_message

# User management
from handlers.user_management import register_user_management_handlers
from handlers.restricted_users import register_restricted_user_handlers
from handlers.statistics import register_statistics_handlers

# Backup scheduler
from services.backup_scheduler import (
    start_backup_scheduler,
    stop_backup_scheduler
)


# ==========================================
# LOGGING
# ==========================================

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# ==========================================
# BOT TOKEN CHECK
# ==========================================

if not BOT_TOKEN or not BOT_TOKEN.strip():
    logger.error("BOT_TOKEN is missing in configuration.py")
    sys.exit(1)


# ==========================================
# APPLY PENDING DATABASE RESTORE
# ==========================================

try:
    restored = apply_pending_restore()

    if restored:
        logger.info(
            "Pending database restore applied successfully."
        )
    else:
        logger.info(
            "No pending database restore found."
        )

except Exception as error:
    logger.exception(
        "Pending database restore failed: %s",
        error
    )
    sys.exit(1)


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

try:
    init_database()

    logger.info(
        "Database initialized successfully."
    )

except Exception as error:
    logger.exception(
        "Database initialization failed: %s",
        error
    )
    sys.exit(1)


# ==========================================
# BOT INITIALIZATION
# ==========================================

bot = telebot.TeleBot(
    BOT_TOKEN.strip(),
    parse_mode="HTML",
    threaded=True
)


# ==========================================
# START COMMAND
# ==========================================

@bot.message_handler(commands=["start"])
def start_command(message):

    try:

        user = message.from_user

        if not user:
            return

        save_user(
            user_id=user.id,
            first_name=user.first_name,
            username=user.username,
            is_bot=user.is_bot,
            private_chat_started=(
                message.chat.type == "private"
            )
        )

        logger.info(
            "User saved: %s | Private: %s",
            user.id,
            message.chat.type == "private"
        )

        if message.chat.type == "private" and len(message.text.split()) > 1 and message.text.split(maxsplit=1)[1].startswith("verify_"):
            send_verification_message(bot, message.chat.id, user.id)
        else:
            bot.send_message(
                message.chat.id,
                f"👋 Welcome to <b>{BOT_NAME}</b>!\n\n"
                "Your membership verification assistant is ready.\n\n"
                "Use the verification link from your group to complete membership verification."
            )

    except Exception as error:

        logger.exception(
            "Start command error: %s",
            error
        )


# ==========================================
# PING COMMAND
# ==========================================

@bot.message_handler(commands=["ping"])
def ping_command(message):

    bot.reply_to(
        message,
        "🟢 <b>Bot is Online!</b>"
    )


# ==========================================
# REGISTER ALL HANDLERS
# ==========================================

try:

    register_admin_handlers(bot)

    # Target Groups and Target Channels
    register_group_handlers(bot)

    # Source Group Management
    register_source_group_handlers(bot)

    # Verification + Source Member Tracking
    register_verification_handlers(bot)

    # User and Restriction Management
    register_user_management_handlers(bot)
    register_restricted_user_handlers(bot)
    register_statistics_handlers(bot)

    # Backup, Recovery and Broadcast
    register_backup_handlers(bot)
    register_recovery_handlers(bot)
    register_broadcast_handlers(bot)

    logger.info(
        "All handlers registered successfully."
    )

except Exception as error:

    logger.exception(
        "Handler registration failed: %s",
        error
    )

    sys.exit(1)


# ==========================================
# BOT START
# ==========================================

if __name__ == "__main__":

    scheduler_started = False

    try:

        bot.remove_webhook()

        start_backup_scheduler()
        scheduler_started = True

        logger.info(
            "%s started successfully.",
            BOT_NAME
        )

        bot.infinity_polling(
            skip_pending=True,
            timeout=30,
            long_polling_timeout=30
        )

    except KeyboardInterrupt:

        logger.info(
            "Bot stopped manually."
        )

    except Exception as error:

        logger.exception(
            "Bot stopped due to an error: %s",
            error
        )

    finally:

        if scheduler_started:
            stop_backup_scheduler()

        logger.info(
            "Bot shutdown completed."
        )

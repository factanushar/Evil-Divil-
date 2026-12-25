# ==========================================
# FORCE JOIN MANAGER
# BACKUP HANDLERS
# ==========================================

import os
import logging

from configuration import (
    MAIN_ADMIN_IDS,
    AUTO_BACKUP_ENABLED,
    BACKUP_TIME,
    BACKUP_TIMEZONE
)

from services.backup_service import create_backup

logger = logging.getLogger(__name__)


def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


def register_backup_handlers(bot):

    # ======================================
    # MANUAL BACKUP
    # ======================================

    @bot.callback_query_handler(
        func=lambda call: call.data == "create_backup"
    )
    def generate_backup_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(
            call.id,
            "Creating database backup..."
        )

        status_message = bot.send_message(
            call.message.chat.id,
            "⏳ <b>Creating Database Backup...</b>\n\n"
            "Please wait.",
            parse_mode="HTML"
        )

        try:
            backup = create_backup(
                backup_type="manual"
            )

            file_path = backup["file_path"]

            if not os.path.exists(file_path):
                raise FileNotFoundError(
                    "Backup file was not created."
                )

            file_size = os.path.getsize(file_path)
            size_mb = file_size / (1024 * 1024)

            with open(file_path, "rb") as backup_file:
                bot.send_document(
                    chat_id=call.message.chat.id,
                    document=backup_file,
                    caption=(
                        "✅ <b>DATABASE BACKUP COMPLETED</b>\n\n"
                        f"📁 File: <code>{backup['file_name']}</code>\n"
                        f"💾 Size: <b>{size_mb:.2f} MB</b>\n"
                        "📌 Type: Manual Backup"
                    ),
                    parse_mode="HTML"
                )

            bot.edit_message_text(
                "✅ <b>Backup Created Successfully!</b>",
                status_message.chat.id,
                status_message.message_id,
                parse_mode="HTML"
            )

        except Exception:
            logger.exception("Manual backup failed.")

            bot.edit_message_text(
                "❌ <b>BACKUP FAILED</b>\n\n"
                "Database backup create nahi ho paya.\n"
                "Please check bot logs.",
                status_message.chat.id,
                status_message.message_id,
                parse_mode="HTML"
            )

    # ======================================
    # AUTOMATIC BACKUP SETTINGS
    # ======================================

    @bot.callback_query_handler(
        func=lambda call: call.data == "auto_backup_settings"
    )
    def automatic_backup_settings(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        status = (
            "🟢 ENABLED"
            if AUTO_BACKUP_ENABLED
            else "🔴 DISABLED"
        )

        text = (
            "⚙️ <b>AUTOMATIC BACKUP SETTINGS</b>\n\n"
            f"📌 Status: <b>{status}</b>\n"
            f"🕛 Backup Time: <b>{BACKUP_TIME}</b>\n"
            f"🌍 Timezone: <code>{BACKUP_TIMEZONE}</code>\n"
            "📅 Frequency: <b>Daily</b>\n\n"
            "ℹ️ Automatic backup configuration."
        )

        bot.send_message(
            call.message.chat.id,
            text,
            parse_mode="HTML"
        )

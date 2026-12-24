# ==========================================
# MANUAL DATABASE BACKUP
# ==========================================

import os
import logging

from configuration import MAIN_ADMIN_ID
from services.backup_service import create_backup


logger = logging.getLogger(__name__)


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def register_backup_handlers(bot):

    # --------------------------------------
    # GENERATE MANUAL BACKUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "generate_backup"
    )
    def generate_backup_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!"
            )
            return

        bot.answer_callback_query(
            call.id,
            "Creating database backup..."
        )

        status_message = bot.send_message(
            call.message.chat.id,
            "⏳ <b>Creating Database Backup...</b>\n\n"
            "Please wait."
        )

        backup = None

        try:
            backup = create_backup(
                backup_type="manual"
            )

            file_path = backup["file_path"]

            if not os.path.exists(file_path):
                raise FileNotFoundError(
                    "Backup file was not created."
                )

            file_size = backup["file_size"]
            size_mb = file_size / (1024 * 1024)

            with open(file_path, "rb") as backup_file:

                bot.send_document(
                    chat_id=call.from_user.id,
                    document=backup_file,
                    caption=(
                        "✅ <b>DATABASE BACKUP COMPLETED</b>\n\n"
                        f"📁 File: <code>{backup['file_name']}</code>\n"
                        f"💾 Size: <b>{size_mb:.2f} MB</b>\n"
                        "📌 Type: Manual Backup"
                    )
                )

            bot.edit_message_text(
                "✅ <b>Backup Created Successfully!</b>\n\n"
                "📩 Backup file has been sent to your private chat.",
                status_message.chat.id,
                status_message.message_id
            )

        except Exception as error:

            logger.exception("Manual backup failed.")

            bot.edit_message_text(
                "❌ <b>BACKUP FAILED</b>\n\n"
                "Database backup create नहीं हो पाया।\n"
                "Logs में error check करें।",
                status_message.chat.id,
                status_message.message_id
            )

            try:
                bot.send_message(
                    call.from_user.id,
                    "❌ Backup failed. Please try again later."
                )
            except Exception:
                pass

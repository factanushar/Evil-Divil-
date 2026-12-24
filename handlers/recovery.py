# ==========================================
# MANUAL DATABASE RECOVERY
# ==========================================

import os
import sqlite3
import logging

from html import escape
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from configuration import MAIN_ADMIN_ID, DATABASE_FILE
from services.recovery_service import restore_database

logger = logging.getLogger(__name__)


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def get_connection():
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def register_recovery_handlers(bot):

    # --------------------------------------
    # SHOW AVAILABLE BACKUPS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "restore_database"
    )
    def show_backups(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        conn = get_connection()

        try:
            backups = conn.execute("""
                SELECT id, file_name, file_path,
                       backup_type, file_size, created_at
                FROM backup_records
                WHERE status = 'success'
                ORDER BY id DESC
                LIMIT 20
            """).fetchall()

        finally:
            conn.close()

        backups = [
            backup for backup in backups
            if os.path.isfile(backup["file_path"])
        ]

        if not backups:
            bot.send_message(
                call.message.chat.id,
                "📭 कोई valid backup उपलब्ध नहीं है।"
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for backup in backups:

            size_mb = backup["file_size"] / (1024 * 1024)

            markup.add(
                InlineKeyboardButton(
                    f"📁 {backup['file_name']} ({size_mb:.2f} MB)",
                    callback_data=f"select_restore_{backup['id']}"
                )
            )

        markup.add(
            InlineKeyboardButton(
                "🔙 Admin Panel",
                callback_data="admin_home"
            )
        )

        bot.send_message(
            call.message.chat.id,
            "📂 <b>AVAILABLE DATABASE BACKUPS</b>\n\n"
            "Select the backup you want to restore:",
            reply_markup=markup
        )

    # --------------------------------------
    # SELECT BACKUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("select_restore_")
    )
    def select_backup(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        try:
            backup_id = int(
                call.data.replace("select_restore_", "", 1)
            )

            conn = get_connection()

            try:
                backup = conn.execute("""
                    SELECT id, file_name, file_path,
                           backup_type, file_size, created_at
                    FROM backup_records
                    WHERE id = ?
                    AND status = 'success'
                """, (backup_id,)).fetchone()

            finally:
                conn.close()

            if not backup or not os.path.isfile(backup["file_path"]):
                bot.send_message(
                    call.message.chat.id,
                    "❌ Selected backup is unavailable."
                )
                return

            size_mb = backup["file_size"] / (1024 * 1024)

            markup = InlineKeyboardMarkup(row_width=2)

            markup.add(
                InlineKeyboardButton(
                    "✅ Confirm Restore",
                    callback_data=f"confirm_restore_{backup_id}"
                ),
                InlineKeyboardButton(
                    "❌ Cancel",
                    callback_data="cancel_restore"
                )
            )

            bot.send_message(
                call.message.chat.id,
                "⚠️ <b>CONFIRM DATABASE RESTORE</b>\n\n"
                f"📁 File: <code>{escape(backup['file_name'])}</code>\n"
                f"💾 Size: {size_mb:.2f} MB\n"
                f"📅 Created: {escape(str(backup['created_at']))}\n\n"
                "⚠️ Current database will be replaced by this backup.\n"
                "A safety backup will be created first.\n\n"
                "<b>Are you sure?</b>",
                reply_markup=markup
            )

        except Exception as error:
            logger.exception("Backup selection failed.")

            bot.send_message(
                call.message.chat.id,
                f"❌ Error: <code>{escape(str(error)[:300])}</code>"
            )

    # --------------------------------------
    # CANCEL RESTORE
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "cancel_restore"
    )
    def cancel_restore(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(
            call.id,
            "Restore cancelled."
        )

        bot.edit_message_text(
            "❌ <b>DATABASE RESTORE CANCELLED</b>",
            call.message.chat.id,
            call.message.message_id
        )

    # --------------------------------------
    # CONFIRM RESTORE
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("confirm_restore_")
    )
    def confirm_restore(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(
            call.id,
            "Restoring database..."
        )

        status_message = bot.send_message(
            call.message.chat.id,
            "⏳ <b>DATABASE RESTORATION IN PROGRESS</b>\n\n"
            "Please do not restart the bot."
        )

        try:
            backup_id = int(
                call.data.replace("confirm_restore_", "", 1)
            )

            conn = get_connection()

            try:
                backup = conn.execute("""
                    SELECT file_path, file_name
                    FROM backup_records
                    WHERE id = ?
                    AND status = 'success'
                """, (backup_id,)).fetchone()

            finally:
                conn.close()

            if not backup or not os.path.isfile(backup["file_path"]):
                raise FileNotFoundError(
                    "Selected backup is unavailable."
                )

            result = restore_database(
                backup["file_path"]
            )

            bot.edit_message_text(
                "✅ <b>DATABASE RESTORED SUCCESSFULLY</b>\n\n"
                f"📁 Restored: <code>{escape(backup['file_name'])}</code>\n"
                f"🛡 Safety Backup: <code>{escape(result['safety_backup'])}</code>\n\n"
                "⚠️ Restart the bot process to ensure all handlers "
                "and database connections use the restored data.",
                status_message.chat.id,
                status_message.message_id
            )

            logger.info("Database recovery completed.")

        except Exception as error:

            logger.exception("Database restoration failed.")

            bot.edit_message_text(
                "❌ <b>DATABASE RESTORE FAILED</b>\n\n"
                "Please check the bot logs.\n\n"
                f"<code>{escape(str(error)[:400])}</code>",
                status_message.chat.id,
                status_message.message_id
            )

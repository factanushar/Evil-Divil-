# ==========================================
# FORCE JOIN MANAGER
# MANUAL DATABASE RECOVERY
# ==========================================

import os
import sqlite3
import logging

from html import escape

from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS, DATABASE_FILE
from services.recovery_service import restore_database

logger = logging.getLogger(__name__)


# ==========================================
# ADMIN CHECK
# ==========================================

def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    conn = sqlite3.connect(
        DATABASE_FILE,
        timeout=30
    )

    conn.row_factory = sqlite3.Row

    return conn


# ==========================================
# REGISTER RECOVERY HANDLERS
# ==========================================

def register_recovery_handlers(bot):

    # --------------------------------------
    # SHOW AVAILABLE BACKUPS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "restore_database"
    )
    def show_backups(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        try:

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
                    "📭 No valid database backup available."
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
                reply_markup=markup,
                parse_mode="HTML"
            )

        except Exception:

            logger.exception("Unable to load backups.")

            bot.send_message(
                call.message.chat.id,
                "❌ Unable to load backup list."
            )

    # --------------------------------------
    # SELECT BACKUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("select_restore_")
    )
    def select_backup(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "Access Denied!",
                show_alert=True
            )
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
                           file_size, created_at
                    FROM backup_records
                    WHERE id = ?
                    AND status = 'success'
                """, (backup_id,)).fetchone()

            finally:
                conn.close()

            if not backup:
                raise ValueError("Backup record not found.")

            if not os.path.isfile(backup["file_path"]):
                raise FileNotFoundError("Backup file unavailable.")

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
                "A safety backup will be created first.\n"
                "The selected backup will be applied on the next startup.\n\n"
                "<b>Continue?</b>",
                reply_markup=markup,
                parse_mode="HTML"
            )

        except Exception as error:

            logger.exception("Backup selection failed.")

            bot.send_message(
                call.message.chat.id,
                f"❌ Error: <code>{escape(str(error)[:300])}</code>",
                parse_mode="HTML"
            )

    # --------------------------------------
    # CANCEL RESTORE
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "cancel_restore"
    )
    def cancel_restore(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(
            call.id,
            "Restore cancelled."
        )

        bot.edit_message_text(
            "❌ <b>DATABASE RESTORE CANCELLED</b>",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="HTML"
        )

    # --------------------------------------
    # CONFIRM RESTORE
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("confirm_restore_")
    )
    def confirm_restore(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(
            call.id,
            "Preparing database restore..."
        )

        status_message = bot.send_message(
            call.message.chat.id,
            "⏳ <b>PREPARING DATABASE RESTORE</b>\n\n"
            "Please wait...",
            parse_mode="HTML"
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

            if not backup:
                raise ValueError("Backup record not found.")

            backup_path = backup["file_path"]

            if not os.path.isfile(backup_path):
                raise FileNotFoundError("Backup file unavailable.")

            result = restore_database(backup_path)

            if result.get("status") != "pending":
                raise RuntimeError(
                    "Restore was not prepared successfully."
                )

            safety_backup = escape(
                str(result.get("safety_backup", "Created"))
            )

            bot.edit_message_text(
                "✅ <b>DATABASE RESTORE PREPARED</b>\n\n"
                f"📁 Selected Backup: "
                f"<code>{escape(backup['file_name'])}</code>\n"
                f"🛡 Safety Backup: "
                f"<code>{safety_backup}</code>\n\n"
                "⚠️ <b>FINAL STEP REQUIRED</b>\n\n"
                "1. Stop the bot process completely.\n"
                "2. Start the bot again.\n"
                "3. Pending restore will be applied during startup.\n\n"
                "Do not delete the pending restore files.",
                status_message.chat.id,
                status_message.message_id,
                parse_mode="HTML"
            )

            logger.info(
                "Database restore prepared by admin %s.",
                call.from_user.id
            )

        except Exception as error:

            logger.exception("Database restoration preparation failed.")

            bot.edit_message_text(
                "❌ <b>DATABASE RESTORE PREPARATION FAILED</b>\n\n"
                "Please check bot logs.\n\n"
                f"<code>{escape(str(error)[:400])}</code>",
                status_message.chat.id,
                status_message.message_id,
                parse_mode="HTML"
            )

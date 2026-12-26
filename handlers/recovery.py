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
PENDING_UPLOADS = {}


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

    # Admin can upload a previously downloaded SQLite backup (.db/.sqlite).
    @bot.message_handler(content_types=["document"], func=lambda m: m.chat.type == "private" and is_admin(m.from_user.id))
    def receive_backup_upload(message):
        document = message.document
        filename = (document.file_name or "").strip()
        if not filename.lower().endswith((".db", ".sqlite", ".sqlite3")):
            bot.reply_to(message, "❌ Please upload a SQLite backup file (.db / .sqlite).")
            return
        if document.file_size and document.file_size > 20 * 1024 * 1024:
            bot.reply_to(message, "❌ Backup file is larger than Telegram bot download limit (20 MB).")
            return
        try:
            file_info = bot.get_file(document.file_id)
            data = bot.download_file(file_info.file_path)
            if not data:
                raise ValueError("Telegram returned an empty file.")
            upload_dir = os.path.join(os.path.dirname(os.path.abspath(DATABASE_FILE)), "uploaded_backups")
            os.makedirs(upload_dir, exist_ok=True)
            safe_name = f"upload_{message.from_user.id}_{document.file_unique_id}.db"
            upload_path = os.path.join(upload_dir, safe_name)
            with open(upload_path, "wb") as output:
                output.write(data)
            from services.recovery_service import validate_backup
            validate_backup(upload_path)
            PENDING_UPLOADS[message.from_user.id] = {"path": upload_path, "name": filename}
            markup = InlineKeyboardMarkup(row_width=2)
            markup.add(
                InlineKeyboardButton("✅ Confirm Restore", callback_data="confirm_uploaded_restore"),
                InlineKeyboardButton("❌ Cancel", callback_data="cancel_uploaded_restore")
            )
            bot.reply_to(
                message,
                "📥 <b>BACKUP FILE VALIDATED</b>\n\n"
                f"File: <code>{escape(filename)}</code>\n"
                f"Size: {len(data) / (1024 * 1024):.2f} MB\n\n"
                "Confirm to prepare restore. Your current database will be backed up first.\n"
                "After confirmation, restart the bot once to apply the uploaded database.",
                reply_markup=markup, parse_mode="HTML"
            )
        except Exception as error:
            logger.exception("Uploaded backup validation failed")
            bot.reply_to(message, f"❌ Backup rejected: {escape(str(error)[:300])}", parse_mode="HTML")

    @bot.callback_query_handler(func=lambda call: call.data in ("confirm_uploaded_restore", "cancel_uploaded_restore"))
    def uploaded_restore_callback(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Access Denied!", show_alert=True)
            return
        pending = PENDING_UPLOADS.get(call.from_user.id)
        if call.data == "cancel_uploaded_restore":
            PENDING_UPLOADS.pop(call.from_user.id, None)
            bot.answer_callback_query(call.id, "Cancelled")
            bot.edit_message_text("❌ Uploaded backup restore cancelled.", call.message.chat.id, call.message.message_id)
            return
        if not pending:
            bot.answer_callback_query(call.id, "No uploaded backup awaiting confirmation.", show_alert=True)
            return
        bot.answer_callback_query(call.id, "Preparing restore...")
        try:
            result = restore_database(pending["path"])
            if result.get("status") != "pending":
                raise RuntimeError("Restore was not prepared")
            PENDING_UPLOADS.pop(call.from_user.id, None)
            bot.edit_message_text(
                "✅ <b>UPLOADED BACKUP RESTORE PREPARED</b>\n\n"
                f"File: <code>{escape(pending['name'])}</code>\n"
                "Safety backup created. Stop and restart the bot to apply the restore.",
                call.message.chat.id, call.message.message_id, parse_mode="HTML"
            )
        except Exception as error:
            logger.exception("Uploaded backup restore preparation failed")
            bot.send_message(call.message.chat.id, f"❌ Restore failed: <code>{escape(str(error)[:300])}</code>", parse_mode="HTML")

    # --------------------------------------
    # SHOW AVAILABLE BACKUPS
    # --------------------------------------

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
                markup = InlineKeyboardMarkup(row_width=1)
                markup.add(
                    InlineKeyboardButton(
                        "📤 Upload Backup File",
                        callback_data="upload_backup_help"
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
                    "📭 <b>NO SAVED BACKUPS FOUND</b>\n\n"
                    "Aapke paas agar database backup file hai, toh neeche button press karein "
                    "aur apni <code>.db</code>, <code>.sqlite</code> ya <code>.sqlite3</code> file "
                    "isi private chat mein upload karein.\n\n"
                    "File validate hone ke baad Confirm Restore ka option milega.",
                    reply_markup=markup,
                    parse_mode="HTML"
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
                    "📤 Upload Backup File",
                    callback_data="upload_backup_help"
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
    # UPLOAD BACKUP HELP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "upload_backup_help"
    )
    def upload_backup_help(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)
        bot.send_message(
            call.message.chat.id,
            "📤 <b>UPLOAD DATABASE BACKUP</b>\n\n"
            "Ab apni backup file isi private chat mein Document ke roop mein bhejein.\n"
            "Supported formats: <code>.db</code>, <code>.sqlite</code>, <code>.sqlite3</code>\n\n"
            "Upload ke baad bot file validate karega aur aapko <b>Confirm Restore</b> button dega.\n"
            "Current database ka safety backup restore se pehle automatically banega.",
            parse_mode="HTML"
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

# ==========================================
# FORCE JOIN MANAGER
# MANUAL DATABASE RECOVERY
# ==========================================

import os
import logging
from html import escape

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS
from services.recovery_service import restore_database_now, validate_backup

logger = logging.getLogger(__name__)
WAITING_FOR_BACKUP_UPLOAD = set()


def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


def register_recovery_handlers(bot):

    @bot.callback_query_handler(func=lambda call: call.data == "restore_database")
    def request_backup_file(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Access Denied!", show_alert=True)
            return

        WAITING_FOR_BACKUP_UPLOAD.add(call.from_user.id)
        bot.answer_callback_query(call.id)
        bot.send_message(
            call.message.chat.id,
            "📤 <b>SEND YOUR DATABASE BACKUP</b>\n\n"
            "Ab apni purani database backup file yahan bhejo.\n"
            "Supported formats: <code>.db</code>, <code>.sqlite</code>, <code>.sqlite3</code>\n\n"
            "File receive hote hi bot validate karke current database ka safety backup banayega "
            "aur restore immediately apply karega. Koi confirmation ya restart required nahi hai.",
            parse_mode="HTML"
        )

    @bot.message_handler(
        content_types=["document"],
        func=lambda message: message.chat.type == "private"
        and is_admin(message.from_user.id)
        and message.from_user.id in WAITING_FOR_BACKUP_UPLOAD
    )
    def receive_and_restore_backup(message):
        admin_id = message.from_user.id
        document = message.document
        filename = (document.file_name or "database_backup.db").strip()

        if not filename.lower().endswith((".db", ".sqlite", ".sqlite3")):
            bot.reply_to(message, "❌ Please send a .db, .sqlite or .sqlite3 backup file.")
            return
        if document.file_size and document.file_size > 20 * 1024 * 1024:
            bot.reply_to(message, "❌ Backup file 20 MB se badi hai; smaller SQLite backup bhejo.")
            return

        status = bot.reply_to(message, "⏳ Backup receive ho gaya. Validate aur restore ho raha hai...")
        downloaded_path = None
        try:
            file_info = bot.get_file(document.file_id)
            data = bot.download_file(file_info.file_path)
            if not data:
                raise ValueError("Telegram returned an empty file.")

            upload_dir = os.path.join(os.getcwd(), "uploaded_backups")
            os.makedirs(upload_dir, exist_ok=True)
            safe_name = f"restore_{admin_id}_{document.file_unique_id}.db"
            downloaded_path = os.path.join(upload_dir, safe_name)
            with open(downloaded_path, "wb") as output:
                output.write(data)

            validate_backup(downloaded_path)
            result = restore_database_now(downloaded_path)
            WAITING_FOR_BACKUP_UPLOAD.discard(admin_id)

            bot.edit_message_text(
                "✅ <b>DATABASE RESTORED SUCCESSFULLY</b>\n\n"
                f"📁 Restored File: <code>{escape(filename)}</code>\n"
                f"🛡 Safety Backup: <code>{escape(result['safety_backup'])}</code>\n"
                f"📊 Verified Tables: <b>{result.get('verified_tables', 0)}</b>\n"
                f"🧾 Restored Rows: <b>{result.get('restored_rows', 0)}</b>\n\n"
                "Live database mein restore aur data verification complete ho gaya hai.",
                status.chat.id,
                status.message_id,
                parse_mode="HTML"
            )
            logger.info("Admin %s restored database from uploaded file %s", admin_id, filename)

        except Exception as error:
            logger.exception("Uploaded database restore failed")
            bot.edit_message_text(
                "❌ <b>DATABASE RESTORE FAILED</b>\n\n"
                f"<code>{escape(str(error)[:500])}</code>\n\n"
                "Aapki uploaded file reject hui hai ya restore complete nahi hua. "
                "Restore button dobara press karke valid backup bhej sakte ho.",
                status.chat.id,
                status.message_id,
                parse_mode="HTML"
            )
        finally:
            if downloaded_path and os.path.exists(downloaded_path):
                try:
                    os.remove(downloaded_path)
                except OSError:
                    logger.exception("Could not remove uploaded temporary backup")

    # Keep a simple cancel route for admins who opened the upload prompt by mistake.
    @bot.callback_query_handler(func=lambda call: call.data == "cancel_restore")
    def cancel_restore(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "Access Denied!", show_alert=True)
            return
        WAITING_FOR_BACKUP_UPLOAD.discard(call.from_user.id)
        bot.answer_callback_query(call.id, "Cancelled")
        bot.send_message(call.message.chat.id, "❎ Database restore cancelled.")

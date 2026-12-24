import sqlite3
import logging

from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from configuration import MAIN_ADMIN_ID, DATABASE_FILE

logger = logging.getLogger(__name__)


def register_broadcast_handlers(bot):

    @bot.message_handler(commands=["broadcast"])
    def broadcast_command(message):
        if message.from_user.id != MAIN_ADMIN_ID:
            return

        msg = bot.send_message(
            message.chat.id,
            "📢 <b>Broadcast Panel</b>\n\n"
            "Apna broadcast message bhejiye.\n"
            "HTML formatting supported hai.\n\n"
            "Cancel karne ke liye /cancel bhejein."
        )

        bot.register_next_step_handler(msg, receive_broadcast)

    def receive_broadcast(message):
        if message.from_user.id != MAIN_ADMIN_ID:
            return

        if message.text and message.text.strip().lower() == "/cancel":
            bot.send_message(message.chat.id, "❌ Broadcast cancelled.")
            return

        if not message.text:
            msg = bot.send_message(
                message.chat.id,
                "⚠️ Please text message bhejiye."
            )
            bot.register_next_step_handler(msg, receive_broadcast)
            return

        broadcast_text = message.text

        keyboard = InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            InlineKeyboardButton(
                "🚀 Confirm Broadcast",
                callback_data="broadcast_confirm"
            ),
            InlineKeyboardButton(
                "❌ Cancel",
                callback_data="broadcast_cancel"
            )
        )

        preview = bot.send_message(
            message.chat.id,
            "📢 <b>Broadcast Preview</b>\n\n"
            f"{broadcast_text}\n\n"
            "━━━━━━━━━━━━━━\n"
            "Kya aap ye message sabhi registered users ko bhejna chahte hain?",
            reply_markup=keyboard
        )

        bot._pending_broadcast = {
            "text": broadcast_text,
            "admin_id": message.from_user.id,
            "message_id": preview.message_id,
            "chat_id": message.chat.id
        }

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "broadcast_confirm",
            "broadcast_cancel"
        ]
    )
    def broadcast_callback(call):
        if call.from_user.id != MAIN_ADMIN_ID:
            bot.answer_callback_query(call.id, "⛔ Access denied.")
            return

        pending = getattr(bot, "_pending_broadcast", None)

        if not pending or pending["admin_id"] != call.from_user.id:
            bot.answer_callback_query(call.id, "⚠️ No pending broadcast.")
            return

        if call.data == "broadcast_cancel":
            bot._pending_broadcast = None

            bot.edit_message_text(
                "❌ <b>Broadcast cancelled.</b>",
                call.message.chat.id,
                call.message.message_id
            )
            bot.answer_callback_query(call.id)
            return

        broadcast_text = pending["text"]
        bot._pending_broadcast = None

        bot.edit_message_text(
            "⏳ <b>Broadcast started...</b>",
            call.message.chat.id,
            call.message.message_id
        )

        try:
            conn = sqlite3.connect(DATABASE_FILE)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT user_id
                FROM users
                WHERE is_bot = 0
            """)

            users = cursor.fetchall()
            conn.close()

            success = 0
            failed = 0

            for row in users:
                user_id = row[0]

                try:
                    bot.send_message(
                        user_id,
                        broadcast_text,
                        parse_mode="HTML"
                    )
                    success += 1

                except Exception as error:
                    failed += 1
                    logger.warning(
                        "Broadcast failed for user %s: %s",
                        user_id,
                        error
                    )

            bot.send_message(
                MAIN_ADMIN_ID,
                "✅ <b>Broadcast Completed</b>\n\n"
                f"👥 Total Users: <b>{len(users)}</b>\n"
                f"✅ Successfully Sent: <b>{success}</b>\n"
                f"❌ Failed: <b>{failed}</b>"
            )

        except Exception:
            logger.exception("Broadcast failed.")
            bot.send_message(
                MAIN_ADMIN_ID,
                "❌ Broadcast failed. Please check the bot logs."
            )

        bot.answer_callback_query(call.id)

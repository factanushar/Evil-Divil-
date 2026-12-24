# ==========================================
# RESTRICTED USERS MANAGEMENT
# ==========================================

import sqlite3
from html import escape

from telebot.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ChatPermissions
)

from configuration import MAIN_ADMIN_ID, DATABASE_FILE


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def get_connection():
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def register_restricted_user_handlers(bot):

    # --------------------------------------
    # RESTRICTED USERS MENU
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "restricted_users",
            "list_restricted_users"
        ]
    )
    def restricted_users_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        conn = get_connection()

        try:
            users = conn.execute("""
                SELECT user_id, target_group_id,
                       verification_status, restriction_status
                FROM user_group_status
                WHERE LOWER(restriction_status) = 'restricted'
                ORDER BY updated_at DESC
                LIMIT 50
            """).fetchall()

        finally:
            conn.close()

        if not users:
            bot.send_message(
                call.message.chat.id,
                "✅ <b>No Restricted Users Found!</b>"
            )
            return

        text = "🚫 <b>RESTRICTED USERS</b>\n\n"
        markup = InlineKeyboardMarkup(row_width=1)

        for index, user in enumerate(users, start=1):

            user_id = user["user_id"]
            group_id = user["target_group_id"]

            text += (
                f"<b>{index}. User</b>\n"
                f"🆔 <code>{user_id}</code>\n"
                f"Group: <code>{group_id}</code>\n\n"
            )

            markup.add(
                InlineKeyboardButton(
                    f"🔓 Unrestrict {user_id}",
                    callback_data=f"unrestrict_{user_id}_{group_id}"
                )
            )

        bot.send_message(
            call.message.chat.id,
            text,
            reply_markup=markup
        )

    # --------------------------------------
    # SEARCH RESTRICTED USER
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "search_restricted_user",
            "restricted_search"
        ]
    )
    def search_restricted_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "🔎 <b>SEARCH RESTRICTED USER</b>\n\n"
            "Send Telegram User ID:"
        )

        bot.register_next_step_handler(
            msg,
            process_restricted_search
        )

    def process_restricted_search(message):

        if not is_admin(message.from_user.id):
            return

        try:
            user_id = int(message.text.strip())

        except (ValueError, AttributeError):
            bot.send_message(
                message.chat.id,
                "❌ Invalid User ID."
            )
            return

        conn = get_connection()

        try:
            users = conn.execute("""
                SELECT user_id, target_group_id,
                       restriction_status
                FROM user_group_status
                WHERE user_id = ?
                AND LOWER(restriction_status) = 'restricted'
            """, (user_id,)).fetchall()

        finally:
            conn.close()

        if not users:
            bot.send_message(
                message.chat.id,
                "📭 इस User की कोई restricted entry नहीं मिली।"
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for user in users:
            group_id = user["target_group_id"]

            markup.add(
                InlineKeyboardButton(
                    f"🔓 Unrestrict in {group_id}",
                    callback_data=f"unrestrict_{user_id}_{group_id}"
                )
            )

        bot.send_message(
            message.chat.id,
            f"🚫 User ID: <code>{user_id}</code>",
            reply_markup=markup
        )

    # --------------------------------------
    # MANUAL UNRESTRICT
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("unrestrict_")
    )
    def manual_unrestrict_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        try:
            parts = call.data.split("_")

            user_id = int(parts[1])
            group_id = int(parts[2])

            bot.restrict_chat_member(
                chat_id=group_id,
                user_id=user_id,
                permissions=ChatPermissions(
                    can_send_messages=True,
                    can_send_audios=True,
                    can_send_documents=True,
                    can_send_photos=True,
                    can_send_videos=True,
                    can_send_video_notes=True,
                    can_send_voice_notes=True,
                    can_send_polls=True,
                    can_send_other_messages=True,
                    can_add_web_page_previews=True
                )
            )

            conn = get_connection()

            try:
                conn.execute("""
                    UPDATE user_group_status
                    SET restriction_status = 'unrestricted',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                    AND target_group_id = ?
                """, (user_id, group_id))

                conn.commit()

            finally:
                conn.close()

            bot.answer_callback_query(
                call.id,
                "✅ User Unrestricted!"
            )

            bot.edit_message_text(
                "✅ <b>USER UNRESTRICTED</b>\n\n"
                f"👤 User ID: <code>{user_id}</code>\n"
                f"👥 Group ID: <code>{group_id}</code>",
                call.message.chat.id,
                call.message.message_id
            )

        except Exception as error:

            bot.answer_callback_query(
                call.id,
                "❌ Unrestrict Failed!"
            )

            bot.send_message(
                call.message.chat.id,
                "❌ User को unrestrict नहीं कर पाए।\n\n"
                "Check करो कि bot के पास group में "
                "Restrict Members permission है या नहीं।\n\n"
                f"<code>{escape(str(error)[:400])}</code>"
            )

# ==========================================
# USER MANAGEMENT
# ==========================================

import sqlite3
from html import escape

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS, DATABASE_FILE


def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


def get_connection():
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def register_user_management_handlers(bot):

    # --------------------------------------
    # SHOW USER MANAGEMENT
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "user_management"
    )
    def user_management_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        markup = InlineKeyboardMarkup(row_width=1)

        markup.add(
            InlineKeyboardButton(
                "👥 All Users",
                callback_data="users_list"
            ),
            InlineKeyboardButton(
                "🔎 Search User",
                callback_data="users_search"
            ),
            InlineKeyboardButton(
                "🔙 Admin Panel",
                callback_data="admin_home"
            )
        )

        bot.send_message(
            call.message.chat.id,
            "👥 <b>USER MANAGEMENT</b>\n\n"
            "Manage and search registered users.",
            reply_markup=markup
        )

    # --------------------------------------
    # ALL USERS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "users_list"
    )
    def users_list_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        conn = get_connection()

        try:
            users = conn.execute("""
                SELECT user_id, first_name, username,
                       created_at
                FROM users
                ORDER BY created_at DESC
                LIMIT 50
            """).fetchall()

            total = conn.execute("""
                SELECT COUNT(*) FROM users
            """).fetchone()[0]

        finally:
            conn.close()

        if not users:
            bot.send_message(
                call.message.chat.id,
                "📭 अभी कोई registered user नहीं है।"
            )
            return

        text = (
            "👥 <b>REGISTERED USERS</b>\n"
            f"Total Users: <b>{total}</b>\n\n"
        )

        for index, user in enumerate(users, start=1):

            name = escape(user["first_name"] or "Unknown")
            username = (
                f"@{escape(user['username'])}"
                if user["username"]
                else "No Username"
            )

            text += (
                f"<b>{index}. {name}</b>\n"
                f"👤 {username}\n"
                f"🆔 <code>{user['user_id']}</code>\n\n"
            )

        text += "<i>Showing latest 50 users.</i>"

        bot.send_message(
            call.message.chat.id,
            text
        )

    # --------------------------------------
    # SEARCH USER
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "users_search"
    )
    def search_user_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "🔎 <b>SEARCH USER</b>\n\n"
            "Send the Telegram User ID:"
        )

        bot.register_next_step_handler(
            msg,
            process_user_search
        )

    def process_user_search(message):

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
            user = conn.execute("""
                SELECT *
                FROM users
                WHERE user_id = ?
            """, (user_id,)).fetchone()

            statuses = conn.execute("""
                SELECT target_group_id,
                       verification_status,
                       restriction_status
                FROM user_group_status
                WHERE user_id = ?
            """, (user_id,)).fetchall()

        finally:
            conn.close()

        if not user:
            bot.send_message(
                message.chat.id,
                "❌ <b>User Not Found</b>\n\n"
                f"🆔 <code>{user_id}</code>"
            )
            return

        name = escape(user["first_name"] or "Unknown")

        username = (
            f"@{escape(user['username'])}"
            if user["username"]
            else "No Username"
        )

        text = (
            "🔎 <b>USER DETAILS</b>\n\n"
            f"👤 Name: {name}\n"
            f"Username: {username}\n"
            f"🆔 User ID: <code>{user_id}</code>\n"
            f"🤖 Bot Account: {bool(user['is_bot'])}\n"
            f"📅 Registered: {escape(str(user['created_at']))}\n\n"
            "<b>GROUP STATUS</b>\n"
        )

        if statuses:
            for status in statuses:
                text += (
                    f"\nGroup: <code>{status['target_group_id']}</code>\n"
                    f"Verification: {escape(str(status['verification_status']))}\n"
                    f"Restriction: {escape(str(status['restriction_status']))}\n"
                )
        else:
            text += "\nNo group verification records."

        bot.send_message(
            message.chat.id,
            text
        )

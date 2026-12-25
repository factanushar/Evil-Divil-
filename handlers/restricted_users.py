# ==========================================
# FORCE JOIN MANAGER
# RESTRICTED USERS MANAGEMENT
# ==========================================

import sqlite3
import logging

from html import escape

from telebot.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ChatPermissions
)

from configuration import MAIN_ADMIN_IDS, DATABASE_FILE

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
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ==========================================
# PERMISSIONS
# ==========================================

def get_restricted_permissions():

    return ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False
    )


def get_unrestricted_permissions():

    return ChatPermissions(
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


# ==========================================
# DATABASE USER STATUS
# ==========================================

def save_restriction_status(user_id, group_id, status):

    conn = get_connection()

    try:

        conn.execute("""
            INSERT OR IGNORE INTO users (
                user_id,
                is_bot,
                created_at,
                updated_at
            )
            VALUES (?, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """, (user_id,))

        conn.execute("""
            INSERT INTO user_group_status (
                user_id,
                target_group_id,
                verification_status,
                restriction_status,
                updated_at
            )
            VALUES (?, ?, 'pending', ?, CURRENT_TIMESTAMP)

            ON CONFLICT(user_id, target_group_id)
            DO UPDATE SET
                restriction_status = excluded.restriction_status,
                updated_at = CURRENT_TIMESTAMP
        """, (user_id, group_id, status))

        conn.commit()

    finally:
        conn.close()


# ==========================================
# GET TARGET GROUPS
# ==========================================

def get_active_target_groups():

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT group_id, group_name
            FROM target_groups
            WHERE status = 'active'
            AND chat_type IN ('group', 'supergroup')
            ORDER BY group_name
        """).fetchall()

    finally:
        conn.close()


# ==========================================
# REGISTER HANDLERS
# ==========================================

def register_restricted_user_handlers(bot):

    # --------------------------------------
    # RESTRICTED USERS LIST
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "restricted_users",
            "list_restricted_users"
        ]
    )
    def restricted_users_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        conn = get_connection()

        try:

            users = conn.execute("""
                SELECT
                    s.user_id,
                    s.target_group_id,
                    s.updated_at,
                    t.group_name

                FROM user_group_status s

                LEFT JOIN target_groups t
                    ON t.group_id = s.target_group_id

                WHERE LOWER(s.restriction_status) = 'restricted'

                ORDER BY s.updated_at DESC
                LIMIT 50
            """).fetchall()

        finally:
            conn.close()

        if not users:

            bot.send_message(
                call.message.chat.id,
                "✅ <b>No Restricted Users Found!</b>",
                parse_mode="HTML"
            )
            return

        text = "🚫 <b>RESTRICTED USERS</b>\n\n"

        markup = InlineKeyboardMarkup(row_width=1)

        for index, user in enumerate(users, start=1):

            user_id = user["user_id"]
            group_id = user["target_group_id"]

            group_name = (
                user["group_name"]
                or str(group_id)
            )

            text += (
                f"<b>{index}. User</b>\n"
                f"🆔 <code>{user_id}</code>\n"
                f"👥 {escape(group_name)}\n\n"
            )

            markup.add(
                InlineKeyboardButton(
                    f"🔓 Unrestrict {user_id}",
                    callback_data=f"unrestrict:{user_id}:{group_id}"
                )
            )

        bot.send_message(
            call.message.chat.id,
            text,
            reply_markup=markup,
            parse_mode="HTML"
        )

    # --------------------------------------
    # MANUAL RESTRICT MENU
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "manual_restrict"
    )
    def manual_restrict_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "🚫 <b>MANUAL RESTRICT</b>\n\n"
            "Send Telegram User ID:",
            parse_mode="HTML"
        )

        bot.register_next_step_handler(
            msg,
            process_restrict_user_id
        )

    # --------------------------------------
    # PROCESS RESTRICT USER ID
    # --------------------------------------

    def process_restrict_user_id(message):

        if not is_admin(message.from_user.id):
            return

        try:

            user_id = int(message.text.strip())

            if user_id <= 0:
                raise ValueError

        except (ValueError, AttributeError):

            bot.send_message(
                message.chat.id,
                "❌ Invalid Telegram User ID."
            )
            return

        groups = get_active_target_groups()

        if not groups:

            bot.send_message(
                message.chat.id,
                "❌ No active Target Groups available."
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for group in groups:

            markup.add(
                InlineKeyboardButton(
                    f"👥 {group['group_name'] or group['group_id']}",
                    callback_data=f"restrict_group:{user_id}:{group['group_id']}"
                )
            )

        bot.send_message(
            message.chat.id,
            f"👤 User ID: <code>{user_id}</code>\n\n"
            "Select Target Group:",
            reply_markup=markup,
            parse_mode="HTML"
        )

    # --------------------------------------
    # CONFIRM MANUAL RESTRICT
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("restrict_group:")
    )
    def confirm_manual_restrict(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        try:

            _, user_id, group_id = call.data.split(":")

            user_id = int(user_id)
            group_id = int(group_id)

            # Verify target is still an active group.
            conn = get_connection()

            try:

                target = conn.execute("""
                    SELECT group_id
                    FROM target_groups
                    WHERE group_id = ?
                    AND status = 'active'
                    AND chat_type IN ('group', 'supergroup')
                """, (group_id,)).fetchone()

            finally:
                conn.close()

            if not target:
                raise ValueError("Target group not found.")

            # Apply Telegram restriction.
            bot.restrict_chat_member(
                chat_id=group_id,
                user_id=user_id,
                permissions=get_restricted_permissions()
            )

            # Save status only after Telegram succeeds.
            save_restriction_status(
                user_id,
                group_id,
                "restricted"
            )

            bot.answer_callback_query(
                call.id,
                "User restricted successfully!"
            )

            bot.edit_message_text(
                "🚫 <b>USER RESTRICTED</b>\n\n"
                f"👤 User ID: <code>{user_id}</code>\n"
                f"👥 Group ID: <code>{group_id}</code>",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="HTML"
            )

        except Exception as error:

            logger.exception("Manual restriction failed.")

            bot.answer_callback_query(
                call.id,
                "❌ Restriction Failed!",
                show_alert=True
            )

            bot.send_message(
                call.message.chat.id,
                "❌ <b>Unable to restrict user.</b>\n\n"
                "Check these things:\n"
                "• Bot is admin in the target group.\n"
                "• Bot has Restrict Members permission.\n"
                "• User belongs to the target group.\n\n"
                f"<code>{escape(str(error)[:400])}</code>",
                parse_mode="HTML"
            )

    # --------------------------------------
    # MANUAL UNRESTRICT MENU
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "manual_unrestrict"
    )
    def manual_unrestrict_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "🔓 <b>MANUAL UNRESTRICT</b>\n\n"
            "Send Telegram User ID:",
            parse_mode="HTML"
        )

        bot.register_next_step_handler(
            msg,
            process_unrestrict_search
        )

    # --------------------------------------
    # SEARCH USER FOR UNRESTRICT
    # --------------------------------------

    def process_unrestrict_search(message):

        if not is_admin(message.from_user.id):
            return

        try:

            user_id = int(message.text.strip())

        except (ValueError, AttributeError):

            bot.send_message(
                message.chat.id,
                "❌ Invalid Telegram User ID."
            )
            return

        conn = get_connection()

        try:

            users = conn.execute("""
                SELECT
                    s.user_id,
                    s.target_group_id,
                    t.group_name

                FROM user_group_status s

                LEFT JOIN target_groups t
                    ON t.group_id = s.target_group_id

                WHERE s.user_id = ?
                AND LOWER(s.restriction_status) = 'restricted'
            """, (user_id,)).fetchall()

        finally:
            conn.close()

        if not users:

            bot.send_message(
                message.chat.id,
                "✅ No restricted entries found for this user."
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for user in users:

            group_id = user["target_group_id"]

            markup.add(
                InlineKeyboardButton(
                    f"🔓 {user['group_name'] or group_id}",
                    callback_data=f"unrestrict:{user_id}:{group_id}"
                )
            )

        bot.send_message(
            message.chat.id,
            f"👤 User ID: <code>{user_id}</code>\n\n"
            "Select group to unrestrict:",
            reply_markup=markup,
            parse_mode="HTML"
        )

    # --------------------------------------
    # MANUAL UNRESTRICT ACTION
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: (
            call.data.startswith("unrestrict:")
            or call.data.startswith("unrestrict_")
        )
    )
    def execute_unrestrict(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        try:

            if call.data.startswith("unrestrict:"):

                _, user_id, group_id = call.data.split(":")

            else:

                _, user_id, group_id = call.data.split("_", 2)

            user_id = int(user_id)
            group_id = int(group_id)

            # Verify group exists.
            conn = get_connection()

            try:

                target = conn.execute("""
                    SELECT group_id
                    FROM target_groups
                    WHERE group_id = ?
                    AND chat_type IN ('group', 'supergroup')
                """, (group_id,)).fetchone()

            finally:
                conn.close()

            if not target:
                raise ValueError("Target group not found.")

            # Restore normal group permissions.
            bot.restrict_chat_member(
                chat_id=group_id,
                user_id=user_id,
                permissions=get_unrestricted_permissions()
            )

            save_restriction_status(
                user_id,
                group_id,
                "unrestricted"
            )

            bot.answer_callback_query(
                call.id,
                "User unrestricted successfully!"
            )

            bot.edit_message_text(
                "✅ <b>USER UNRESTRICTED</b>\n\n"
                f"👤 User ID: <code>{user_id}</code>\n"
                f"👥 Group ID: <code>{group_id}</code>",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="HTML"
            )

        except Exception as error:

            logger.exception("Manual unrestriction failed.")

            bot.answer_callback_query(
                call.id,
                "❌ Unrestrict Failed!",
                show_alert=True
            )

            bot.send_message(
                call.message.chat.id,
                "❌ <b>Unable to unrestrict user.</b>\n\n"
                "Check bot admin permissions and user membership.\n\n"
                f"<code>{escape(str(error)[:400])}</code>",
                parse_mode="HTML"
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
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "🔎 <b>SEARCH RESTRICTED USER</b>\n\n"
            "Send Telegram User ID:",
            parse_mode="HTML"
        )

        bot.register_next_step_handler(
            msg,
            process_restricted_search
        )

    # --------------------------------------
    # PROCESS RESTRICTED SEARCH
    # --------------------------------------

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
                SELECT
                    s.user_id,
                    s.target_group_id,
                    t.group_name

                FROM user_group_status s

                LEFT JOIN target_groups t
                    ON t.group_id = s.target_group_id

                WHERE s.user_id = ?
                AND LOWER(s.restriction_status) = 'restricted'
            """, (user_id,)).fetchall()

        finally:
            conn.close()

        if not users:

            bot.send_message(
                message.chat.id,
                "📭 No restricted entries found."
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for user in users:

            group_id = user["target_group_id"]

            markup.add(
                InlineKeyboardButton(
                    f"🔓 {user['group_name'] or group_id}",
                    callback_data=f"unrestrict:{user_id}:{group_id}"
                )
            )

        bot.send_message(
            message.chat.id,
            f"🚫 User ID: <code>{user_id}</code>",
            reply_markup=markup,
            parse_mode="HTML"
        )

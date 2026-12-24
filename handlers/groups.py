# ==========================================
# TARGET GROUP MANAGEMENT
# ==========================================

from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from configuration import MAIN_ADMIN_ID
from database.database import (
    add_target_group,
    get_target_groups,
    remove_target_group
)


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def register_group_handlers(bot):

    # --------------------------------------
    # ADD TARGET GROUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "add_target_group"
    )
    def add_group_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!"
            )
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "➕ <b>ADD TARGET GROUP</b>\n\n"
            "Send the Target Group ID.\n\n"
            "Example:\n"
            "<code>-1001234567890</code>"
        )

        bot.register_next_step_handler(
            msg,
            process_add_group
        )

    def process_add_group(message):

        if not is_admin(message.from_user.id):
            return

        group_id_text = message.text.strip()

        try:
            group_id = int(group_id_text)
        except (ValueError, AttributeError):
            bot.send_message(
                message.chat.id,
                "❌ Invalid Group ID.\nPlease send a numeric Group ID."
            )
            return

        try:
            chat = bot.get_chat(group_id)

            if chat.type not in ["group", "supergroup"]:
                bot.send_message(
                    message.chat.id,
                    "❌ This is not a group or supergroup."
                )
                return

            group_name = chat.title or "Unknown Group"
            username = chat.username

            add_target_group(
                group_id,
                group_name,
                username,
                message.from_user.id
            )

            bot.send_message(
                message.chat.id,
                "✅ <b>Target Group Added!</b>\n\n"
                f"📌 Name: {group_name}\n"
                f"🆔 ID: <code>{group_id}</code>"
            )

        except Exception as error:
            bot.send_message(
                message.chat.id,
                "❌ Could not add this group.\n\n"
                "Make sure the bot is added to the group "
                "and has the required permissions.\n\n"
                f"<code>{str(error)[:500]}</code>"
            )

    # --------------------------------------
    # LIST TARGET GROUPS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "list_target_groups"
    )
    def list_groups_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!"
            )
            return

        bot.answer_callback_query(call.id)

        groups = get_target_groups()

        if not groups:
            bot.send_message(
                call.message.chat.id,
                "📭 <b>No Target Groups Added Yet.</b>"
            )
            return

        text = "📋 <b>TARGET GROUPS</b>\n\n"

        for index, group in enumerate(groups, start=1):
            text += (
                f"<b>{index}. {group['group_name']}</b>\n"
                f"🆔 <code>{group['group_id']}</code>\n\n"
            )

        bot.send_message(
            call.message.chat.id,
            text,
            parse_mode="HTML"
        )

    # --------------------------------------
    # REMOVE TARGET GROUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "remove_target_group"
    )
    def remove_group_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!"
            )
            return

        bot.answer_callback_query(call.id)

        groups = get_target_groups()

        if not groups:
            bot.send_message(
                call.message.chat.id,
                "📭 No Target Groups available to remove."
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for group in groups:
            markup.add(
                InlineKeyboardButton(
                    f"❌ {group['group_name']}",
                    callback_data=f"delete_target_{group['group_id']}"
                )
            )

        markup.add(
            InlineKeyboardButton(
                "🔙 Back",
                callback_data="admin_target_groups"
            )
        )

        bot.send_message(
            call.message.chat.id,
            "🗑 <b>SELECT GROUP TO REMOVE</b>",
            reply_markup=markup
        )

    # --------------------------------------
    # CONFIRM GROUP REMOVAL
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("delete_target_")
    )
    def confirm_remove_group(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!"
            )
            return

        try:
            group_id = int(
                call.data.replace("delete_target_", "", 1)
            )

            remove_target_group(group_id)

            bot.answer_callback_query(
                call.id,
                "✅ Target Group Removed!"
            )

            bot.edit_message_text(
                "✅ <b>Target Group Removed Successfully!</b>",
                call.message.chat.id,
                call.message.message_id
            )

        except Exception as error:
            bot.answer_callback_query(
                call.id,
                "❌ Could not remove group."
            )

            bot.send_message(
                call.message.chat.id,
                f"Error: <code>{str(error)[:300]}</code>"
            )

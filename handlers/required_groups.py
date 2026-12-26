# ==========================================
# REQUIRED GROUP MANAGEMENT
# ==========================================

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton
from html import escape

from configuration import MAIN_ADMIN_ID

from database.database import (
    get_target_groups,
    add_required_group,
    get_required_groups,
    remove_required_group
)


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def register_required_group_handlers(bot):

    # --------------------------------------
    # SELECT TARGET GROUP
    # --------------------------------------

    def show_target_groups(chat_id, action):

        groups = get_target_groups()

        if not groups:
            bot.send_message(
                chat_id,
                "📭 पहले एक Target Group add करो।"
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for group in groups:
            markup.add(
                InlineKeyboardButton(
                    group["group_name"],
                    callback_data=f"required_{action}_{group['group_id']}"
                )
            )

        bot.send_message(
            chat_id,
            "📌 Select Target Group:",
            reply_markup=markup
        )

    # --------------------------------------
    # ADD REQUIRED GROUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "add_required_group",
            "add_group"
        ]
    )
    def add_group_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)
        show_target_groups(call.message.chat.id, "add")

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("required_add_")
    )
    def select_group_for_add(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        target_group_id = int(
            call.data.replace("required_add_", "", 1)
        )

        msg = bot.send_message(
            call.message.chat.id,
            "➕ <b>ADD REQUIRED GROUP</b>\n\n"
            "Send Group ID and invite link separated by |\n\n"
            "Example:\n"
            "<code>-1001234567890 | https://t.me/example</code>"
        )

        bot.register_next_step_handler(
            msg,
            process_add_group,
            target_group_id
        )

    def process_add_group(message, target_group_id):

        if not is_admin(message.from_user.id):
            return

        try:
            parts = message.text.split("|", 1)

            required_group_id = int(parts[0].strip())

            invite_link = (
                parts[1].strip()
                if len(parts) > 1 else ""
            )

            chat = bot.get_chat(required_group_id)

            if chat.type not in ["group", "supergroup"]:
                bot.send_message(
                    message.chat.id,
                    "❌ यह Telegram group नहीं है।"
                )
                return

            group_name = chat.title or "Unknown Group"

            if not invite_link and chat.username:
                invite_link = f"https://t.me/{chat.username}"

            add_required_group(
                target_group_id,
                required_group_id,
                group_name,
                invite_link
            )

            bot.send_message(
                message.chat.id,
                "✅ <b>Required Group Added!</b>\n\n"
                f"👥 Name: {escape(group_name)}\n"
                f"🆔 ID: <code>{required_group_id}</code>"
            )

        except Exception as error:
            bot.send_message(
                message.chat.id,
                "❌ Group add नहीं हो पाया।\n\n"
                "Check करो कि bot उस group में added है या नहीं।\n\n"
                f"<code>{escape(str(error)[:400])}</code>"
            )

    # --------------------------------------
    # LIST REQUIRED GROUPS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "list_required_groups",
            "list_groups"
        ]
    )
    def list_groups_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)
        show_target_groups(call.message.chat.id, "list")

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("required_list_")
    )
    def show_required_groups(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        target_group_id = int(
            call.data.replace("required_list_", "", 1)
        )

        groups = get_required_groups(target_group_id)

        if not groups:
            bot.send_message(
                call.message.chat.id,
                "📭 इस Target Group में कोई Required Group नहीं है।"
            )
            return

        text = "👥 <b>REQUIRED GROUPS</b>\n\n"

        for index, group in enumerate(groups, start=1):
            text += (
                f"<b>{index}. {escape(group['group_name'])}</b>\n"
                f"🆔 <code>{group['required_group_id']}</code>\n\n"
            )

        bot.send_message(call.message.chat.id, text)

    # --------------------------------------
    # REMOVE REQUIRED GROUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "remove_required_group",
            "remove_group"
        ]
    )
    def remove_group_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)
        show_target_groups(call.message.chat.id, "remove")

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("required_remove_")
    )
    def select_group_to_remove(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        target_group_id = int(
            call.data.replace("required_remove_", "", 1)
        )

        groups = get_required_groups(target_group_id)

        if not groups:
            bot.send_message(
                call.message.chat.id,
                "📭 इस Target Group में कोई Required Group नहीं है।"
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for group in groups:
            markup.add(
                InlineKeyboardButton(
                    f"❌ {group['group_name']}",
                    callback_data=f"delete_required_{group['id']}"
                )
            )

        bot.send_message(
            call.message.chat.id,
            "🗑 <b>SELECT GROUP TO REMOVE</b>",
            reply_markup=markup
        )

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("delete_required_")
    )
    def delete_required_group(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        try:
            required_id = int(
                call.data.replace("delete_required_", "", 1)
            )

            remove_required_group(required_id)

            bot.answer_callback_query(
                call.id,
                "✅ Required Group Removed!"
            )

            bot.edit_message_text(
                "✅ <b>Required Group Removed Successfully!</b>",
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
                f"<code>{escape(str(error)[:300])}</code>"
            )

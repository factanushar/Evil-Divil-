# ==========================================
# SOURCE GROUP MANAGEMENT
# ==========================================

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton
from html import escape

from configuration import MAIN_ADMIN_IDS

from database.database import (
    add_source_group,
    get_source_groups,
    remove_source_group
)


def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


def register_source_group_handlers(bot):

    # --------------------------------------
    # SOURCE GROUP TRACKING SUMMARY
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "source_group_stats"
    )
    def source_group_stats_callback(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!", show_alert=True)
            return

        bot.answer_callback_query(call.id)
        try:
            groups = get_source_groups()
            active_count = sum(1 for group in groups if group["status"] == "active")
            text = (
                "📊 <b>SOURCE GROUP TRACKING</b>\n\n"
                f"• Total Source Groups: <b>{len(groups)}</b>\n"
                f"• Active Source Groups: <b>{active_count}</b>\n\n"
                "Source Groups are used to track new members who join after the bot is added. "
                "Telegram does not provide a complete list of all existing group members."
            )
            bot.send_message(call.message.chat.id, text, parse_mode="HTML")
        except Exception as error:
            bot.send_message(
                call.message.chat.id,
                "❌ Tracking summary load nahi ho paayi.\n"
                f"<code>{escape(str(error)[:350])}</code>",
                parse_mode="HTML"
            )


    # --------------------------------------
    # ADD SOURCE GROUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "add_source_group",
            "source_add"
        ]
    )
    def add_source_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "➕ <b>ADD SOURCE GROUP</b>\n\n"
            "Send the Source Group ID.\n\n"
            "Example:\n"
            "<code>-1001234567890</code>\n\n"
            "Make sure the bot is added to that group."
        )

        bot.register_next_step_handler(msg, process_add_source)

    def process_add_source(message):

        if not is_admin(message.from_user.id):
            return

        try:
            group_id = int(message.text.strip())
            chat = bot.get_chat(group_id)

            if chat.type not in ["group", "supergroup"]:
                bot.send_message(
                    message.chat.id,
                    "❌ यह Group या Supergroup नहीं है।"
                )
                return

            group_name = chat.title or "Unknown Group"
            username = chat.username

            add_source_group(
                group_id,
                group_name,
                username,
                message.from_user.id,
                None
            )

            bot.send_message(
                message.chat.id,
                "✅ <b>Source Group Added!</b>\n\n"
                f"📌 Name: {escape(group_name)}\n"
                f"🆔 ID: <code>{group_id}</code>"
            )

        except Exception as error:
            bot.send_message(
                message.chat.id,
                "❌ Source Group add नहीं हो पाया।\n\n"
                "Bot को group में add करके दोबारा कोशिश करो।\n\n"
                f"<code>{escape(str(error)[:400])}</code>"
            )

    # --------------------------------------
    # LIST SOURCE GROUPS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "list_source_groups",
            "source_list"
        ]
    )
    def list_source_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        groups = get_source_groups()

        if not groups:
            bot.send_message(
                call.message.chat.id,
                "📭 अभी कोई Source Group add नहीं है।"
            )
            return

        text = "📋 <b>SOURCE GROUPS</b>\n\n"

        for index, group in enumerate(groups, start=1):
            text += (
                f"<b>{index}. {escape(group['group_name'])}</b>\n"
                f"🆔 <code>{group['group_id']}</code>\n\n"
            )

        bot.send_message(
            call.message.chat.id,
            text
        )

    # --------------------------------------
    # REMOVE SOURCE GROUP
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "remove_source_group",
            "source_remove"
        ]
    )
    def remove_source_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        groups = get_source_groups()

        if not groups:
            bot.send_message(
                call.message.chat.id,
                "📭 कोई Source Group उपलब्ध नहीं है।"
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for group in groups:
            markup.add(
                InlineKeyboardButton(
                    f"❌ {group['group_name']}",
                    callback_data=f"delete_source_{group['group_id']}"
                )
            )

        bot.send_message(
            call.message.chat.id,
            "🗑 <b>SELECT SOURCE GROUP TO REMOVE</b>",
            reply_markup=markup
        )

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("delete_source_")
    )
    def delete_source_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        try:
            group_id = int(
                call.data.replace("delete_source_", "", 1)
            )

            remove_source_group(group_id)

            bot.answer_callback_query(
                call.id,
                "✅ Source Group Removed!"
            )

            bot.edit_message_text(
                "✅ <b>Source Group Removed Successfully!</b>",
                call.message.chat.id,
                call.message.message_id
            )

        except Exception as error:
            bot.answer_callback_query(
                call.id,
                "❌ Could not remove Source Group."
            )

            bot.send_message(
                call.message.chat.id,
                f"<code>{escape(str(error)[:300])}</code>"
            )

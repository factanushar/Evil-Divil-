# ==========================================
# SOURCE GROUP MANAGEMENT
# ==========================================

from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from html import escape

from configuration import MAIN_ADMIN_ID

from database.database import (
    add_source_group,
    get_source_groups,
    remove_source_group,
    save_user
)


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def register_source_group_handlers(bot):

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

        bot.register_next_step_handler(
            msg,
            process_add_source
        )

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

    # --------------------------------------
    # TRACK NEW MEMBERS
    # --------------------------------------

    @bot.message_handler(
        content_types=["new_chat_members"]
    )
    def track_new_members(message):

        try:
            source_group_id = message.chat.id

            source_groups = get_source_groups()

            registered_ids = [
                group["group_id"]
                for group in source_groups
            ]

            if source_group_id not in registered_ids:
                return

            for member in message.new_chat_members:

                if member.is_bot:
                    continue

                save_user(
                    member.id,
                    member.first_name,
                    member.username,
                    member.is_bot
                )

        except Exception as error:
            print(
                "Source Group Tracking Error:",
                error
            )

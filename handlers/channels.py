# ==========================================
# REQUIRED CHANNEL MANAGEMENT
# ==========================================

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton
from html import escape

from configuration import MAIN_ADMIN_ID

from database.database import (
    get_target_groups,
    add_required_channel,
    get_required_channels,
    remove_required_channel
)


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def register_channel_handlers(bot):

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
                    callback_data=f"channel_{action}_{group['group_id']}"
                )
            )

        bot.send_message(
            chat_id,
            "📌 Select Target Group:",
            reply_markup=markup
        )

    # --------------------------------------
    # ADD CHANNEL
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "add_channel",
            "add_required_channel"
        ]
    )
    def add_channel_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)
        show_target_groups(call.message.chat.id, "add")

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("channel_add_")
    )
    def select_group_for_add(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        target_group_id = int(
            call.data.replace("channel_add_", "", 1)
        )

        msg = bot.send_message(
            call.message.chat.id,
            "➕ <b>ADD REQUIRED CHANNEL</b>\n\n"
            "Send Channel ID and invite link separated by | \n\n"
            "Example:\n"
            "<code>-1001234567890 | https://t.me/example</code>\n\n"
            "For a public channel, invite link is optional."
        )

        bot.register_next_step_handler(
            msg,
            process_add_channel,
            target_group_id
        )

    def process_add_channel(message, target_group_id):

        if not is_admin(message.from_user.id):
            return

        try:
            parts = message.text.split("|", 1)

            channel_id = int(parts[0].strip())

            invite_link = (
                parts[1].strip()
                if len(parts) > 1 else ""
            )

            chat = bot.get_chat(channel_id)

            if chat.type != "channel":
                bot.send_message(
                    message.chat.id,
                    "❌ यह Telegram channel नहीं है।"
                )
                return

            channel_name = chat.title or "Unknown Channel"

            if not invite_link and chat.username:
                invite_link = f"https://t.me/{chat.username}"

            add_required_channel(
                target_group_id,
                channel_id,
                channel_name,
                invite_link
            )

            bot.send_message(
                message.chat.id,
                "✅ <b>Required Channel Added!</b>\n\n"
                f"📢 Name: {escape(channel_name)}\n"
                f"🆔 ID: <code>{channel_id}</code>"
            )

        except Exception as error:
            bot.send_message(
                message.chat.id,
                "❌ Channel add नहीं हो पाया।\n\n"
                "Check करो कि bot को channel में "
                "जरूरी permissions मिली हैं या नहीं।\n\n"
                f"<code>{escape(str(error)[:400])}</code>"
            )

    # --------------------------------------
    # LIST CHANNELS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "list_channels",
            "list_required_channels"
        ]
    )
    def list_channels_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)
        show_target_groups(call.message.chat.id, "list")

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("channel_list_")
    )
    def show_channels(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        target_group_id = int(
            call.data.replace("channel_list_", "", 1)
        )

        channels = get_required_channels(target_group_id)

        if not channels:
            bot.send_message(
                call.message.chat.id,
                "📭 इस Target Group में कोई Required Channel नहीं है।"
            )
            return

        text = "📢 <b>REQUIRED CHANNELS</b>\n\n"

        for index, channel in enumerate(channels, start=1):
            text += (
                f"<b>{index}. {escape(channel['channel_name'])}</b>\n"
                f"🆔 <code>{channel['channel_id']}</code>\n\n"
            )

        bot.send_message(call.message.chat.id, text)

    # --------------------------------------
    # REMOVE CHANNEL
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in [
            "remove_channel",
            "remove_required_channel"
        ]
    )
    def remove_channel_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)
        show_target_groups(call.message.chat.id, "remove")

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("channel_remove_")
    )
    def select_channel_to_remove(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        bot.answer_callback_query(call.id)

        target_group_id = int(
            call.data.replace("channel_remove_", "", 1)
        )

        channels = get_required_channels(target_group_id)

        if not channels:
            bot.send_message(
                call.message.chat.id,
                "📭 इस Target Group में कोई channel नहीं है।"
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for channel in channels:
            markup.add(
                InlineKeyboardButton(
                    f"❌ {channel['channel_name']}",
                    callback_data=f"delete_channel_{channel['id']}"
                )
            )

        bot.send_message(
            call.message.chat.id,
            "🗑 <b>SELECT CHANNEL TO REMOVE</b>",
            reply_markup=markup
        )

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("delete_channel_")
    )
    def delete_channel(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return

        try:
            channel_id = int(
                call.data.replace("delete_channel_", "", 1)
            )

            remove_required_channel(channel_id)

            bot.answer_callback_query(
                call.id,
                "✅ Channel Removed!"
            )

            bot.edit_message_text(
                "✅ <b>Required Channel Removed Successfully!</b>",
                call.message.chat.id,
                call.message.message_id
            )

        except Exception as error:
            bot.answer_callback_query(
                call.id,
                "❌ Could not remove channel."
            )

            bot.send_message(
                call.message.chat.id,
                f"<code>{escape(str(error)[:300])}</code>"
            )

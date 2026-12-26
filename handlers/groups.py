# ==========================================
# FORCE JOIN MANAGER
# TARGET GROUP & CHANNEL HANDLERS
# ==========================================

import logging

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS

from database.database import (
    add_target_chat,
    get_target_chats,
    remove_target_chat
)

logger = logging.getLogger(__name__)


# ==========================================
# ADMIN CHECK
# ==========================================

def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


# ==========================================
# REGISTER HANDLERS
# ==========================================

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
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        msg = bot.send_message(
            call.message.chat.id,
            "👥 <b>ADD TARGET GROUP</b>\n\n"
            "Send the Group ID:\n\n"
            "<code>-1001234567890</code>",
            parse_mode="HTML"
        )

        bot.register_next_step_handler(
            msg,
            process_add_group
        )

    def process_add_group(message):

        if not is_admin(message.from_user.id):
            return

        try:
            group_id = int(message.text.strip())

            chat = bot.get_chat(group_id)

            if chat.type not in ("group", "supergroup"):
                bot.send_message(
                    message.chat.id,
                    "❌ Please send a valid Group ID."
                )
                return

            add_target_chat(
                chat_id=chat.id,
                chat_name=chat.title,
                username=getattr(chat, "username", None),
                added_by=message.from_user.id,
                chat_type=chat.type
            )

            bot.send_message(
                message.chat.id,
                "✅ <b>Target Group Added!</b>\n\n"
                f"📌 Name: {chat.title}\n"
                f"🆔 ID: <code>{chat.id}</code>",
                parse_mode="HTML"
            )

        except ValueError:

            bot.send_message(
                message.chat.id,
                "❌ Invalid Group ID. Please send a numeric ID."
            )

        except Exception as e:

            logger.exception("Add target group error")

            bot.send_message(
                message.chat.id,
                "❌ Unable to add group.\n\n"
                "Check whether the bot is an admin in that group."
            )

    # --------------------------------------
    # ADD TARGET CHANNEL
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "add_target_channel"
    )
    def add_channel_callback(call):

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
            "📢 <b>ADD TARGET CHANNEL</b>\n\n"
            "Send the Channel ID:\n\n"
            "<code>-1001234567890</code>\n\n"
            "Make sure the bot is an administrator in the channel.",
            parse_mode="HTML"
        )

        bot.register_next_step_handler(
            msg,
            process_add_channel
        )

    def process_add_channel(message):

        if not is_admin(message.from_user.id):
            return

        try:

            channel_id = int(message.text.strip())

            chat = bot.get_chat(channel_id)

            if chat.type != "channel":

                bot.send_message(
                    message.chat.id,
                    "❌ Please send a valid Channel ID."
                )
                return

            add_target_chat(
                chat_id=chat.id,
                chat_name=chat.title,
                username=getattr(chat, "username", None),
                added_by=message.from_user.id,
                chat_type="channel"
            )

            bot.send_message(
                message.chat.id,
                "✅ <b>Target Channel Added!</b>\n\n"
                f"📢 Name: {chat.title}\n"
                f"🆔 ID: <code>{chat.id}</code>\n\n"
                "ℹ️ Channel saved for management.",
                parse_mode="HTML"
            )

        except ValueError:

            bot.send_message(
                message.chat.id,
                "❌ Invalid Channel ID."
            )

        except Exception:

            logger.exception("Add target channel error")

            bot.send_message(
                message.chat.id,
                "❌ Unable to add channel.\n\n"
                "Check whether the bot is an administrator in that channel."
            )

    # --------------------------------------
    # LIST TARGET GROUPS AND CHANNELS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "list_target_groups"
    )
    def list_targets_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        chats = get_target_chats()

        if not chats:

            bot.send_message(
                call.message.chat.id,
                "📭 No Target Groups or Channels added yet."
            )
            return

        text = "📋 <b>TARGET GROUPS & CHANNELS</b>\n"
        text += "━━━━━━━━━━━━━━━━━━\n\n"

        for index, chat in enumerate(chats, start=1):

            chat_type = chat["chat_type"]

            if chat_type == "channel":
                icon = "📢"
                label = "Channel"
            else:
                icon = "👥"
                label = "Group"

            text += (
                f"{index}. {icon} <b>{chat['group_name']}</b>\n"
                f"   Type: {label}\n"
                f"   ID: <code>{chat['group_id']}</code>\n\n"
            )

        bot.send_message(
            call.message.chat.id,
            text,
            parse_mode="HTML"
        )

    # --------------------------------------
    # REMOVE TARGET CHAT
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data == "remove_target_group"
    )
    def remove_target_callback(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        bot.answer_callback_query(call.id)

        chats = get_target_chats()

        if not chats:

            bot.send_message(
                call.message.chat.id,
                "📭 No Target Groups or Channels found."
            )
            return

        markup = InlineKeyboardMarkup(row_width=1)

        for chat in chats:

            icon = (
                "📢"
                if chat["chat_type"] == "channel"
                else "👥"
            )

            markup.add(
                InlineKeyboardButton(
                    f"{icon} {chat['group_name']}",
                    callback_data=f"delete_target_{chat['group_id']}"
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
            "🗑 <b>SELECT TARGET TO REMOVE</b>",
            reply_markup=markup,
            parse_mode="HTML"
        )

    # --------------------------------------
    # CONFIRM REMOVE
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("delete_target_")
    )
    def confirm_remove_target(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        try:

            chat_id = int(
                call.data.replace("delete_target_", "", 1)
            )

            remove_target_chat(chat_id)

            bot.answer_callback_query(
                call.id,
                "Target removed successfully!"
            )

            bot.edit_message_text(
                "✅ <b>Target Group / Channel Removed!</b>",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="HTML"
            )

        except Exception:

            logger.exception("Remove target error")

            bot.answer_callback_query(
                call.id,
                "❌ Unable to remove target.",
                show_alert=True
            )

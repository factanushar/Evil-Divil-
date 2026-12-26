# ==========================================
# FORCE JOIN MANAGER
# TARGET GROUP & CHANNEL HANDLERS
# ==========================================

import logging
import re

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
    # ADD TARGET GROUP / CHANNEL BY LINK
    # --------------------------------------

    def normalize_link(text):
        value = (text or "").strip()
        if not value:
            raise ValueError("Link empty hai.")
        if not value.startswith(("https://t.me/", "http://t.me/", "https://telegram.me/", "http://telegram.me/")):
            raise ValueError("Valid Telegram link bhejo (https://t.me/...).")
        return value

    def resolve_public_chat(link):
        # Telegram Bot API getChat accepts public @username links, not private
        # invite links. Private links are resolved from a forwarded channel/group post.
        match = re.search(r"(?:t\.me|telegram\.me)/([A-Za-z0-9_]{5,})(?:\?.*)?$", link)
        if not match or match.group(1).startswith("+") or match.group(1) == "joinchat":
            return None
        return bot.get_chat("@" + match.group(1))

    def save_target_from_chat(message, chat, expected_type, invite_link):
        if expected_type == "channel" and chat.type != "channel":
            bot.send_message(message.chat.id, "❌ Ye link Telegram channel ka nahi hai.")
            return
        if expected_type == "group" and chat.type not in ("group", "supergroup"):
            bot.send_message(message.chat.id, "❌ Ye link Telegram group ka nahi hai.")
            return
        # Bot must be present/admin where Telegram requires it for member checks
        # and restrictions. getChat is also used to validate that this bot can see it.
        try:
            bot.get_chat(chat.id)
        except Exception:
            raise ValueError("Bot is chat ko access nahi kar pa raha. Bot ko us channel/group mein add karo (channel mein admin banao), phir dobara try karo.")
        add_target_chat(
            chat_id=chat.id, chat_name=chat.title or "Unknown",
            username=getattr(chat, "username", None),
            added_by=message.from_user.id, chat_type=chat.type,
            invite_link=invite_link
        )
        bot.send_message(
            message.chat.id,
            "✅ <b>Target added successfully!</b>\n\n"
            f"📌 Name: {chat.title or 'Unknown'}\n"
            f"🔗 Join link: {invite_link}\n"
            f"🆔 Internal ID saved for verification: <code>{chat.id}</code>",
            parse_mode="HTML"
        )

    def start_add_flow(message, expected_type):
        if not is_admin(message.from_user.id):
            return
        try:
            link = normalize_link(message.text)
            chat = resolve_public_chat(link)
            if chat is not None:
                save_target_from_chat(message, chat, expected_type, link)
                return
            prompt = bot.send_message(
                message.chat.id,
                "🔒 <b>PRIVATE LINK DETECTED</b>\n\n"
                "Telegram private invite link se Chat ID directly nahi deta.\n"
                "Ab isi channel/group ka koi normal post yahan <b>forward</b> karo.\n"
                "Bot us forwarded post se internal ID lega aur tumhara diya hua invite link users ko dikhayega.\n\n"
                "⚠️ Bot ko private channel/group mein add karo; channel ke liye admin permission do.",
                parse_mode="HTML"
            )
            bot.register_next_step_handler(prompt, process_forwarded_private_chat, expected_type, link)
        except Exception as error:
            logger.exception("Could not add target %s", expected_type)
            bot.send_message(message.chat.id, f"❌ Add nahi ho paya.\n<code>{str(error)[:350]}</code>", parse_mode="HTML")

    def process_forwarded_private_chat(message, expected_type, link):
        if not is_admin(message.from_user.id):
            return
        chat = getattr(message, "forward_from_chat", None)
        if chat is None:
            origin = getattr(message, "forward_origin", None)
            chat = getattr(origin, "chat", None) if origin else None
        if chat is None:
            bot.send_message(message.chat.id, "❌ Forwarded post ka source identify nahi hua. Original channel/group se post forward karo (copy-paste nahi).")
            return
        try:
            resolved = bot.get_chat(chat.id)
            save_target_from_chat(message, resolved, expected_type, link)
        except Exception as error:
            logger.exception("Private chat link resolution failed")
            bot.send_message(message.chat.id, f"❌ Private chat add nahi hua. Bot ko wahan add/admin karke phir try karo.\n<code>{str(error)[:350]}</code>", parse_mode="HTML")

    @bot.callback_query_handler(func=lambda call: call.data == "add_target_group")
    def add_group_callback(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!", show_alert=True)
            return
        bot.answer_callback_query(call.id)
        msg = bot.send_message(
            call.message.chat.id,
            "👥 <b>ADD TARGET GROUP</b>\n\nSend public/private Telegram group invite link:",
            parse_mode="HTML"
        )
        bot.register_next_step_handler(msg, start_add_flow, "group")

    @bot.callback_query_handler(func=lambda call: call.data == "add_target_channel")
    def add_channel_callback(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!", show_alert=True)
            return
        bot.answer_callback_query(call.id)
        msg = bot.send_message(
            call.message.chat.id,
            "📢 <b>ADD TARGET CHANNEL</b>\n\nSend public/private Telegram channel invite link:",
            parse_mode="HTML"
        )
        bot.register_next_step_handler(msg, start_add_flow, "channel")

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
                f"   ID: <code>{chat['group_id']}</code>\n"
                f"   Link: {chat['invite_link'] or (('https://t.me/' + chat['username']) if chat['username'] else 'Not set')}\n\n"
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

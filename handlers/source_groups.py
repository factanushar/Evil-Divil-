# ==========================================
# SOURCE GROUP MANAGEMENT
# ==========================================

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton
from html import escape
import re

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
    # ADD SOURCE GROUP BY LINK
    # --------------------------------------

    def normalize_group_link(value):
        link = (value or "").strip()
        if not link or not link.startswith(("https://t.me/", "http://t.me/", "https://telegram.me/", "http://telegram.me/")):
            raise ValueError("Valid Telegram group link bhejo (https://t.me/...).")
        return link

    def resolve_public_group(link):
        match = re.search(r"(?:t\.me|telegram\.me)/([A-Za-z0-9_]{5,})(?:\?.*)?$", link)
        if not match or match.group(1) in ("joinchat",) or match.group(1).startswith("+"):
            return None
        return bot.get_chat("@" + match.group(1))

    def save_source_from_chat(message, chat, invite_link):
        if chat.type not in ("group", "supergroup"):
            raise ValueError("यह Telegram Group या Supergroup link नहीं है।")

        # The bot must already be a member so it can receive new-member updates.
        me = bot.get_me()
        bot_member = bot.get_chat_member(chat.id, me.id)
        if getattr(bot_member, "status", "left") in ("left", "kicked"):
            raise ValueError("पहले bot को इस private/public group में add करो, फिर link दोबारा भेजो।")

        group_name = chat.title or "Unknown Group"
        add_source_group(
            chat.id, group_name, getattr(chat, "username", None),
            message.from_user.id, None
        )
        bot.send_message(
            message.chat.id,
            "✅ <b>Source Group Added!</b>\n\n"
            f"📌 Name: {escape(group_name)}\n"
            f"🆔 ID: <code>{chat.id}</code>\n"
            f"🔗 Group Link: {escape(invite_link)}",
            parse_mode="HTML"
        )

    def start_add_source(message):
        if not is_admin(message.from_user.id):
            return
        try:
            link = normalize_group_link(message.text)
            chat = resolve_public_group(link)
            if chat is not None:
                save_source_from_chat(message, chat, link)
                return

            prompt = bot.send_message(
                message.chat.id,
                "🔒 <b>PRIVATE GROUP LINK DETECTED</b>\n\n"
                "Private invite link se Telegram सीधे Group ID नहीं देता।\n"
                "पहले bot को उस group में add करो, फिर उसी group का कोई message यहाँ <b>forward</b> करो।\n"
                "Forwarded message से group identify करके add कर दूँगा।",
                parse_mode="HTML"
            )
            bot.register_next_step_handler(prompt, process_private_source_forward, link)
        except Exception as error:
            bot.send_message(
                message.chat.id,
                "❌ Source Group add नहीं हो पाया।\n\n"
                f"<code>{escape(str(error)[:400])}</code>",
                parse_mode="HTML"
            )

    def process_private_source_forward(message, invite_link):
        if not is_admin(message.from_user.id):
            return
        chat = getattr(message, "forward_from_chat", None)
        if chat is None:
            origin = getattr(message, "forward_origin", None)
            chat = getattr(origin, "chat", None) if origin else None
        if chat is None:
            bot.send_message(
                message.chat.id,
                "❌ Group identify नहीं हुआ। Original private group से message forward करो; copy-paste मत करो।"
            )
            return
        try:
            resolved = bot.get_chat(chat.id)
            save_source_from_chat(message, resolved, invite_link)
        except Exception as error:
            bot.send_message(
                message.chat.id,
                "❌ Private Source Group add नहीं हो पाया।\n\n"
                f"<code>{escape(str(error)[:400])}</code>",
                parse_mode="HTML"
            )

    @bot.callback_query_handler(
        func=lambda call: call.data in ["add_source_group", "source_add"]
    )
    def add_source_callback(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!")
            return
        bot.answer_callback_query(call.id)
        msg = bot.send_message(
            call.message.chat.id,
            "➕ <b>ADD SOURCE GROUP</b>\n\n"
            "Public या Private Telegram Group का invite link भेजो।\n"
            "Public: <code>https://t.me/groupname</code>\n"
            "Private: <code>https://t.me/+invitecode</code>\n\n"
            "Private group के लिए bot को group में add करके उसका कोई message forward करना होगा।",
            parse_mode="HTML"
        )
        bot.register_next_step_handler(msg, start_add_source)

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

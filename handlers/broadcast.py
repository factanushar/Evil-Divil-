# ==========================================
# FORCE JOIN MANAGER
# BROADCAST SYSTEM
# ==========================================

import logging
import time
import threading

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS

from database.database import get_broadcast_users

logger = logging.getLogger(__name__)

# Pending broadcasts: one per admin
PENDING_BROADCASTS = {}

# Prevent duplicate confirmation
BROADCAST_LOCK = threading.Lock()


# ==========================================
# ADMIN CHECK
# ==========================================

def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


# ==========================================
# START BROADCAST
# ==========================================

def start_broadcast(bot, chat_id, admin_id):

    if not is_admin(admin_id):
        return

    msg = bot.send_message(
        chat_id,
        "📢 <b>BROADCAST PANEL</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "Send the message you want to broadcast.\n\n"
        "You can use HTML formatting.\n\n"
        "❌ Send /cancel to cancel.",
        parse_mode="HTML"
    )

    bot.register_next_step_handler(
        msg,
        receive_broadcast,
        bot,
        admin_id
    )


# ==========================================
# RECEIVE BROADCAST MESSAGE
# ==========================================

def receive_broadcast(message, bot, admin_id):

    if not is_admin(message.from_user.id):
        return

    if message.from_user.id != admin_id:
        return

    if message.content_type != "text":

        msg = bot.send_message(
            message.chat.id,
            "❌ Currently, only text broadcasts are supported.\n\n"
            "Please send a text message or /cancel."
        )

        bot.register_next_step_handler(
            msg,
            receive_broadcast,
            bot,
            admin_id
        )
        return

    broadcast_text = message.text.strip()

    if broadcast_text.lower() == "/cancel":

        bot.send_message(
            message.chat.id,
            "❌ Broadcast cancelled."
        )
        return

    if not broadcast_text:

        msg = bot.send_message(
            message.chat.id,
            "❌ Message cannot be empty. Send again or /cancel."
        )

        bot.register_next_step_handler(
            msg,
            receive_broadcast,
            bot,
            admin_id
        )
        return

    try:
        users = get_broadcast_users()
    except Exception:

        logger.exception("Unable to fetch broadcast users")

        bot.send_message(
            message.chat.id,
            "❌ Unable to fetch users from database."
        )
        return

    if not users:

        bot.send_message(
            message.chat.id,
            "📭 <b>No Broadcast Users Found</b>\n\n"
            "Users must first open the bot privately and send /start.",
            parse_mode="HTML"
        )
        return

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "✅ Confirm Broadcast",
            callback_data="broadcast_confirm"
        ),
        InlineKeyboardButton(
            "❌ Cancel",
            callback_data="broadcast_cancel"
        )
    )

    PENDING_BROADCASTS[admin_id] = {
        "text": broadcast_text,
        "admin_id": admin_id,
        "chat_id": message.chat.id,
        "user_count": len(users)
    }

    # Escape user-provided text in the preview so ordinary messages containing
    # &, <, > or unmatched HTML cannot break the admin panel.
    from html import escape as html_escape
    preview = (
        "📢 <b>BROADCAST PREVIEW</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"{html_escape(broadcast_text)}\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👥 Recipients: <b>{len(users)}</b>\n\n"
        "Do you want to send this broadcast?"
    )

    try:

        bot.send_message(
            message.chat.id,
            preview,
            reply_markup=markup,
            parse_mode="HTML"
        )

    except Exception:

        logger.exception("Broadcast preview error")

        PENDING_BROADCASTS.pop(admin_id, None)

        bot.send_message(
            message.chat.id,
            "❌ Preview failed. Check your HTML formatting."
        )


# ==========================================
# SEND BROADCAST
# ==========================================

def send_broadcast(bot, admin_id):

    if not BROADCAST_LOCK.acquire(blocking=False):

        bot.send_message(
            admin_id,
            "⚠️ Another broadcast is already running."
        )
        return

    try:

        pending = PENDING_BROADCASTS.pop(admin_id, None)

        if not pending:
            bot.send_message(
                admin_id,
                "⚠️ No pending broadcast found."
            )
            return

        broadcast_text = pending["text"]

        try:
            users = get_broadcast_users()
        except Exception:

            logger.exception("Broadcast user query failed")

            bot.send_message(
                admin_id,
                "❌ Unable to fetch broadcast users."
            )
            return

        if not users:

            bot.send_message(
                admin_id,
                "📭 No private users found for broadcasting."
            )
            return

        status = bot.send_message(
            admin_id,
            "⏳ <b>Broadcast Started...</b>\n\n"
            f"👥 Total Users: {len(users)}",
            parse_mode="HTML"
        )

        sent = 0
        failed = 0

        for user_id in users:

            try:

                try:
                    bot.send_message(
                        user_id,
                        broadcast_text,
                        parse_mode="HTML"
                    )
                except Exception as parse_error:
                    # Plain-text fallback keeps broadcasts working when the
                    # submitted text is not valid Telegram HTML.
                    if "parse" not in str(parse_error).lower() and "entity" not in str(parse_error).lower():
                        raise
                    bot.send_message(user_id, broadcast_text)

                sent += 1

            except Exception as error:

                failed += 1

                logger.warning(
                    "Broadcast failed for user %s: %s",
                    user_id,
                    error
                )

            # Avoid sending requests too quickly
            time.sleep(0.05)

        result = (
            "✅ <b>BROADCAST COMPLETED</b>\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            f"👥 Total Users: <b>{len(users)}</b>\n"
            f"✅ Successfully Sent: <b>{sent}</b>\n"
            f"❌ Failed: <b>{failed}</b>\n\n"
            "━━━━━━━━━━━━━━━━━━"
        )

        bot.edit_message_text(
            result,
            status.chat.id,
            status.message_id,
            parse_mode="HTML"
        )

    except Exception:

        logger.exception("Broadcast execution error")

        bot.send_message(
            admin_id,
            "❌ Broadcast stopped due to an unexpected error."
        )

    finally:

        BROADCAST_LOCK.release()


# ==========================================
# REGISTER BROADCAST HANDLERS
# ==========================================

def register_broadcast_handlers(bot):

    # --------------------------------------
    # OPTIONAL /broadcast COMMAND
    # --------------------------------------

    @bot.message_handler(commands=["broadcast"])
    def broadcast_command(message):

        if not is_admin(message.from_user.id):

            bot.reply_to(
                message,
                "⛔ You are not authorized."
            )
            return

        start_broadcast(
            bot,
            message.chat.id,
            message.from_user.id
        )

    # --------------------------------------
    # CONFIRM / CANCEL CALLBACKS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data in (
            "broadcast_confirm",
            "broadcast_cancel"
        )
    )
    def broadcast_callback(call):

        admin_id = call.from_user.id

        if not is_admin(admin_id):

            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        pending = PENDING_BROADCASTS.get(admin_id)

        if not pending:

            bot.answer_callback_query(
                call.id,
                "No pending broadcast found.",
                show_alert=True
            )
            return

        if call.data == "broadcast_cancel":

            PENDING_BROADCASTS.pop(admin_id, None)

            bot.answer_callback_query(
                call.id,
                "Broadcast cancelled."
            )

            bot.edit_message_text(
                "❌ <b>Broadcast Cancelled</b>",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="HTML"
            )

            return

        bot.answer_callback_query(
            call.id,
            "Broadcast started!"
        )

        try:

            bot.edit_message_text(
                "⏳ <b>Broadcast is starting...</b>",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="HTML"
            )

        except Exception:
            pass

        send_broadcast(bot, admin_id)

# ==========================================
# FORCE JOIN MANAGER
# ADMIN PANEL HANDLERS
# ==========================================

import logging

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS

from keyboards.admin_keyboard import (
    admin_main_keyboard,
    target_group_keyboard,
    source_group_keyboard,
    user_management_keyboard,
    restricted_users_keyboard,
    backup_keyboard
)

from database.database import get_database_statistics

from handlers.broadcast import start_broadcast

logger = logging.getLogger(__name__)


# ==========================================
# ADMIN CHECK
# ==========================================

def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


# ==========================================
# ADMIN PANEL
# ==========================================

def show_admin_panel(bot, chat_id):

    text = (
        "👑 <b>ADMIN CONTROL PANEL</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "Welcome to Force Join Manager!\n\n"
        "Select an option below:"
    )

    bot.send_message(
        chat_id,
        text,
        reply_markup=admin_main_keyboard(),
        parse_mode="HTML"
    )


# ==========================================
# REGISTER ADMIN HANDLERS
# ==========================================

def register_admin_handlers(bot):

    # --------------------------------------
    # /admin COMMAND
    # --------------------------------------

    @bot.message_handler(commands=["admin"])
    def admin_command(message):

        if not is_admin(message.from_user.id):
            bot.reply_to(
                message,
                "⛔ You are not authorized."
            )
            return

        show_admin_panel(
            bot,
            message.chat.id
        )

    # --------------------------------------
    # ADMIN CALLBACKS
    # --------------------------------------

    @bot.callback_query_handler(
        func=lambda call: call.data.startswith("admin_")
    )
    def admin_callbacks(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!",
                show_alert=True
            )
            return

        data = call.data

        try:

            bot.answer_callback_query(call.id)

            # MAIN MENU
            if data == "admin_home":

                bot.edit_message_text(
                    "👑 <b>ADMIN CONTROL PANEL</b>\n\n"
                    "Select an option below:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=admin_main_keyboard(),
                    parse_mode="HTML"
                )

            # TARGET MANAGEMENT
            elif data == "admin_target_groups":

                bot.edit_message_text(
                    "🎯 <b>TARGET MANAGEMENT</b>\n\n"
                    "Manage your target groups and channels:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=target_group_keyboard(),
                    parse_mode="HTML"
                )

            # SOURCE GROUPS
            elif data == "admin_source_groups":

                bot.edit_message_text(
                    "🔗 <b>SOURCE GROUP MANAGEMENT</b>\n\n"
                    "Manage your source groups:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=source_group_keyboard(),
                    parse_mode="HTML"
                )

            # USER MANAGEMENT
            elif data == "admin_users":

                bot.edit_message_text(
                    "👤 <b>USER MANAGEMENT</b>\n\n"
                    "Manage registered users:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=user_management_keyboard(),
                    parse_mode="HTML"
                )

            # RESTRICTION MANAGEMENT
            elif data == "admin_restricted":

                bot.edit_message_text(
                    "🚫 <b>RESTRICTION MANAGEMENT</b>\n\n"
                    "Manage restricted users:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=restricted_users_keyboard(),
                    parse_mode="HTML"
                )

            # STATISTICS
            elif data == "admin_statistics":

                stats = get_database_statistics()

                text = (
                    "📊 <b>BOT STATISTICS</b>\n"
                    "━━━━━━━━━━━━━━━━━━\n\n"
                    f"🎯 Target Groups: <b>{stats.get('target_groups', 0)}</b>\n"
                    f"📢 Target Channels: <b>{stats.get('target_channels', 0)}</b>\n"
                    f"🔗 Source Groups: <b>{stats.get('source_groups', 0)}</b>\n\n"
                    f"👤 Total Users: <b>{stats.get('users', 0)}</b>\n"
                    f"💬 Private Users: <b>{stats.get('private_users', 0)}</b>\n"
                    f"✅ Verified Users: <b>{stats.get('verified_users', 0)}</b>\n"
                    f"🚫 Restricted Users: <b>{stats.get('restricted_users', 0)}</b>\n\n"
                    f"📝 Verification History: <b>{stats.get('verification_history', 0)}</b>\n"
                    f"💾 Backup Records: <b>{stats.get('backup_records', 0)}</b>\n"
                    "━━━━━━━━━━━━━━━━━━"
                )

                markup = InlineKeyboardMarkup(row_width=2)

                markup.add(
                    InlineKeyboardButton(
                        "🔄 Refresh",
                        callback_data="admin_statistics"
                    ),
                    InlineKeyboardButton(
                        "🔙 Main Menu",
                        callback_data="admin_home"
                    )
                )

                try:
                    bot.edit_message_text(
                        text,
                        call.message.chat.id,
                        call.message.message_id,
                        reply_markup=markup,
                        parse_mode="HTML"
                    )
                except Exception as edit_error:
                    # A no-change refresh is normal; Telegram reports it as an API error.
                    if "message is not modified" not in str(edit_error).lower():
                        raise

            # BACKUP & RECOVERY
            elif data == "admin_backup":

                bot.edit_message_text(
                    "💾 <b>BACKUP & RECOVERY</b>\n"
                    "━━━━━━━━━━━━━━━━━━\n\n"
                    "Select an option:\n\n"
                    "💾 Create Manual Backup\n"
                    "♻️ Manual Recovery\n\n"
                    "🕛 Automatic Backup: Daily at 12:00 AM (IST)",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=backup_keyboard(),
                    parse_mode="HTML"
                )

            # BROADCAST
            elif data == "admin_broadcast":

                start_broadcast(
                    bot,
                    call.message.chat.id,
                    call.from_user.id
                )

        except Exception:

            logger.exception(
                "Admin callback error: %s",
                data
            )

            try:
                bot.send_message(
                    call.message.chat.id,
                    "❌ Something went wrong. Please check bot logs."
                )
            except Exception:
                pass

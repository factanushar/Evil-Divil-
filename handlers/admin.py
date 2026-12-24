# ==========================================
# FORCE JOIN MANAGER BOT
# ADMIN HANDLER
# ==========================================

import logging

from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from configuration import MAIN_ADMIN_IDS

from keyboards.admin_keyboard import (
    admin_main_keyboard,
    target_group_keyboard,
    channel_keyboard,
    required_group_keyboard,
    source_group_keyboard,
    user_management_keyboard,
    restricted_users_keyboard,
    backup_keyboard,
    recovery_keyboard
)

from database.database import get_database_statistics

logger = logging.getLogger(__name__)


# ==========================================
# ADMIN CHECK
# ==========================================

def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


# ==========================================
# ADMIN HOME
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
# ADMIN COMMAND
# ==========================================

def register_admin_handlers(bot):

    @bot.message_handler(commands=["admin"])
    def admin_command(message):

        if not is_admin(message.from_user.id):
            bot.reply_to(message, "⛔ You are not authorized.")
            return

        show_admin_panel(bot, message.chat.id)


    # ======================================
    # ADMIN CALLBACKS
    # ======================================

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

            # ADMIN HOME
            if data == "admin_home":

                bot.edit_message_text(
                    "👑 <b>ADMIN CONTROL PANEL</b>\n\nSelect an option:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=admin_main_keyboard(),
                    parse_mode="HTML"
                )

            # TARGET GROUPS
            elif data == "admin_target_groups":

                bot.edit_message_text(
                    "🎯 <b>TARGET GROUP MANAGEMENT</b>\n\n"
                    "Manage your target groups here.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=target_group_keyboard(),
                    parse_mode="HTML"
                )

            # CHANNELS
            elif data == "admin_channels":

                bot.edit_message_text(
                    "📢 <b>CHANNEL MANAGEMENT</b>\n\n"
                    "Manage required channels here.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=channel_keyboard(),
                    parse_mode="HTML"
                )

            # REQUIRED GROUPS
            elif data == "admin_groups":

                bot.edit_message_text(
                    "👥 <b>REQUIRED GROUP MANAGEMENT</b>\n\n"
                    "Manage required groups here.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=required_group_keyboard(),
                    parse_mode="HTML"
                )

            # SOURCE GROUPS
            elif data == "admin_source_groups":

                bot.edit_message_text(
                    "📥 <b>SOURCE GROUP MANAGEMENT</b>\n\n"
                    "Manage source groups and member tracking.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=source_group_keyboard(),
                    parse_mode="HTML"
                )

            # USERS
            elif data == "admin_users":

                bot.edit_message_text(
                    "👤 <b>USER MANAGEMENT</b>\n\n"
                    "Manage registered users.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=user_management_keyboard(),
                    parse_mode="HTML"
                )

            # RESTRICTED USERS
            elif data == "admin_restricted":

                bot.edit_message_text(
                    "🚫 <b>RESTRICTED USERS</b>\n\n"
                    "Manage restricted members.",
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
                    f"🎯 Target Groups: {stats.get('target_groups', 0)}\n"
                    f"📢 Channels: {stats.get('required_channels', 0)}\n"
                    f"👥 Required Groups: {stats.get('required_groups', 0)}\n"
                    f"📥 Source Groups: {stats.get('source_groups', 0)}\n\n"
                    f"👤 Total Users: {stats.get('users', 0)}\n"
                    f"✅ Verified Users: {stats.get('verified_users', 0)}\n"
                    f"🚫 Restricted Users: {stats.get('restricted_users', 0)}\n"
                    f"🔄 Total Verifications: {stats.get('verification_history', 0)}"
                )

                markup = InlineKeyboardMarkup()

                markup.add(
                    InlineKeyboardButton(
                        "🔄 Refresh",
                        callback_data="admin_statistics"
                    )
                )

                markup.add(
                    InlineKeyboardButton(
                        "🔙 Back",
                        callback_data="admin_home"
                    )
                )

                bot.edit_message_text(
                    text,
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=markup,
                    parse_mode="HTML"
                )

            # MANUAL BACKUP
            elif data == "admin_backup":

                bot.edit_message_text(
                    "💾 <b>DATABASE BACKUP</b>\n\n"
                    "Generate a manual database backup.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=backup_keyboard(),
                    parse_mode="HTML"
                )

            # MANUAL RECOVERY
            elif data == "admin_recovery":

                bot.edit_message_text(
                    "♻️ <b>DATABASE RECOVERY</b>\n\n"
                    "Restore your database from a backup.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=recovery_keyboard(),
                    parse_mode="HTML"
                )

            # BROADCAST
            elif data == "admin_broadcast":

                bot.send_message(
                    call.message.chat.id,
                    "📢 <b>Broadcast Panel</b>\n\n"
                    "Send your broadcast using the /broadcast command.",
                    parse_mode="HTML"
                )

        except Exception:
            logger.exception("Admin callback error: %s", data)

            bot.send_message(
                call.message.chat.id,
                "❌ Something went wrong. Please check bot logs."
            )


# ==========================================
# END ADMIN HANDLER
# ==========================================

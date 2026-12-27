# ==========================================
# STATISTICS DASHBOARD
# ==========================================

import logging
from html import escape

from configuration import MAIN_ADMIN_IDS
from database.database import get_database_statistics
from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton

logger = logging.getLogger(__name__)


def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


def build_statistics_text(stats):
    return (
        "📊 <b>BOT STATISTICS DASHBOARD</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "👥 <b>USER STATISTICS</b>\n"
        f"• Total Users: <b>{stats.get('users', 0)}</b>\n"
        f"• Private Users: <b>{stats.get('private_users', 0)}</b>\n"
        f"• Verified Users: <b>{stats.get('verified_users', 0)}</b>\n"
        f"• Restricted Records: <b>{stats.get('restricted_users', 0)}</b>\n\n"
        "🎯 <b>TARGET MANAGEMENT</b>\n"
        f"• Target Groups: <b>{stats.get('target_groups', 0)}</b>\n"
        f"• Target Channels: <b>{stats.get('target_channels', 0)}</b>\n"
        f"• Source Groups: <b>{stats.get('source_groups', 0)}</b>\n\n"
        "📁 <b>DATABASE</b>\n"
        f"• Verification History: <b>{stats.get('verification_history', 0)}</b>\n"
        f"• Backup Records: <b>{stats.get('backup_records', 0)}</b>"
    )


def statistics_keyboard():
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton("🔄 Refresh Statistics", callback_data="refresh_statistics"))
    markup.add(InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_home"))
    return markup


def register_statistics_handlers(bot):
    @bot.callback_query_handler(func=lambda call: call.data == "refresh_statistics")
    def refresh_statistics(call):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔ Access Denied!", show_alert=True)
            return

        try:
            stats = get_database_statistics()
            try:
                bot.edit_message_text(
                    build_statistics_text(stats),
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=statistics_keyboard(),
                    parse_mode="HTML"
                )
            except Exception as edit_error:
                # Telegram raises this when Refresh is pressed but values did not change.
                if "message is not modified" not in str(edit_error).lower():
                    raise
            bot.answer_callback_query(call.id, "📊 Statistics refreshed!")
        except Exception as error:
            logger.exception("Statistics refresh failed")
            bot.answer_callback_query(call.id, "Unable to refresh statistics.", show_alert=True)
            try:
                bot.send_message(
                    call.message.chat.id,
                    "❌ Statistics load nahi ho paayi.\n"
                    f"<code>{escape(str(error)[:350])}</code>",
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not send statistics error to admin")

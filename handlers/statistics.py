# ==========================================
# STATISTICS DASHBOARD
# ==========================================

from html import escape

from configuration import MAIN_ADMIN_ID
from database.database import get_database_statistics


def is_admin(user_id):
    return user_id == MAIN_ADMIN_ID


def register_statistics_handlers(bot):

    @bot.callback_query_handler(
        func=lambda call: call.data == "refresh_statistics"
    )
    def refresh_statistics(call):

        if not is_admin(call.from_user.id):
            bot.answer_callback_query(
                call.id,
                "⛔ Access Denied!"
            )
            return

        bot.answer_callback_query(
            call.id,
            "📊 Statistics Updated!"
        )

        try:
            stats = get_database_statistics()

            text = (
                "📊 <b>BOT STATISTICS DASHBOARD</b>\n\n"

                "👥 <b>USER STATISTICS</b>\n"
                f"• Total Users: <b>{stats.get('users', 0)}</b>\n"
                f"• Verified Users: <b>{stats.get('verified_users', 0)}</b>\n"
                f"• Restricted Users: <b>{stats.get('restricted_users', 0)}</b>\n\n"

                "📌 <b>GROUP STATISTICS</b>\n"
                f"• Target Groups: <b>{stats.get('target_groups', 0)}</b>\n"
                f"• Source Groups: <b>{stats.get('source_groups', 0)}</b>\n\n"

                "🔐 <b>FORCE JOIN STATISTICS</b>\n"
                f"• Required Channels: <b>{stats.get('required_channels', 0)}</b>\n"
                f"• Required Groups: <b>{stats.get('required_groups', 0)}</b>\n\n"

                "📁 <b>DATABASE STATISTICS</b>\n"
                f"• Verification Records: <b>{stats.get('verification_history', 0)}</b>\n"
                f"• Backup Records: <b>{stats.get('backup_records', 0)}</b>\n"
            )

            from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

            markup = InlineKeyboardMarkup()

            markup.add(
                InlineKeyboardButton(
                    "🔄 Refresh Statistics",
                    callback_data="refresh_statistics"
                )
            )

            markup.add(
                InlineKeyboardButton(
                    "🔙 Admin Panel",
                    callback_data="admin_home"
                )
            )

            bot.edit_message_text(
                text,
                call.message.chat.id,
                call.message.message_id,
                reply_markup=markup
            )

        except Exception as error:

            bot.send_message(
                call.message.chat.id,
                "❌ Statistics load नहीं हो पाईं।\n\n"
                f"<code>{escape(str(error)[:400])}</code>"
            )

# ==========================================
# FORCE JOIN MANAGER BOT
# ADMIN KEYBOARDS
# ==========================================

from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton


# ==========================================
# MAIN ADMIN PANEL
# ==========================================

def admin_main_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "🎯 Target Groups",
            callback_data="admin_target_groups"
        ),
        InlineKeyboardButton(
            "📢 Manage Channels",
            callback_data="admin_channels"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "👥 Manage Groups",
            callback_data="admin_groups"
        ),
        InlineKeyboardButton(
            "📥 Source Groups",
            callback_data="admin_source_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "👤 User Management",
            callback_data="admin_users"
        ),
        InlineKeyboardButton(
            "🚫 Restricted Users",
            callback_data="admin_restricted"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "📊 Statistics",
            callback_data="admin_statistics"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "💾 Manual Backup",
            callback_data="admin_backup"
        ),
        InlineKeyboardButton(
            "♻️ Manual Recovery",
            callback_data="admin_recovery"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "📢 Broadcast",
            callback_data="admin_broadcast"
        )
    )

    return markup


# ==========================================
# TARGET GROUP KEYBOARD
# ==========================================

def target_group_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Target Group",
            callback_data="add_target_group"
        ),
        InlineKeyboardButton(
            "📋 All Target Groups",
            callback_data="list_target_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🗑 Remove Target Group",
            callback_data="remove_target_group"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# CHANNEL KEYBOARD
# ==========================================

def channel_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Channel",
            callback_data="add_channel"
        ),
        InlineKeyboardButton(
            "📋 All Channels",
            callback_data="list_channels"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🗑 Remove Channel",
            callback_data="remove_channel"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# REQUIRED GROUP KEYBOARD
# ==========================================

def required_group_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Required Group",
            callback_data="add_required_group"
        ),
        InlineKeyboardButton(
            "📋 All Required Groups",
            callback_data="list_required_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🗑 Remove Required Group",
            callback_data="remove_required_group"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# SOURCE GROUP KEYBOARD
# ==========================================

def source_group_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Source Group",
            callback_data="add_source_group"
        ),
        InlineKeyboardButton(
            "📋 All Source Groups",
            callback_data="list_source_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔍 Member Tracking",
            callback_data="source_member_tracking"
        ),
        InlineKeyboardButton(
            "📊 Group Statistics",
            callback_data="source_statistics"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🗑 Remove Source Group",
            callback_data="remove_source_group"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# USER MANAGEMENT KEYBOARD
# ==========================================

def user_management_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "👥 Total Users",
            callback_data="total_users"
        ),
        InlineKeyboardButton(
            "✅ Verified Users",
            callback_data="verified_users"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔍 Search User",
            callback_data="search_user"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# RESTRICTED USERS KEYBOARD
# ==========================================

def restricted_users_keyboard():

    markup = InlineKeyboardMarkup(row_width=1)

    markup.add(
        InlineKeyboardButton(
            "📋 View Restricted Users",
            callback_data="list_restricted_users"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔍 Search Restricted User",
            callback_data="search_restricted_user"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔓 Manual Unrestrict",
            callback_data="manual_unrestrict"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# BACKUP KEYBOARD
# ==========================================

def backup_keyboard():

    markup = InlineKeyboardMarkup(row_width=1)

    markup.add(
        InlineKeyboardButton(
            "💾 Generate Database Backup",
            callback_data="generate_backup"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# RECOVERY KEYBOARD
# ==========================================

def recovery_keyboard():

    markup = InlineKeyboardMarkup(row_width=1)

    markup.add(
        InlineKeyboardButton(
            "♻️ Restore Database",
            callback_data="restore_database"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Back",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# CONFIRMATION KEYBOARD
# ==========================================

def confirmation_keyboard(action):

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "✅ Confirm",
            callback_data=f"confirm_{action}"
        ),
        InlineKeyboardButton(
            "❌ Cancel",
            callback_data="cancel_action"
        )
    )

    return markup


# ==========================================
# END ADMIN KEYBOARDS
# ==========================================

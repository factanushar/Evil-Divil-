# ==========================================
# FORCE JOIN MANAGER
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
            "🎯 Target Management",
            callback_data="admin_target_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔗 Source Groups",
            callback_data="admin_source_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "👤 User Management",
            callback_data="admin_users"
        ),
        InlineKeyboardButton(
            "🚫 Restriction Management",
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
            "📢 Broadcast",
            callback_data="admin_broadcast"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "💾 Backup & Recovery",
            callback_data="admin_backup"
        )
    )

    return markup


# ==========================================
# TARGET MANAGEMENT
# ==========================================

def target_group_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Target Group",
            callback_data="add_target_group"
        ),
        InlineKeyboardButton(
            "➕ Add Target Channel",
            callback_data="add_target_channel"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "📋 All Targets",
            callback_data="list_target_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🗑 Remove Target",
            callback_data="remove_target_group"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# SOURCE GROUPS
# ==========================================

def source_group_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Source Group",
            callback_data="add_source_group"
        ),
        InlineKeyboardButton(
            "📋 List Source Groups",
            callback_data="list_source_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "📊 Tracking Statistics",
            callback_data="source_group_stats"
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
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# USER MANAGEMENT
# ==========================================

def user_management_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "🔍 Search User",
            callback_data="search_user"
        ),
        InlineKeyboardButton(
            "📋 All Users",
            callback_data="list_users"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# RESTRICTION MANAGEMENT
# ==========================================

def restricted_users_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "🚫 Manual Restrict",
            callback_data="manual_restrict"
        ),
        InlineKeyboardButton(
            "✅ Manual Unrestrict",
            callback_data="manual_unrestrict"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "📋 Restricted Users",
            callback_data="list_restricted_users"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔍 Search User",
            callback_data="search_restricted_user"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# BACKUP & RECOVERY
# ==========================================

def backup_keyboard():

    markup = InlineKeyboardMarkup(row_width=1)

    markup.add(
        InlineKeyboardButton(
            "🔄 Automatic Backup Settings",
            callback_data="auto_backup_settings"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "💾 Create Manual Backup",
            callback_data="create_backup"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "♻️ Manual Recovery",
            callback_data="restore_database"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# RECOVERY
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
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# CONFIRMATION KEYBOARD
# ==========================================

def confirmation_keyboard(
    confirm_callback,
    cancel_callback
):

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "✅ Confirm",
            callback_data=confirm_callback
        ),
        InlineKeyboardButton(
            "❌ Cancel",
            callback_data=cancel_callback
        )
    )

    return markup

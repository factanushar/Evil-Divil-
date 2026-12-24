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
            "🎯 Target Groups & Channels",
            callback_data="admin_target_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "📢 Required Channels",
            callback_data="admin_channels"
        ),
        InlineKeyboardButton(
            "👥 Required Groups",
            callback_data="admin_groups"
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
            "📢 Broadcast",
            callback_data="admin_broadcast"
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

    return markup


# ==========================================
# TARGET GROUPS & CHANNELS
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
# REQUIRED CHANNELS
# ==========================================

def channel_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Channel",
            callback_data="add_channel"
        ),
        InlineKeyboardButton(
            "📋 List Channels",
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
            "🔙 Main Menu",
            callback_data="admin_home"
        )
    )

    return markup


# ==========================================
# REQUIRED GROUPS
# ==========================================

def required_group_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "➕ Add Group",
            callback_data="add_required_group"
        ),
        InlineKeyboardButton(
            "📋 List Groups",
            callback_data="list_required_groups"
        )
    )

    markup.add(
        InlineKeyboardButton(
            "🗑 Remove Group",
            callback_data="remove_required_group"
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
# RESTRICTED USERS
# ==========================================

def restricted_users_keyboard():

    markup = InlineKeyboardMarkup(row_width=2)

    markup.add(
        InlineKeyboardButton(
            "📋 Restricted List",
            callback_data="list_restricted_users"
        ),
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
# BACKUP
# ==========================================

def backup_keyboard():

    markup = InlineKeyboardMarkup(row_width=1)

    markup.add(
        InlineKeyboardButton(
            "💾 Create Backup Now",
            callback_data="create_backup"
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

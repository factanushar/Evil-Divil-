# ==========================================
# FORCE JOIN MANAGER BOT
# USER KEYBOARDS
# ==========================================

from telebot.types import InlineKeyboardMarkup
from keyboards.button_styles import InlineKeyboardButton


# ==========================================
# VERIFICATION KEYBOARD
# ==========================================

def verification_keyboard():

    markup = InlineKeyboardMarkup()

    markup.add(
        InlineKeyboardButton(
            "🔐 VERIFY NOW",
            callback_data="verify_membership",
            style="success"
        )
    )

    return markup


# ==========================================
# REQUIRED CHANNELS KEYBOARD
# ==========================================

def channels_keyboard(channels):

    markup = InlineKeyboardMarkup(row_width=1)

    for channel in channels:

        markup.add(
            InlineKeyboardButton(
                f"📢 {channel['channel_name']}",
                url=channel['invite_link']
            )
        )

    return markup


# ==========================================
# REQUIRED GROUPS KEYBOARD
# ==========================================

def groups_keyboard(groups):

    markup = InlineKeyboardMarkup(row_width=1)

    for group in groups:

        markup.add(
            InlineKeyboardButton(
                f"👥 {group['group_name']}",
                url=group['invite_link']
            )
        )

    return markup


# ==========================================
# COMPLETE JOIN KEYBOARD
# ==========================================

def complete_join_keyboard(channels, groups):

    markup = InlineKeyboardMarkup(row_width=1)

    for channel in channels:

        markup.add(
            InlineKeyboardButton(
                f"📢 {channel['channel_name']}",
                url=channel['invite_link']
            )
        )

    for group in groups:

        markup.add(
            InlineKeyboardButton(
                f"👥 {group['group_name']}",
                url=group['invite_link']
            )
        )

    markup.add(
        InlineKeyboardButton(
            "✅ VERIFY MEMBERSHIP",
            callback_data="verify_membership",
            style="success"
        )
    )

    return markup


# ==========================================
# VERIFICATION SUCCESS
# ==========================================

def success_keyboard():

    markup = InlineKeyboardMarkup()

    markup.add(
        InlineKeyboardButton(
            "✅ VERIFIED",
            callback_data="verification_completed"
        )
    )

    return markup


# ==========================================
# END USER KEYBOARDS
# ==========================================

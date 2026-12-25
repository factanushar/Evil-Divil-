# ==========================================
# FORCE JOIN MANAGER
# VERIFICATION HANDLER
# ==========================================

import logging
import sqlite3

from html import escape

from telebot.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ChatPermissions
)

from configuration import (
    MAIN_ADMIN_IDS,
    DATABASE_FILE,
    AUTO_RESTRICT,
    AUTO_UNRESTRICT
)

from database.database import (
    get_target_channels,
    get_target_groups,
    get_source_groups,
    save_user,
    update_user_status
)

logger = logging.getLogger(__name__)


# ==========================================
# ADMIN CHECK
# ==========================================

def is_admin(user_id):
    return user_id in MAIN_ADMIN_IDS


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    return conn


# ==========================================
# PERMISSIONS
# ==========================================

def restricted_permissions():
    return ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False
    )


def unrestricted_permissions():
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True
    )


# ==========================================
# TARGET CHANNELS
# ==========================================

def get_compulsory_channels():
    return get_target_channels()


# ==========================================
# MEMBERSHIP CHECK
# ==========================================

def check_channel_membership(bot, user_id, channel_id):

    try:
        member = bot.get_chat_member(
            channel_id,
            user_id
        )

        return member.status in (
            "member",
            "administrator",
            "creator"
        ) or (
            member.status == "restricted"
            and getattr(member, "is_member", False)
        )

    except Exception as error:

        logger.warning(
            "Membership check failed: %s | %s",
            channel_id,
            error
        )

        return False


# ==========================================
# CHANNEL KEYBOARD
# ==========================================

def get_verification_keyboard(channels):

    markup = InlineKeyboardMarkup(row_width=1)

    for channel in channels:

        username = channel["username"]
        channel_name = channel["group_name"]

        if username:

            link = f"https://t.me/{username.lstrip('@')}"

            markup.add(
                InlineKeyboardButton(
                    f"📢 {channel_name}",
                    url=link
                )
            )

    markup.add(
        InlineKeyboardButton(
            "🔐 VERIFY NOW",
            callback_data="verify_membership"
        )
    )

    return markup


# ==========================================
# RESTRICT USER
# ==========================================

def restrict_user(bot, group_id, user_id):

    try:

        bot.restrict_chat_member(
            group_id,
            user_id,
            permissions=restricted_permissions()
        )

        update_user_status(
            user_id,
            group_id,
            verification_status="pending",
            restriction_status="restricted"
        )

        return True

    except Exception:

        logger.exception("Restriction failed")

        return False


# ==========================================
# UNRESTRICT USER
# ==========================================

def unrestrict_user(bot, group_id, user_id):

    try:

        bot.restrict_chat_member(
            group_id,
            user_id,
            permissions=unrestricted_permissions()
        )

        update_user_status(
            user_id,
            group_id,
            verification_status="verified",
            restriction_status="unrestricted"
        )

        return True

    except Exception:

        logger.exception("Unrestriction failed")

        return False


# ==========================================
# SEND VERIFICATION MESSAGE
# ==========================================

def send_verification_message(bot, chat_id):

    channels = get_compulsory_channels()

    if not channels:

        bot.send_message(
            chat_id,
            "⚠️ Verification channels abhi configure nahi hain."
        )

        return

    markup = get_verification_keyboard(channels)

    bot.send_message(
        chat_id,
        "🔐 <b>MEMBERSHIP VERIFICATION</b>\n\n"
        "Group mein messaging unlock karne ke liye "
        "neeche diye gaye sabhi Target Channels join karo.\n\n"
        "Sabhi channels join karne ke baad VERIFY NOW press karo.\n\n"
        f"📢 Required Channels: <b>{len(channels)}</b>",
        reply_markup=markup
    )


# ==========================================
# REGISTER VERIFICATION HANDLERS
# ==========================================

def register_verification_handlers(bot):

    # ======================================
    # SINGLE NEW MEMBER HANDLER
    # SOURCE TRACKING + TARGET VERIFICATION
    # ======================================

    @bot.message_handler(
        content_types=["new_chat_members"]
    )
    def new_member_handler(message):

        group_id = message.chat.id

        try:

            target_groups = get_target_groups()
            source_groups = get_source_groups()

            target_ids = {
                group["group_id"]
                for group in target_groups
            }

            source_ids = {
                group["group_id"]
                for group in source_groups
            }

            is_target = group_id in target_ids
            is_source = group_id in source_ids

            if not is_target and not is_source:
                return

            for member in message.new_chat_members:

                if member.is_bot:
                    continue

                # SAVE USER
                save_user(
                    user_id=member.id,
                    first_name=member.first_name,
                    username=member.username,
                    is_bot=member.is_bot
                )

                # SOURCE GROUP TRACKING
                if is_source:
                    logger.info(
                        "New source member tracked: %s in %s",
                        member.id,
                        group_id
                    )

                # TARGET GROUP VERIFICATION
                if is_target:

                    if AUTO_RESTRICT:

                        success = restrict_user(
                            bot,
                            group_id,
                            member.id
                        )

                        if not success:
                            continue

                    send_verification_message(
                        bot,
                        group_id
                    )

        except Exception:

            logger.exception(
                "New member handler error"
            )

    # ======================================
    # VERIFY MEMBERSHIP
    # ======================================

    @bot.callback_query_handler(
        func=lambda call: call.data == "verify_membership"
    )
    def verify_membership_callback(call):

        user_id = call.from_user.id

        bot.answer_callback_query(call.id)

        channels = get_compulsory_channels()

        if not channels:

            bot.send_message(
                call.message.chat.id,
                "⚠️ No Target Channels configured."
            )

            return

        missing_channels = []

        for channel in channels:

            channel_id = channel["group_id"]

            if not check_channel_membership(
                bot,
                user_id,
                channel_id
            ):

                missing_channels.append(channel)

        if missing_channels:

            markup = get_verification_keyboard(
                missing_channels
            )

            bot.send_message(
                call.message.chat.id,
                "❌ <b>VERIFICATION INCOMPLETE</b>\n\n"
                f"Abhi {len(missing_channels)} channels join karne baaki hain.\n\n"
                "Sabhi channels join karke dobara VERIFY NOW press karo.",
                reply_markup=markup
            )

            return

        # ==================================
        # FIND RESTRICTED TARGET GROUPS
        # ==================================

        conn = get_connection()

        try:

            records = conn.execute("""
                SELECT target_group_id
                FROM user_group_status
                WHERE user_id = ?
                AND restriction_status = 'restricted'
            """, (user_id,)).fetchall()

        finally:
            conn.close()

        if not records:

            bot.send_message(
                call.message.chat.id,
                "✅ <b>Membership Verified!</b>\n\n"
                "Aapki membership successfully verify ho gayi."
            )

            return

        success_count = 0
        failed_count = 0

        for record in records:

            group_id = record["target_group_id"]

            if AUTO_UNRESTRICT:

                if unrestrict_user(
                    bot,
                    group_id,
                    user_id
                ):
                    success_count += 1
                else:
                    failed_count += 1

        if AUTO_UNRESTRICT and success_count:

            bot.send_message(
                call.message.chat.id,
                "🎉 <b>VERIFICATION SUCCESSFUL!</b>\n\n"
                "Aapki membership verify ho gayi hai.\n"
                "Ab aap Target Group mein messages send kar sakte hain. ✅"
            )

        elif not AUTO_UNRESTRICT:

            bot.send_message(
                call.message.chat.id,
                "✅ Membership verified!\n\n"
                "Automatic unrestriction is currently disabled."
            )

        else:

            bot.send_message(
                call.message.chat.id,
                "⚠️ Membership verified, lekin unrestriction complete nahi hui.\n"
                f"Successful: {success_count}\n"
                f"Failed: {failed_count}\n\n"
                "Please contact an administrator."
            )

    logger.info("Verification handlers registered.")

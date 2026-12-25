# ==========================================
# FORCE JOIN MANAGER
# VERIFICATION HANDLER
# ==========================================

import logging
import sqlite3
import threading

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


def ensure_source_status_table():
    conn = get_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS source_group_user_status (
                user_id INTEGER NOT NULL,
                source_group_id INTEGER NOT NULL,
                verification_status TEXT DEFAULT 'pending',
                restriction_status TEXT DEFAULT 'restricted',
                updated_at TEXT,
                PRIMARY KEY(user_id, source_group_id)
            )
        """)
        conn.commit()
    finally:
        conn.close()

def set_source_user_status(user_id, source_group_id, verification_status, restriction_status):
    ensure_source_status_table()
    conn = get_connection()
    try:
        conn.execute("""
            INSERT INTO source_group_user_status
                (user_id, source_group_id, verification_status, restriction_status, updated_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            ON CONFLICT(user_id, source_group_id) DO UPDATE SET
                verification_status=excluded.verification_status,
                restriction_status=excluded.restriction_status,
                updated_at=excluded.updated_at
        """, (user_id, source_group_id, verification_status, restriction_status))
        conn.commit()
    finally:
        conn.close()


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

def get_missing_channels(bot, user_id):
    """Return only target channels the user has not joined yet."""
    return [
        channel for channel in get_compulsory_channels()
        if not check_channel_membership(bot, user_id, channel["group_id"])
    ]


def get_verification_keyboard(channels):
    markup = InlineKeyboardMarkup(row_width=1)
    for channel in channels:
        username = channel["username"]
        channel_name = channel["group_name"]
        if username:
            link = f"https://t.me/{username.lstrip('@')}"
            markup.add(InlineKeyboardButton(
                f"➕ JOIN {channel_name}", url=link, style="primary"
            ))
    markup.add(InlineKeyboardButton(
        "🔴 VERIFY NOW", callback_data="verify_membership", style="danger"
    ))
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

def send_verification_message(bot, chat_id, user_id=None):
    if user_id is None:
        # Backward-compatible fallback; private /start always supplies user_id.
        channels = get_compulsory_channels()
    else:
        channels = get_missing_channels(bot, user_id)

    if not channels:
        bot.send_message(
            chat_id,
            "✅ <b>You're already verified.</b>",
            parse_mode="HTML"
        )
        return

    bot.send_message(
        chat_id,
        "<b>JOIN THE CHANNELS BELOW</b>\n<i>Only channels you're missing are shown.</i>",
        reply_markup=get_verification_keyboard(channels),
        parse_mode="HTML"
    )


# ==========================================
# SOURCE GROUP MESSAGE ENFORCEMENT
# ==========================================

def source_verification_link(bot, source_group_id):
    username = bot.get_me().username
    return f"https://t.me/{username}?start=verify_{source_group_id}"

def has_started_private_chat(user_id):
    """True only when the user has previously opened the bot in private."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT private_chat_started FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()
        return bool(row and row["private_chat_started"])
    except sqlite3.Error:
        logger.exception("Could not check private-start status for user %s", user_id)
        return False
    finally:
        conn.close()


def auto_release_source_restriction(bot, source_group_id, user_id):
    """Release the temporary restriction after 10 seconds if still unverified."""
    try:
        if all(
            check_channel_membership(bot, user_id, channel["group_id"])
            for channel in get_compulsory_channels()
        ):
            return

        ensure_source_status_table()
        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT verification_status, restriction_status "
                "FROM source_group_user_status WHERE user_id=? AND source_group_id=?",
                (user_id, source_group_id)
            ).fetchone()
        finally:
            conn.close()

        # A successful verification may have happened during the 10-second wait.
        if not row or row["verification_status"] != "pending" or row["restriction_status"] != "restricted":
            return

        bot.restrict_chat_member(
            source_group_id,
            user_id,
            permissions=unrestricted_permissions()
        )
        set_source_user_status(user_id, source_group_id, "pending", "unrestricted")
        logger.info("Temporary source restriction released for user %s in %s", user_id, source_group_id)
    except Exception:
        logger.exception("Could not release temporary source restriction")


def restrict_source_user(bot, source_group_id, user, message=None):
    """Delete unverified messages and apply a 10-second restriction each time."""
    channels = get_compulsory_channels()
    if not channels:
        return

    if all(check_channel_membership(bot, user.id, ch["group_id"]) for ch in channels):
        return

    # Delete every unverified message, even during a repeated restriction cycle.
    if message is not None:
        try:
            bot.delete_message(source_group_id, message.message_id)
        except Exception:
            logger.warning(
                "Could not delete unverified message %s in %s",
                message.message_id,
                source_group_id,
                exc_info=True
            )

    ensure_source_status_table()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT verification_status, restriction_status FROM source_group_user_status "
            "WHERE user_id=? AND source_group_id=?",
            (user.id, source_group_id)
        ).fetchone()
    finally:
        conn.close()

    # Don't restart the timer or spam warnings while an active 10-second
    # restriction is already in place.
    if row and row["verification_status"] == "pending" and row["restriction_status"] == "restricted":
        return

    try:
        bot.restrict_chat_member(
            source_group_id,
            user.id,
            permissions=restricted_permissions()
        )
        set_source_user_status(user.id, source_group_id, "pending", "restricted")
    except Exception:
        logger.exception("Could not restrict unverified source-group member")
        return

    timer = threading.Timer(
        10.0,
        auto_release_source_restriction,
        args=(bot, source_group_id, user.id)
    )
    timer.daemon = True
    timer.start()

    # DM only users who have previously started the bot.
    if has_started_private_chat(user.id):
        try:
            send_verification_message(bot, user.id, user.id)
        except Exception:
            logger.exception("Could not DM verification notice to user %s", user.id)

    link = source_verification_link(bot, source_group_id)
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton(
        "✅ VERIFY TO SEND MESSAGES", url=link, style="success"
    ))
    display_name = escape(user.username and f"@{user.username}" or user.first_name or "Member")
    mention = f'<a href="tg://user?id={user.id}">{display_name}</a>'
    try:
        notice = bot.send_message(
            source_group_id,
            f"📢 <b>MESSAGE REMOVED — VERIFICATION REQUIRED</b>\n\n"
            f"<b>{mention}</b>, your message was removed.\n"
            "<b>Join all required channels and verify to restore messaging access.</b>",
            reply_markup=markup,
            parse_mode="HTML"
        )
        # Keep the notice temporary too; the next unverified message will
        # trigger a fresh notice and another 10-second restriction.
        notice_timer = threading.Timer(
            10.0,
            lambda: bot.delete_message(source_group_id, notice.message_id)
        )
        notice_timer.daemon = True
        notice_timer.start()
    except Exception:
        logger.exception("Could not send source-group verification notice")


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

            markup = get_verification_keyboard(missing_channels)
            try:
                bot.edit_message_text(
                    "⚠️ <b>VERIFICATION INCOMPLETE</b>\n"
                    "<i>Join the remaining channels, then verify again.</i>",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=markup,
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not update verification message")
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

        ensure_source_status_table()
        conn = get_connection()
        try:
            source_records = conn.execute("""
                SELECT source_group_id FROM source_group_user_status
                WHERE user_id=? AND restriction_status='restricted'
            """, (user_id,)).fetchall()
        finally:
            conn.close()

        if not records and not source_records:
            try:
                bot.edit_message_text(
                    "✅ <b>MEMBERSHIP VERIFIED</b>\n<i>You're all set. Messaging access is available.</i>",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not update verified message")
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

        if AUTO_UNRESTRICT:
            for source_record in source_records:
                source_group_id = source_record["source_group_id"]
                try:
                    bot.restrict_chat_member(
                        source_group_id, user_id,
                        permissions=unrestricted_permissions()
                    )
                    set_source_user_status(user_id, source_group_id, "verified", "unrestricted")
                    success_count += 1
                except Exception:
                    failed_count += 1
                    logger.exception("Could not unrestrict verified user in source group %s", source_group_id)

        if AUTO_UNRESTRICT and success_count:

            try:
                bot.edit_message_text(
                    "✅ <b>MEMBERSHIP VERIFIED</b>\n<i>Your messaging access has been restored.</i>",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not update verification success message")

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

    # ======================================
    # SOURCE GROUP MESSAGE MEMBERSHIP CHECK
    # ======================================
    @bot.message_handler(
        content_types=["text", "photo", "video", "document", "audio", "voice", "sticker", "animation", "video_note", "contact", "location", "venue", "poll"],
        func=lambda message: message.chat.type in ("group", "supergroup")
    )
    def source_group_message_handler(message):
        try:
            if not message.from_user or message.from_user.is_bot:
                return
            source_ids = {g["group_id"] for g in get_source_groups() if g["status"] == "active"}
            if message.chat.id not in source_ids:
                return
            save_user(
                user_id=message.from_user.id,
                first_name=message.from_user.first_name,
                username=message.from_user.username,
                is_bot=message.from_user.is_bot
            )
            restrict_source_user(
                bot,
                message.chat.id,
                message.from_user,
                message=message
            )
        except Exception:
            logger.exception("Source group message enforcement failed")

    logger.info("Verification handlers registered.")

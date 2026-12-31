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
        link = channel["invite_link"] if "invite_link" in channel.keys() else ""
        if not link and username:
            link = f"https://t.me/{username.lstrip('@')}"
        if link:
            markup.add(InlineKeyboardButton(
                f"➕ JOIN {channel_name}", url=link, style="success"
            ))
    markup.add(InlineKeyboardButton(
        "🔵 VERIFY NOW", callback_data="verify_membership", style="primary"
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
# VERIFIED USER RECOVERY
# ==========================================

def _db_says_restricted(user_id, group_id, source=False):
    """Check our record, but never rely on it as the only source of truth."""
    conn = get_connection()
    try:
        if source:
            row = conn.execute(
                "SELECT 1 FROM source_group_user_status WHERE user_id=? AND source_group_id=? AND LOWER(restriction_status)='restricted'",
                (user_id, group_id)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT 1 FROM user_group_status WHERE user_id=? AND target_group_id=? AND LOWER(restriction_status)='restricted'",
                (user_id, group_id)
            ).fetchone()
        return row is not None
    finally:
        conn.close()


def _telegram_says_restricted(bot, user_id, group_id):
    """Read the live Telegram state so missing/stale DB rows don't block release."""
    try:
        member = bot.get_chat_member(group_id, user_id)
        return member.status == "restricted"
    except Exception as exc:
        logger.info("Could not read member status user=%s group=%s: %s", user_id, group_id, exc)
        return False


def unrestrict_verified_user_everywhere(bot, user_id):
    """Unrestrict a verified user in every configured group where they are restricted."""
    if not AUTO_UNRESTRICT:
        return 0, 0

    success_count = 0
    failed_count = 0

    # Target groups: inspect every active target group, not just DB rows.
    for group in get_target_groups():
        group_id = group["group_id"]
        if not (_db_says_restricted(user_id, group_id) or
                _telegram_says_restricted(bot, user_id, group_id)):
            continue
        if unrestrict_user(bot, group_id, user_id):
            success_count += 1
        else:
            failed_count += 1

    # Source groups use a separate status table and must be handled separately.
    ensure_source_status_table()
    for group in get_source_groups():
        if group["status"] != "active":
            continue
        group_id = group["group_id"]
        if not (_db_says_restricted(user_id, group_id, source=True) or
                _telegram_says_restricted(bot, user_id, group_id)):
            continue
        try:
            bot.restrict_chat_member(
                group_id, user_id,
                permissions=unrestricted_permissions()
            )
            set_source_user_status(user_id, group_id, "verified", "unrestricted")
            success_count += 1
        except Exception:
            failed_count += 1
            logger.exception("Could not unrestrict verified user %s in source group %s", user_id, group_id)

    return success_count, failed_count


def recover_verified_restrictions(bot):
    """Release previously restricted users who have since joined all required channels."""
    ensure_source_status_table()
    conn = get_connection()
    try:
        # Include every user known to either restriction table. A stale DB
        # status may say "unrestricted" even while Telegram still has a mute.
        rows = conn.execute("""
            SELECT user_id FROM user_group_status
            UNION
            SELECT user_id FROM source_group_user_status
        """).fetchall()
    finally:
        conn.close()

    channels = get_compulsory_channels()
    if not channels:
        return

    for row in rows:
        user_id = row["user_id"]
        try:
            if all(check_channel_membership(bot, user_id, ch["group_id"]) for ch in channels):
                ok, failed = unrestrict_verified_user_everywhere(bot, user_id)
                if ok or failed:
                    logger.info("Verified restriction recovery user=%s success=%s failed=%s", user_id, ok, failed)
        except Exception:
            logger.exception("Verified restriction recovery failed for user %s", user_id)


def _start_verified_recovery_worker(bot):
    """Periodically repair old restricted records after the bot starts."""
    def worker():
        while True:
            try:
                recover_verified_restrictions(bot)
            except Exception:
                logger.exception("Periodic verified-user recovery failed")
            threading.Event().wait(60)

    thread = threading.Thread(target=worker, name="verified-restriction-recovery", daemon=True)
    thread.start()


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
        "<b>🔔 VERIFICATION REQUIRED</b>\n<i>Join the channels below, then tap VERIFY.</i>",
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


SOURCE_RESTRICTION_SECONDS = 10


def _release_source_user_after_delay(bot, source_group_id, user_id, notice_message_id):
    """After 10 seconds, release the user; keep them released if they joined all channels."""
    try:
        channels = get_compulsory_channels()
        is_verified = bool(channels) and all(
            check_channel_membership(bot, user_id, channel["group_id"])
            for channel in channels
        )

        # IMPORTANT: updating the database alone does not remove Telegram's
        # restriction. Always call Telegram's API in BOTH branches.
        bot.restrict_chat_member(
            source_group_id,
            user_id,
            permissions=unrestricted_permissions()
        )

        if is_verified:
            set_source_user_status(
                user_id, source_group_id, "verified", "unrestricted"
            )
            logger.info(
                "Auto-unrestricted verified user %s in source group %s after delay",
                user_id, source_group_id
            )
        else:
            set_source_user_status(
                user_id, source_group_id, "pending", "temporarily_unrestricted"
            )
            logger.info(
                "Temporarily unrestricted unverified user %s in source group %s",
                user_id, source_group_id
            )
    except Exception:
        logger.exception(
            "Could not release source-group user %s after 10-second delay",
            user_id
        )

    if notice_message_id:
        try:
            bot.delete_message(source_group_id, notice_message_id)
        except Exception:
            logger.debug("Temporary verification notice was already deleted")


def restrict_source_user(bot, source_group_id, user, message=None):
    """Delete each unverified message and apply a 10-second restriction cycle."""
    channels = get_compulsory_channels()
    if not channels:
        return

    if all(check_channel_membership(bot, user.id, ch["group_id"]) for ch in channels):
        # The member may have joined all channels during the 10-second window
        # without pressing VERIFY. If Telegram still shows a restriction, clear
        # it here as a second safety net before allowing the message through.
        try:
            bot.restrict_chat_member(
                source_group_id,
                user.id,
                permissions=unrestricted_permissions()
            )
            set_source_user_status(
                user.id, source_group_id, "verified", "unrestricted"
            )
        except Exception:
            logger.exception(
                "Could not unrestrict channel-verified user %s in source group %s",
                user.id, source_group_id
            )
        return

    # Remove every message sent before verification, including messages sent
    # after the member has already been restricted.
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

    # Avoid repeated warning spam once the user is already restricted.
    ensure_source_status_table()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT restriction_status FROM source_group_user_status WHERE user_id=? AND source_group_id=?",
            (user.id, source_group_id)
        ).fetchone()
    finally:
        conn.close()

    if row and row["restriction_status"] == "restricted":
        return

    try:
        bot.restrict_chat_member(source_group_id, user.id, permissions=restricted_permissions())
        set_source_user_status(user.id, source_group_id, "pending", "restricted")
    except Exception:
        logger.exception("Could not restrict unverified source-group member")
        return

    # Users who have already started the bot can receive a private notification.
    # Telegram does not allow the bot to initiate a DM before the user starts it.
    if has_started_private_chat(user.id):
        try:
            send_verification_message(bot, user.id, user.id)
        except Exception:
            logger.exception("Could not DM verification notice to user %s", user.id)

    link = source_verification_link(bot, source_group_id)
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton("🟢 VERIFY NOW", url=link, style="success"))
    display_name = escape(user.first_name or "Member")
    mention = f'<a href="tg://user?id={user.id}">{display_name}</a>'
    notice_message_id = None
    try:
        notice = bot.send_message(
            source_group_id,
            f"<b>⚠️ {mention} — MESSAGE REMOVED</b>\n"
            "<i>Join the required channels, then verify to chat.</i>",
            reply_markup=markup,
            parse_mode="HTML"
        )
        notice_message_id = notice.message_id
    except Exception:
        logger.exception("Could not send source-group verification notice")

    # After 10 seconds, remove the notice and temporarily restore messaging.
    # If the user is still unverified, their next message is deleted and the
    # restriction cycle starts again.
    timer = threading.Timer(
        SOURCE_RESTRICTION_SECONDS,
        _release_source_user_after_delay,
        args=(bot, source_group_id, user.id, notice_message_id)
    )
    timer.daemon = True
    timer.start()


# ==========================================
# REGISTER VERIFICATION HANDLERS
# ==========================================

def register_verification_handlers(bot):

    # Repair previously restricted users who already satisfy channel membership.
    _start_verified_recovery_worker(bot)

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
                    "<b>❗ NOT VERIFIED YET</b>\n"
                    "<i>Join the remaining channels and tap VERIFY.</i>",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=markup,
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not update verification message")
            return

        # Release this verified user in ALL configured groups. The helper checks
        # both database records and Telegram's live member status, so stale or
        # missing DB rows cannot leave the user muted.
        success_count, failed_count = unrestrict_verified_user_everywhere(bot, user_id)

        if AUTO_UNRESTRICT and success_count:
            try:
                bot.edit_message_text(
                    "<b>✅ VERIFIED</b>\n<i>Chat access restored in all restricted groups.</i>",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not update verification success message")
        elif not AUTO_UNRESTRICT:
            bot.send_message(
                call.message.chat.id,
                "✅ Membership verified!\n\nAutomatic unrestriction is currently disabled."
            )
        elif failed_count:
            bot.send_message(
                call.message.chat.id,
                "⚠️ Membership verified, but Telegram could not unrestrict the user in some groups.\n"
                f"Successful: {success_count}\nFailed: {failed_count}\n\n"
                "Check that the bot is admin and has Restrict Members permission in those groups."
            )
        else:
            try:
                bot.edit_message_text(
                    "✅ <b>MEMBERSHIP VERIFIED</b>\n<i>No active restriction was found in the configured groups.</i>",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode="HTML"
                )
            except Exception:
                logger.exception("Could not update verified message")

    # ======================================
    # SOURCE GROUP MESSAGE MEMBERSHIP CHECK
    # ======================================
    @bot.message_handler(
        content_types=["text", "photo", "video", "document", "audio", "voice", "sticker", "animation", "video_note", "contact", "location", "venue", "poll"],
        func=lambda message: message.chat.type in ("group", "supergroup")
    )
    def source_group_message_handler(message):
        try:
            # Linked-channel posts arrive in the discussion group as automatic
            # forwards. They are channel content, not member messages: never
            # delete them or run force-join checks on them (keeps comment links).
            if getattr(message, "is_automatic_forward", False):
                return
            if getattr(message, "sender_chat", None) is not None:
                return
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

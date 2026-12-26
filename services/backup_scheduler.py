# ==========================================
# AUTOMATIC DAILY DATABASE BACKUP
# ==========================================

import logging
import pytz

from apscheduler.schedulers.background import BackgroundScheduler

from configuration import (
    BACKUP_TIME,
    BACKUP_TIMEZONE,
    MAIN_ADMIN_IDS
)

from services.backup_service import create_backup


logger = logging.getLogger(__name__)

scheduler = None
_bot = None


def automatic_backup():

    try:
        backup = create_backup(
            backup_type="automatic"
        )

        logger.info(
            "Automatic backup completed: %s",
            backup["file_name"]
        )

        # Deliver the finished .db file to the configured main admins.
        if _bot is not None:
            for admin_id in MAIN_ADMIN_IDS:
                try:
                    with open(backup["file_path"], "rb") as backup_file:
                        _bot.send_document(
                            admin_id,
                            backup_file,
                            caption=(
                                "\u2705 <b>Daily Automatic Backup</b>\n"
                                f"<code>{backup['file_name']}</code>"
                            ),
                            parse_mode="HTML"
                        )
                except Exception:
                    logger.exception(
                        "Could not send automatic backup to admin %s",
                        admin_id
                    )

    except Exception:
        logger.exception(
            "Automatic database backup failed."
        )


def start_backup_scheduler(bot=None):

    global scheduler, _bot
    if bot is not None:
        _bot = bot

    if scheduler and scheduler.running:
        logger.info("Backup scheduler is already running.")
        return

    try:
        hour, minute = map(
            int,
            BACKUP_TIME.split(":")
        )

        timezone = pytz.timezone(
            BACKUP_TIMEZONE
        )

        scheduler = BackgroundScheduler(
            timezone=timezone
        )

        scheduler.add_job(
            automatic_backup,
            trigger="cron",
            hour=hour,
            minute=minute,
            id="daily_database_backup",
            replace_existing=True,
            max_instances=1
        )

        scheduler.start()

        logger.info(
            "Daily backup scheduler started: %02d:%02d (%s)",
            hour,
            minute,
            BACKUP_TIMEZONE
        )

    except Exception:
        logger.exception(
            "Could not start backup scheduler."
        )
        raise


def stop_backup_scheduler():

    global scheduler

    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Backup scheduler stopped.")

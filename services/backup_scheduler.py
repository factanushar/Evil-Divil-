# ==========================================
# AUTOMATIC DAILY DATABASE BACKUP
# ==========================================

import logging
import pytz

from apscheduler.schedulers.background import BackgroundScheduler

from configuration import (
    AUTO_BACKUP_ENABLED,
    BACKUP_TIME,
    BACKUP_TIMEZONE
)

from services.backup_service import create_backup


logger = logging.getLogger(__name__)

scheduler = None


def automatic_backup():

    try:
        backup = create_backup(
            backup_type="automatic"
        )

        logger.info(
            "Automatic backup completed: %s",
            backup["file_name"]
        )

    except Exception:
        logger.exception(
            "Automatic database backup failed."
        )


def start_backup_scheduler():

    global scheduler

    if not AUTO_BACKUP_ENABLED:
        logger.info("Automatic backup is disabled.")
        return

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

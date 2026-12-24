# ==========================================
# DATABASE RECOVERY SERVICE
# ==========================================

import os
import sqlite3
import shutil
import logging

from services.backup_service import create_backup
from configuration import DATABASE_FILE

logger = logging.getLogger(__name__)


def validate_backup(backup_path):

    if not os.path.isfile(backup_path):
        raise FileNotFoundError("Backup file not found.")

    conn = sqlite3.connect(backup_path)

    try:
        result = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if not result or result[0] != "ok":
            raise ValueError("Backup database is corrupted.")

        tables = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        table_names = {row[0] for row in tables}

        required_tables = {
            "target_groups",
            "required_channels",
            "required_groups",
            "source_groups",
            "users",
            "user_group_status",
            "verification_history",
            "backup_records"
        }

        if not required_tables.issubset(table_names):
            raise ValueError(
                "Backup does not contain all required tables."
            )

    finally:
        conn.close()


def restore_database(backup_path):

    if os.path.abspath(backup_path) == os.path.abspath(DATABASE_FILE):
        raise ValueError("Cannot restore the active database from itself.")

    validate_backup(backup_path)

    database_directory = os.path.dirname(DATABASE_FILE)

    if database_directory:
        os.makedirs(database_directory, exist_ok=True)

    # Create safety backup before restoration
    safety_backup = create_backup(
        backup_type="pre_restore"
    )

    temporary_path = DATABASE_FILE + ".restore"

    try:
        shutil.copy2(
            backup_path,
            temporary_path
        )

        validate_backup(temporary_path)

        # Atomic replacement of the active database
        os.replace(
            temporary_path,
            DATABASE_FILE
        )

        logger.info(
            "Database restored successfully from %s",
            backup_path
        )

        return {
            "status": "success",
            "safety_backup": safety_backup["file_name"]
        }

    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)

        logger.exception("Database recovery failed.")
        raise

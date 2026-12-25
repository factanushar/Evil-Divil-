# ==========================================
# FORCE JOIN MANAGER
# DATABASE RECOVERY SERVICE
# ==========================================

import os
import sqlite3
import shutil
import logging

from services.backup_service import create_backup
from configuration import DATABASE_FILE

logger = logging.getLogger(__name__)


# ==========================================
# VALIDATE BACKUP
# ==========================================

def validate_backup(backup_path):

    if not os.path.isfile(backup_path):
        raise FileNotFoundError(
            "Backup file not found."
        )

    conn = sqlite3.connect(
        backup_path,
        timeout=30
    )

    try:

        # DATABASE INTEGRITY CHECK
        result = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if not result or result[0] != "ok":
            raise ValueError(
                "Backup database is corrupted."
            )

        # CHECK REQUIRED CORE TABLES
        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        table_names = {
            row[0] for row in tables
        }

        required_tables = {
            "target_groups",
            "source_groups",
            "users",
            "user_group_status",
            "verification_history",
            "backup_records"
        }

        missing_tables = (
            required_tables - table_names
        )

        if missing_tables:
            raise ValueError(
                "Backup missing required tables: "
                + ", ".join(sorted(missing_tables))
            )

    finally:
        conn.close()

    return True


# ==========================================
# RESTORE DATABASE
# ==========================================

def restore_database(backup_path):

    active_database = os.path.abspath(
        DATABASE_FILE
    )

    selected_backup = os.path.abspath(
        backup_path
    )

    if selected_backup == active_database:
        raise ValueError(
            "Cannot restore active database from itself."
        )

    # VALIDATE SELECTED BACKUP
    validate_backup(selected_backup)

    database_directory = os.path.dirname(
        active_database
    )

    if database_directory:
        os.makedirs(
            database_directory,
            exist_ok=True
        )

    # CREATE SAFETY BACKUP
    safety_backup = create_backup(
        backup_type="pre_restore"
    )

    temporary_path = (
        active_database + ".restore"
    )

    try:

        # COPY SELECTED BACKUP
        shutil.copy2(
            selected_backup,
            temporary_path
        )

        # VALIDATE TEMPORARY DATABASE
        validate_backup(
            temporary_path
        )

        # REPLACE ACTIVE DATABASE
        os.replace(
            temporary_path,
            active_database
        )

        logger.info(
            "Database restored successfully from %s",
            selected_backup
        )

        return {
            "status": "success",
            "safety_backup": safety_backup["file_name"]
        }

    except Exception:

        if os.path.exists(temporary_path):
            os.remove(temporary_path)

        logger.exception(
            "Database recovery failed."
        )

        raise

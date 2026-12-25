# ==========================================
# FORCE JOIN MANAGER
# DATABASE BACKUP SERVICE
# ==========================================

import os
import sqlite3
import logging

from datetime import datetime

import pytz

from configuration import (
    DATABASE_FILE,
    BACKUP_DIR,
    BACKUP_TIMEZONE
)

logger = logging.getLogger(__name__)


# ==========================================
# CREATE DATABASE BACKUP
# ==========================================

def create_backup(backup_type="manual"):

    os.makedirs(BACKUP_DIR, exist_ok=True)

    database_path = os.path.abspath(DATABASE_FILE)
    backup_directory = os.path.abspath(BACKUP_DIR)

    if not os.path.isfile(database_path):
        raise FileNotFoundError(
            "Active database file not found."
        )

    timezone = pytz.timezone(BACKUP_TIMEZONE)

    timestamp = datetime.now(timezone).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    file_name = (
        f"forcejoin_{backup_type}_{timestamp}.db"
    )

    backup_path = os.path.join(
        backup_directory,
        file_name
    )

    source_conn = None
    backup_conn = None
    record_conn = None

    try:

        # ==================================
        # OPEN DATABASE CONNECTIONS
        # ==================================

        source_conn = sqlite3.connect(
            database_path,
            timeout=30
        )

        backup_conn = sqlite3.connect(
            backup_path,
            timeout=30
        )

        # ==================================
        # CREATE SQLITE BACKUP
        # ==================================

        source_conn.backup(
            backup_conn,
            pages=100,
            sleep=0.1
        )

        # ==================================
        # VERIFY BACKUP INTEGRITY
        # ==================================

        result = backup_conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if not result or result[0] != "ok":
            raise RuntimeError(
                "Backup integrity verification failed."
            )

        # Check backup records table exists
        table = backup_conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'backup_records'
        """).fetchone()

        if not table:
            raise RuntimeError(
                "backup_records table is missing."
            )

        # ==================================
        # CLOSE BACKUP CONNECTIONS
        # ==================================

        backup_conn.close()
        backup_conn = None

        source_conn.close()
        source_conn = None

        # ==================================
        # GET BACKUP FILE SIZE
        # ==================================

        file_size = os.path.getsize(
            backup_path
        )

        # ==================================
        # SAVE BACKUP RECORD
        # ==================================

        record_conn = sqlite3.connect(
            database_path,
            timeout=30
        )

        record_conn.execute("""
            INSERT INTO backup_records (
                file_name,
                file_path,
                backup_type,
                file_size,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            file_name,
            backup_path,
            backup_type,
            file_size,
            "success"
        ))

        record_conn.commit()

        record_conn.close()
        record_conn = None

        logger.info(
            "Database backup completed: %s",
            backup_path
        )

        return {
            "file_name": file_name,
            "file_path": backup_path,
            "file_size": file_size,
            "status": "success"
        }

    except Exception:

        if backup_conn:
            backup_conn.close()

        if source_conn:
            source_conn.close()

        if record_conn:
            record_conn.close()

        if os.path.exists(backup_path):
            try:
                os.remove(backup_path)
            except OSError:
                logger.exception(
                    "Could not remove incomplete backup."
                )

        logger.exception(
            "Database backup failed."
        )

        raise
        

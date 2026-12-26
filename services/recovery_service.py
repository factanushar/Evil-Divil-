# ==========================================
# FORCE JOIN MANAGER
# DATABASE RECOVERY SERVICE
# ==========================================


import os
import json
import uuid
import shutil
import sqlite3
import logging

from configuration import DATABASE_FILE
from services.backup_service import create_backup

logger = logging.getLogger(__name__)

PENDING_RESTORE_FILE = (
    os.path.abspath(DATABASE_FILE) + ".pending_restore.json"
)


# ==========================================
# VALIDATE DATABASE
# ==========================================

def validate_backup(backup_path):
    """Validate a SQLite backup without modifying the supplied file.

    Older backups may not contain newer optional tables; init_database()
    recreates those after the restored database is applied.
    """
    if not os.path.isfile(backup_path):
        raise FileNotFoundError("Backup file not found.")
    if os.path.getsize(backup_path) < 100:
        raise ValueError("The uploaded file is empty or too small to be a database.")

    conn = sqlite3.connect(f"file:{os.path.abspath(backup_path)}?mode=ro", uri=True, timeout=30)
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise ValueError("SQLite integrity check failed.")

        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        # These core tables are necessary for this bot to use the database.
        required_tables = {"target_groups", "source_groups", "users"}
        missing = required_tables - tables
        if missing:
            raise ValueError("Not a compatible Force Join Manager backup. Missing: " + ", ".join(sorted(missing)))

        required_columns = {
            "target_groups": {"group_id"},
            "source_groups": {"group_id"},
            "users": {"user_id", "is_bot", "private_chat_started"},
        }
        for table, expected in required_columns.items():
            actual = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            missing_columns = expected - actual
            if missing_columns:
                raise ValueError(
                    f"Invalid {table} table; missing columns: " + ", ".join(sorted(missing_columns))
                )
    except sqlite3.DatabaseError as error:
        raise ValueError(f"Invalid SQLite database: {error}") from error
    finally:
        conn.close()
    return True


# ==========================================
# PREPARE RESTORE
# ==========================================

def restore_database(backup_path):

    active_database = os.path.abspath(DATABASE_FILE)
    selected_backup = os.path.abspath(backup_path)

    if selected_backup == active_database:
        raise ValueError("Cannot restore active database.")

    # Make restore confirmation idempotent. If a previous confirmation already
    # staged a valid database, reuse that pending restore instead of failing
    # with "Another database restore is already pending".
    if os.path.exists(PENDING_RESTORE_FILE):
        try:
            with open(PENDING_RESTORE_FILE, "r", encoding="utf-8") as file:
                existing_pending = json.load(file)

            existing_staged = os.path.abspath(
                existing_pending.get("staged_path", "")
            )
            if existing_staged and os.path.isfile(existing_staged):
                validate_backup(existing_staged)
                logger.info(
                    "A valid database restore is already pending; reusing it."
                )
                return {
                    "status": "pending",
                    "safety_backup": existing_pending.get("safety_backup", "Already created"),
                    "source_backup": existing_pending.get("source_backup", os.path.basename(existing_staged)),
                    "already_pending": True
                }

            raise ValueError("Pending restore marker points to a missing staged database.")

        except Exception as error:
            # Preserve the old marker for diagnosis; do not silently delete it.
            stale_marker = PENDING_RESTORE_FILE + ".stale_" + uuid.uuid4().hex[:8]
            os.replace(PENDING_RESTORE_FILE, stale_marker)
            logger.warning(
                "Invalid pending restore marker moved to %s: %s",
                stale_marker,
                error
            )

    validate_backup(selected_backup)

    database_directory = os.path.dirname(active_database)
    os.makedirs(database_directory, exist_ok=True)

    # Create safety backup before preparing restore.
    safety_backup = create_backup("pre_restore")

    staged_path = (
        active_database
        + ".restore_"
        + uuid.uuid4().hex
        + ".pending"
    )

    try:
        shutil.copy2(selected_backup, staged_path)

        validate_backup(staged_path)

        pending_data = {
            "staged_path": os.path.abspath(staged_path),
            "source_backup": os.path.basename(selected_backup),
            "safety_backup": safety_backup["file_name"]
        }

        temporary_marker = PENDING_RESTORE_FILE + ".tmp"

        with open(temporary_marker, "w", encoding="utf-8") as file:
            json.dump(pending_data, file, indent=4)

        os.replace(temporary_marker, PENDING_RESTORE_FILE)

        logger.info("Database restore prepared for next startup.")

        return {
            "status": "pending",
            "safety_backup": safety_backup["file_name"],
            "source_backup": os.path.basename(selected_backup)
        }

    except Exception:
        if os.path.exists(staged_path):
            os.remove(staged_path)

        logger.exception("Could not prepare database restore.")
        raise


# ==========================================
# APPLY PENDING RESTORE
# MUST RUN BEFORE DATABASE INITIALIZATION
# ==========================================

def apply_pending_restore():

    if not os.path.isfile(PENDING_RESTORE_FILE):
        return False

    active_database = os.path.abspath(DATABASE_FILE)

    with open(PENDING_RESTORE_FILE, "r", encoding="utf-8") as file:
        pending_data = json.load(file)

    staged_path = os.path.abspath(
        pending_data["staged_path"]
    )

    if not os.path.isfile(staged_path):
        raise FileNotFoundError(
            "Pending restore database file is missing."
        )

    validate_backup(staged_path)

    # Checkpoint any existing WAL before replacing the database.
    if os.path.isfile(active_database):
        conn = sqlite3.connect(active_database, timeout=30)

        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()

    # Remove stale temporary SQLite journal files.
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = active_database + suffix

        if os.path.exists(sidecar):
            os.remove(sidecar)

    # Replace database before any application DB connections start.
    os.replace(staged_path, active_database)

    os.remove(PENDING_RESTORE_FILE)

    logger.info(
        "Pending database restore applied successfully: %s",
        pending_data.get("source_backup")
    )

    return True

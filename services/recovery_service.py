# ==========================================
# FORCE JOIN MANAGER
# DATABASE RECOVERY SERVICE
# ==========================================

import os
import shutil
import sqlite3
import logging
import tempfile

from configuration import DATABASE_FILE
from services.backup_service import create_backup

logger = logging.getLogger(__name__)


def validate_backup(backup_path):
    """Validate a SQLite backup without changing the supplied file."""
    if not os.path.isfile(backup_path):
        raise FileNotFoundError("Backup file not found.")
    if os.path.getsize(backup_path) < 100:
        raise ValueError("The uploaded file is empty or too small to be a database.")

    conn = sqlite3.connect(
        f"file:{os.path.abspath(backup_path)}?mode=ro", uri=True, timeout=30
    )
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise ValueError("SQLite integrity check failed.")

        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        required_tables = {"target_groups", "source_groups", "users"}
        missing = required_tables - tables
        if missing:
            raise ValueError(
                "Not a compatible Force Join Manager backup. Missing: "
                + ", ".join(sorted(missing))
            )

        required_columns = {
            "target_groups": {"group_id"},
            "source_groups": {"group_id"},
            "users": {"user_id", "is_bot", "private_chat_started"},
        }
        for table, expected in required_columns.items():
            actual = {
                row[1] for row in conn.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }
            missing_columns = expected - actual
            if missing_columns:
                raise ValueError(
                    f"Invalid {table} table; missing columns: "
                    + ", ".join(sorted(missing_columns))
                )
    except sqlite3.DatabaseError as error:
        raise ValueError(f"Invalid SQLite database: {error}") from error
    finally:
        conn.close()
    return True


def restore_database_now(backup_path):
    """Safely restore an uploaded backup immediately, without a restart."""
    active_database = os.path.abspath(DATABASE_FILE)
    selected_backup = os.path.abspath(backup_path)

    if selected_backup == active_database:
        raise ValueError("Cannot restore the active database file.")

    validate_backup(selected_backup)
    os.makedirs(os.path.dirname(active_database) or ".", exist_ok=True)

    # Keep a recoverable copy of the database currently in use.
    safety_backup = create_backup("pre_restore")

    staged_path = None
    try:
        fd, staged_path = tempfile.mkstemp(
            prefix="forcejoin_restore_", suffix=".db",
            dir=os.path.dirname(active_database) or "."
        )
        os.close(fd)
        shutil.copy2(selected_backup, staged_path)
        validate_backup(staged_path)

        # Flush any committed WAL data before replacing the main DB file.
        if os.path.isfile(active_database):
            conn = sqlite3.connect(active_database, timeout=30)
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                conn.close()

        # Remove SQLite sidecars so they cannot be replayed against the restored DB.
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = active_database + suffix
            if os.path.exists(sidecar):
                os.remove(sidecar)

        # Atomic replacement: the bot does not need a manual stop/restart.
        os.replace(staged_path, active_database)
        staged_path = None

        logger.info("Database restored immediately from %s", selected_backup)
        return {
            "status": "restored",
            "safety_backup": safety_backup["file_name"],
            "source_backup": os.path.basename(selected_backup),
        }
    except Exception:
        logger.exception("Immediate database restore failed.")
        raise
    finally:
        if staged_path and os.path.exists(staged_path):
            try:
                os.remove(staged_path)
            except OSError:
                logger.exception("Could not remove temporary restore file.")


def apply_pending_restore():
    """Backward-compatible startup hook.

    Current recovery uploads are restored immediately by restore_database_now().
    Keep this function because main.py imports it during startup. Legacy pending
    restore marker files are deliberately left untouched rather than applying an
    unexpected older restore over the active database.
    """
    logger.info("Immediate-restore mode enabled; no startup restore will be applied.")
    return False

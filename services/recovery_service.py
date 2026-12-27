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

        # Only require stable core columns here. Older backups may not yet have
        # columns introduced by later bot versions; init_database() migrates them.
        required_columns = {
            "target_groups": {"group_id", "group_name"},
            "source_groups": {"group_id"},
            "users": {"user_id"},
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


def _remove_sqlite_sidecars(database_path):
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = database_path + suffix
        if os.path.exists(sidecar):
            os.remove(sidecar)


def _copy_sqlite_database(source_path, destination_path):
    """Copy a consistent SQLite snapshot, including committed WAL content."""
    source = sqlite3.connect(source_path, timeout=30)
    destination = sqlite3.connect(destination_path, timeout=30)
    try:
        source.backup(destination, pages=256, sleep=0.05)
        destination.commit()
        check = destination.execute("PRAGMA integrity_check").fetchone()
        if not check or check[0] != "ok":
            raise RuntimeError("Staged database integrity verification failed.")
    finally:
        destination.close()
        source.close()


def _verify_active_database(database_path):
    conn = sqlite3.connect(database_path, timeout=30)
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise RuntimeError("Restored database failed its final integrity check.")
        required = {"target_groups", "source_groups", "users", "backup_records"}
        present = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = required - present
        if missing:
            raise RuntimeError(
                "Restored database is missing required tables: " + ", ".join(sorted(missing))
            )
    finally:
        conn.close()


def restore_database_now(backup_path):
    """Restore an uploaded backup and verify the live database before success."""
    active_database = os.path.abspath(DATABASE_FILE)
    selected_backup = os.path.abspath(backup_path)

    if selected_backup == active_database:
        raise ValueError("Cannot restore the active database file.")

    validate_backup(selected_backup)
    os.makedirs(os.path.dirname(active_database) or ".", exist_ok=True)

    # Preserve the currently running database before touching the active file.
    safety_backup = create_backup("pre_restore")
    staged_path = None
    rollback_stage = None
    replaced = False

    try:
        fd, staged_path = tempfile.mkstemp(
            prefix="forcejoin_restore_", suffix=".db",
            dir=os.path.dirname(active_database) or "."
        )
        os.close(fd)
        _copy_sqlite_database(selected_backup, staged_path)
        validate_backup(staged_path)

        # Flush live WAL pages before swapping the main database file.
        if os.path.isfile(active_database):
            live = sqlite3.connect(active_database, timeout=30)
            try:
                checkpoint = live.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
                if checkpoint and checkpoint[0] != 0:
                    raise RuntimeError("Active database is busy; WAL checkpoint could not complete.")
            finally:
                live.close()

        _remove_sqlite_sidecars(active_database)
        os.replace(staged_path, active_database)
        staged_path = None
        replaced = True

        # Migrate older backups, then verify the actual live file—not just the upload.
        from database.database import init_database
        init_database()
        _verify_active_database(active_database)

        logger.info("Database restored and verified from %s", selected_backup)
        return {
            "status": "restored",
            "safety_backup": safety_backup["file_name"],
            "source_backup": os.path.basename(selected_backup),
        }

    except Exception:
        logger.exception("Immediate database restore failed; attempting rollback.")
        if replaced:
            try:
                rollback_stage = active_database + ".rollback.tmp"
                _copy_sqlite_database(safety_backup["file_path"], rollback_stage)
                _remove_sqlite_sidecars(active_database)
                os.replace(rollback_stage, active_database)
                rollback_stage = None
                from database.database import init_database
                init_database()
                _verify_active_database(active_database)
                logger.info("Original database restored from safety backup.")
            except Exception:
                logger.exception("CRITICAL: automatic database rollback failed.")
        raise
    finally:
        for temporary_path in (staged_path, rollback_stage):
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    logger.exception("Could not remove temporary restore file: %s", temporary_path)


def apply_pending_restore():
    """Backward-compatible startup hook.

    Current recovery uploads are restored immediately by restore_database_now().
    Keep this function because main.py imports it during startup. Legacy pending
    restore marker files are deliberately left untouched rather than applying an
    unexpected older restore over the active database.
    """
    logger.info("Immediate-restore mode enabled; no startup restore will be applied.")
    return False

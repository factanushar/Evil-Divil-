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


def _restore_into_existing_database(source_path, destination_path):
    """Restore into the existing SQLite file instead of swapping its inode.

    Keeping the active file in place avoids stale handles pointing at the old
    database after os.replace(), and SQLite's backup API copies committed WAL
    content consistently.
    """
    source = sqlite3.connect(
        f"file:{os.path.abspath(source_path)}?mode=ro", uri=True, timeout=60
    )
    destination = sqlite3.connect(destination_path, timeout=60)
    try:
        source.execute("PRAGMA busy_timeout=60000")
        destination.execute("PRAGMA busy_timeout=60000")
        source.backup(destination, pages=256, sleep=0.1)
        destination.commit()
        check = destination.execute("PRAGMA integrity_check").fetchone()
        if not check or check[0] != "ok":
            raise RuntimeError("Restored database failed SQLite integrity_check.")
        fk_errors = destination.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise RuntimeError(
                f"Restored database has {len(fk_errors)} foreign-key integrity error(s)."
            )
    finally:
        destination.close()
        source.close()


def _table_row_counts(database_path):
    conn = sqlite3.connect(database_path, timeout=30)
    try:
        tables = [
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        return {
            table: conn.execute(f' SELECT COUNT(*) FROM "{table.replace(chr(34), chr(34)*2)}"').fetchone()[0]
            for table in tables
        }
    finally:
        conn.close()


def restore_database_now(backup_path):
    """Restore the uploaded backup into the live DB and verify restored rows."""
    active_database = os.path.abspath(DATABASE_FILE)
    selected_backup = os.path.abspath(backup_path)

    if selected_backup == active_database:
        raise ValueError("Cannot restore the active database file.")

    validate_backup(selected_backup)
    os.makedirs(os.path.dirname(active_database) or ".", exist_ok=True)
    if not os.path.isfile(active_database):
        # Create an empty SQLite file; init_database creates the current schema.
        from database.database import init_database
        init_database()

    # Capture expected table counts from the exact uploaded file before restore.
    expected_counts = _table_row_counts(selected_backup)
    safety_backup = create_backup("pre_restore")

    try:
        _restore_into_existing_database(selected_backup, active_database)

        # Migrate older backups, then validate the actual configured live DB path.
        from database.database import init_database
        init_database()
        _verify_active_database(active_database)

        actual_counts = _table_row_counts(active_database)
        mismatches = {
            table: (count, actual_counts.get(table))
            for table, count in expected_counts.items()
            if actual_counts.get(table) != count
        }
        if mismatches:
            raise RuntimeError(
                "Restored data verification failed (table row counts differ): "
                + ", ".join(
                    f"{table}: expected {expected}, found {actual}"
                    for table, (expected, actual) in mismatches.items()
                )
            )

        logger.info("Database restored and row-count verified from %s", selected_backup)
        return {
            "status": "restored",
            "safety_backup": safety_backup["file_name"],
            "source_backup": os.path.basename(selected_backup),
            "verified_tables": len(expected_counts),
            "restored_rows": sum(expected_counts.values()),
        }

    except Exception:
        logger.exception("Database restore failed; attempting rollback from safety backup.")
        try:
            _restore_into_existing_database(safety_backup["file_path"], active_database)
            from database.database import init_database
            init_database()
            _verify_active_database(active_database)
            logger.info("Original database restored from safety backup.")
        except Exception:
            logger.exception("CRITICAL: automatic database rollback failed.")
        raise


def apply_pending_restore():
    """Backward-compatible startup hook.

    Current recovery uploads are restored immediately by restore_database_now().
    Keep this function because main.py imports it during startup. Legacy pending
    restore marker files are deliberately left untouched rather than applying an
    unexpected older restore over the active database.
    """
    logger.info("Immediate-restore mode enabled; no startup restore will be applied.")
    return False

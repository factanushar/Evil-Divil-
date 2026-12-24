# ==========================================
# FORCE JOIN MANAGER BOT
# DATABASE SYSTEM
# ==========================================

import sqlite3
import os

from datetime import datetime

from configuration import DATABASE_FILE


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    os.makedirs(
        os.path.dirname(DATABASE_FILE) or ".",
        exist_ok=True
    )

    conn = sqlite3.connect(DATABASE_FILE)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def init_database():

    conn = get_connection()

    cursor = conn.cursor()

    # --------------------------------------
    # TARGET GROUPS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS target_groups (

            group_id INTEGER PRIMARY KEY,
            group_name TEXT,
            username TEXT,
            added_by INTEGER,
            status TEXT DEFAULT 'active',
            created_at TEXT
        )
    """)

    # --------------------------------------
    # REQUIRED CHANNELS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS required_channels (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_group_id INTEGER,
            channel_id INTEGER,
            channel_name TEXT,
            invite_link TEXT,
            created_at TEXT,

            FOREIGN KEY(target_group_id)
            REFERENCES target_groups(group_id)
            ON DELETE CASCADE,

            UNIQUE(target_group_id, channel_id)
        )
    """)

    # --------------------------------------
    # REQUIRED GROUPS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS required_groups (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_group_id INTEGER,
            required_group_id INTEGER,
            group_name TEXT,
            invite_link TEXT,
            created_at TEXT,

            FOREIGN KEY(target_group_id)
            REFERENCES target_groups(group_id)
            ON DELETE CASCADE,

            UNIQUE(target_group_id, required_group_id)
        )
    """)

    # --------------------------------------
    # SOURCE GROUPS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS source_groups (

            group_id INTEGER PRIMARY KEY,
            group_name TEXT,
            username TEXT,
            added_by INTEGER,
            target_group_id INTEGER,
            status TEXT DEFAULT 'active',
            created_at TEXT,

            FOREIGN KEY(target_group_id)
            REFERENCES target_groups(group_id)
            ON DELETE SET NULL
        )
    """)

    # --------------------------------------
    # USERS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (

            user_id INTEGER PRIMARY KEY,
            first_name TEXT,
            username TEXT,
            is_bot INTEGER DEFAULT 0,
            created_at TEXT,
            updated_at TEXT
        )
    """)

    # --------------------------------------
    # USER GROUP STATUS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_group_status (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            target_group_id INTEGER,
            verification_status TEXT DEFAULT 'pending',
            restriction_status TEXT DEFAULT 'restricted',
            verified_at TEXT,
            updated_at TEXT,

            UNIQUE(user_id, target_group_id),

            FOREIGN KEY(user_id)
            REFERENCES users(user_id)
            ON DELETE CASCADE,

            FOREIGN KEY(target_group_id)
            REFERENCES target_groups(group_id)
            ON DELETE CASCADE
        )
    """)

    # --------------------------------------
    # VERIFICATION HISTORY
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS verification_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            target_group_id INTEGER,
            status TEXT,
            checked_at TEXT
        )
    """)

    # --------------------------------------
    # BACKUP RECORDS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS backup_records (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT,
            file_path TEXT,
            backup_type TEXT,
            file_size INTEGER,
            status TEXT,
            created_at TEXT
        )
    """)

    # --------------------------------------
    # INDEXES
    # --------------------------------------

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_user_group
        ON user_group_status(user_id, target_group_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_verification_user
        ON verification_history(user_id)
    """)

    conn.commit()

    conn.close()


# ==========================================
# USER MANAGEMENT
# ==========================================

def save_user(user_id, first_name=None, username=None, is_bot=False):

    conn = get_connection()

    now = datetime.now().isoformat()

    conn.execute("""
        INSERT INTO users (
            user_id,
            first_name,
            username,
            is_bot,
            created_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT(user_id)
        DO UPDATE SET
            first_name = excluded.first_name,
            username = excluded.username,
            is_bot = excluded.is_bot,
            updated_at = excluded.updated_at
    """, (
        user_id,
        first_name,
        username,
        int(is_bot),
        now,
        now
    ))

    conn.commit()
    conn.close()


# ==========================================
# TARGET GROUP MANAGEMENT
# ==========================================

def add_target_group(group_id, group_name, username=None, added_by=None):

    conn = get_connection()

    conn.execute("""
        INSERT OR REPLACE INTO target_groups (
            group_id,
            group_name,
            username,
            added_by,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, 'active', ?)
    """, (
        group_id,
        group_name,
        username,
        added_by,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


def get_target_groups():

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM target_groups
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return rows


def remove_target_group(group_id):

    conn = get_connection()

    conn.execute("""
        DELETE FROM target_groups
        WHERE group_id = ?
    """, (group_id,))

    conn.commit()
    conn.close()


# ==========================================
# REQUIRED CHANNEL MANAGEMENT
# ==========================================

def add_required_channel(
    target_group_id,
    channel_id,
    channel_name,
    invite_link
):

    conn = get_connection()

    conn.execute("""
        INSERT OR IGNORE INTO required_channels (
            target_group_id,
            channel_id,
            channel_name,
            invite_link,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        target_group_id,
        channel_id,
        channel_name,
        invite_link,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


def get_required_channels(target_group_id):

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM required_channels
        WHERE target_group_id = ?
    """, (target_group_id,)).fetchall()

    conn.close()

    return rows


def remove_required_channel(channel_id, target_group_id):

    conn = get_connection()

    conn.execute("""
        DELETE FROM required_channels
        WHERE channel_id = ?
        AND target_group_id = ?
    """, (channel_id, target_group_id))

    conn.commit()
    conn.close()


# ==========================================
# REQUIRED GROUP MANAGEMENT
# ==========================================

def add_required_group(
    target_group_id,
    required_group_id,
    group_name,
    invite_link
):

    conn = get_connection()

    conn.execute("""
        INSERT OR IGNORE INTO required_groups (
            target_group_id,
            required_group_id,
            group_name,
            invite_link,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        target_group_id,
        required_group_id,
        group_name,
        invite_link,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


def get_required_groups(target_group_id):

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM required_groups
        WHERE target_group_id = ?
    """, (target_group_id,)).fetchall()

    conn.close()

    return rows


def remove_required_group(required_group_id, target_group_id):

    conn = get_connection()

    conn.execute("""
        DELETE FROM required_groups
        WHERE required_group_id = ?
        AND target_group_id = ?
    """, (required_group_id, target_group_id))

    conn.commit()
    conn.close()


# ==========================================
# SOURCE GROUP MANAGEMENT
# ==========================================

def add_source_group(
    group_id,
    group_name,
    username=None,
    added_by=None,
    target_group_id=None
):

    conn = get_connection()

    conn.execute("""
        INSERT OR REPLACE INTO source_groups (
            group_id,
            group_name,
            username,
            added_by,
            target_group_id,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, 'active', ?)
    """, (
        group_id,
        group_name,
        username,
        added_by,
        target_group_id,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


def get_source_groups():

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM source_groups
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return rows


def remove_source_group(group_id):

    conn = get_connection()

    conn.execute("""
        DELETE FROM source_groups
        WHERE group_id = ?
    """, (group_id,))

    conn.commit()
    conn.close()


# ==========================================
# USER VERIFICATION STATUS
# ==========================================

def update_user_status(
    user_id,
    target_group_id,
    verification_status,
    restriction_status
):

    conn = get_connection()

    now = datetime.now().isoformat()

    verified_at = (
        now if verification_status == "verified"
        else None
    )

    conn.execute("""
        INSERT INTO user_group_status (
            user_id,
            target_group_id,
            verification_status,
            restriction_status,
            verified_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT(user_id, target_group_id)
        DO UPDATE SET
            verification_status = excluded.verification_status,
            restriction_status = excluded.restriction_status,
            verified_at = excluded.verified_at,
            updated_at = excluded.updated_at
    """, (
        user_id,
        target_group_id,
        verification_status,
        restriction_status,
        verified_at,
        now
    ))

    conn.commit()
    conn.close()


# ==========================================
# VERIFICATION HISTORY
# ==========================================

def save_verification_history(
    user_id,
    target_group_id,
    status
):

    conn = get_connection()

    conn.execute("""
        INSERT INTO verification_history (
            user_id,
            target_group_id,
            status,
            checked_at
        )
        VALUES (?, ?, ?, ?)
    """, (
        user_id,
        target_group_id,
        status,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


# ==========================================
# DATABASE STATISTICS
# ==========================================

def get_database_statistics():

    conn = get_connection()

    stats = {}

    tables = [
        "target_groups",
        "required_channels",
        "required_groups",
        "source_groups",
        "users",
        "verification_history",
        "backup_records"
    ]

    for table in tables:

        result = conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()

        stats[table] = result[0]

    stats["restricted_users"] = conn.execute("""
        SELECT COUNT(*)
        FROM user_group_status
        WHERE restriction_status = 'restricted'
    """).fetchone()[0]

    stats["verified_users"] = conn.execute("""
        SELECT COUNT(*)
        FROM user_group_status
        WHERE verification_status = 'verified'
    """).fetchone()[0]

    conn.close()

    return stats


# ==========================================
# END DATABASE SYSTEM
# ==========================================

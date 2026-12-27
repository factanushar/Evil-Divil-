# ==========================================
# FORCE JOIN MANAGER BOT
# DATABASE SYSTEM
# ==========================================

import sqlite3
import os

from datetime import datetime

from configuration import (
    DATABASE_FILE,
    AUTO_BACKUP_ENABLED
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    os.makedirs(
        os.path.dirname(DATABASE_FILE) or ".",
        exist_ok=True
    )

    conn = sqlite3.connect(
        DATABASE_FILE,
        timeout=30
    )

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def current_time():
    return datetime.now().isoformat()


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def init_database():

    conn = get_connection()
    cursor = conn.cursor()

    # ======================================
    # TARGET GROUPS AND CHANNELS
    # ======================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS target_groups (
            group_id INTEGER PRIMARY KEY,
            group_name TEXT,
            username TEXT,
            added_by INTEGER,
            status TEXT DEFAULT 'active',
            created_at TEXT,
            chat_type TEXT DEFAULT 'supergroup',
            invite_link TEXT DEFAULT ''
        )
    """)

    target_columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(target_groups)"
        ).fetchall()
    ]

    if "chat_type" not in target_columns:
        cursor.execute("""
            ALTER TABLE target_groups
            ADD COLUMN chat_type TEXT DEFAULT 'supergroup'
        """)

    if "invite_link" not in target_columns:
        cursor.execute("""
            ALTER TABLE target_groups
            ADD COLUMN invite_link TEXT DEFAULT ''
        """)

    target_migrations = {
        "group_name": "TEXT",
        "username": "TEXT",
        "added_by": "INTEGER",
        "status": "TEXT DEFAULT 'active'",
        "created_at": "TEXT",
    }
    for column_name, column_type in target_migrations.items():
        if column_name not in target_columns:
            cursor.execute(
                f"ALTER TABLE target_groups ADD COLUMN {column_name} {column_type}"
            )

    # ======================================
    # REQUIRED CHANNELS (LEGACY TABLE)
    # ======================================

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

    # ======================================
    # REQUIRED GROUPS (LEGACY TABLE)
    # ======================================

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

    # ======================================
    # SOURCE GROUPS
    # ======================================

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

    source_columns = {
        row["name"] for row in cursor.execute("PRAGMA table_info(source_groups)").fetchall()
    }
    source_migrations = {
        "group_name": "TEXT",
        "username": "TEXT",
        "added_by": "INTEGER",
        "target_group_id": "INTEGER",
        "status": "TEXT DEFAULT 'active'",
        "created_at": "TEXT",
    }
    for column_name, column_type in source_migrations.items():
        if column_name not in source_columns:
            cursor.execute(
                f"ALTER TABLE source_groups ADD COLUMN {column_name} {column_type}"
            )

    # ======================================
    # USERS
    # ======================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT,
            username TEXT,
            is_bot INTEGER DEFAULT 0,
            private_chat_started INTEGER DEFAULT 0,
            created_at TEXT,
            updated_at TEXT
        )
    """)

    user_columns = {
        row["name"]
        for row in cursor.execute("PRAGMA table_info(users)").fetchall()
    }
    # Recovery may load backups created by older bot versions. Migrate every
    # column used by current handlers before creating indexes or querying users.
    user_migrations = {
        "first_name": "TEXT",
        "username": "TEXT",
        "is_bot": "INTEGER DEFAULT 0",
        "private_chat_started": "INTEGER DEFAULT 0",
        "created_at": "TEXT",
        "updated_at": "TEXT",
    }
    for column_name, column_type in user_migrations.items():
        if column_name not in user_columns:
            cursor.execute(
                f"ALTER TABLE users ADD COLUMN {column_name} {column_type}"
            )

    # ======================================
    # USER GROUP STATUS
    # ======================================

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

    # ======================================
    # VERIFICATION HISTORY
    # ======================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS verification_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            target_group_id INTEGER,
            status TEXT,
            checked_at TEXT
        )
    """)

    # ======================================
    # BACKUP RECORDS
    # ======================================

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

    # ======================================
    # APPLICATION SETTINGS
    # ======================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL,
            updated_at TEXT
        )
    """)

    # Default automatic backup setting.
    # INSERT OR IGNORE preserves the existing admin setting.

    cursor.execute("""
        INSERT OR IGNORE INTO app_settings (
            setting_key,
            setting_value,
            updated_at
        )
        VALUES (?, ?, ?)
    """, (
        "auto_backup_enabled",
        "1" if AUTO_BACKUP_ENABLED else "0",
        current_time()
    ))

    # ======================================
    # INDEXES
    # ======================================

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_user_group
        ON user_group_status(user_id, target_group_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_verification_user
        ON verification_history(user_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_users_bot
        ON users(is_bot)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_users_private_started
        ON users(private_chat_started)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_target_type
        ON target_groups(chat_type)
    """)

    conn.commit()
    conn.close()


# ==========================================
# USER MANAGEMENT
# ==========================================

def save_user(
    user_id,
    first_name=None,
    username=None,
    is_bot=False,
    private_chat_started=False
):

    conn = get_connection()
    now = current_time()

    conn.execute("""
        INSERT INTO users (
            user_id,
            first_name,
            username,
            is_bot,
            private_chat_started,
            created_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(user_id)
        DO UPDATE SET
            first_name = excluded.first_name,
            username = excluded.username,
            is_bot = excluded.is_bot,
            private_chat_started = MAX(
                users.private_chat_started,
                excluded.private_chat_started
            ),
            updated_at = excluded.updated_at
    """, (
        user_id,
        first_name,
        username,
        int(is_bot),
        int(private_chat_started),
        now,
        now
    ))

    conn.commit()
    conn.close()


def get_user(user_id):

    conn = get_connection()

    row = conn.execute("""
        SELECT *
        FROM users
        WHERE user_id = ?
    """, (user_id,)).fetchone()

    conn.close()

    return row


def get_broadcast_users():

    conn = get_connection()

    rows = conn.execute("""
        SELECT DISTINCT user_id
        FROM users
        WHERE is_bot = 0
        AND private_chat_started = 1
        ORDER BY user_id
    """).fetchall()

    conn.close()

    return [row["user_id"] for row in rows]


def get_total_users():

    conn = get_connection()

    count = conn.execute("""
        SELECT COUNT(*)
        FROM users
        WHERE is_bot = 0
    """).fetchone()[0]

    conn.close()

    return count


def get_total_private_users():

    conn = get_connection()

    count = conn.execute("""
        SELECT COUNT(*)
        FROM users
        WHERE is_bot = 0
        AND private_chat_started = 1
    """).fetchone()[0]

    conn.close()

    return count


# ==========================================
# TARGET GROUP / CHANNEL MANAGEMENT
# ==========================================

def add_target_chat(
    chat_id,
    chat_name,
    username=None,
    added_by=None,
    chat_type="supergroup",
    invite_link=None
):

    if chat_type not in ("group", "supergroup", "channel"):
        raise ValueError("Invalid target chat type.")

    conn = get_connection()
    conn.execute("""
        INSERT INTO target_groups (
            group_id, group_name, username, added_by, status,
            created_at, chat_type, invite_link
        )
        VALUES (?, ?, ?, ?, 'active', ?, ?, ?)
        ON CONFLICT(group_id) DO UPDATE SET
            group_name = excluded.group_name,
            username = excluded.username,
            added_by = excluded.added_by,
            status = 'active',
            chat_type = excluded.chat_type,
            invite_link = excluded.invite_link
    """, (
        chat_id, chat_name, username, added_by, current_time(),
        chat_type, invite_link or (f"https://t.me/{username}" if username else "")
    ))
    conn.commit()
    conn.close()



def add_target_group(
    group_id,
    group_name,
    username=None,
    added_by=None
):

    add_target_chat(
        chat_id=group_id,
        chat_name=group_name,
        username=username,
        added_by=added_by,
        chat_type="supergroup"
    )


def get_target_chats():

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM target_groups
        WHERE status = 'active'
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return rows


def get_target_groups():

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM target_groups
        WHERE chat_type IN ('group', 'supergroup')
        AND status = 'active'
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return rows


def get_target_channels():

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM target_groups
        WHERE chat_type = 'channel'
        AND status = 'active'
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return rows


def get_target_chat(chat_id):

    conn = get_connection()

    row = conn.execute("""
        SELECT *
        FROM target_groups
        WHERE group_id = ?
    """, (chat_id,)).fetchone()

    conn.close()

    return row


def remove_target_group(group_id):

    conn = get_connection()

    conn.execute("""
        DELETE FROM target_groups
        WHERE group_id = ?
    """, (group_id,))

    conn.commit()
    conn.close()


def remove_target_chat(chat_id):

    remove_target_group(chat_id)


# ==========================================
# REQUIRED CHANNEL MANAGEMENT
# LEGACY FUNCTIONS - PRESERVED
# ==========================================

def add_required_channel(
    target_group_id,
    channel_id,
    channel_name,
    invite_link
):

    conn = get_connection()

    conn.execute("""
        INSERT INTO required_channels (
            target_group_id,
            channel_id,
            channel_name,
            invite_link,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)

        ON CONFLICT(target_group_id, channel_id)
        DO UPDATE SET
            channel_name = excluded.channel_name,
            invite_link = excluded.invite_link
    """, (
        target_group_id,
        channel_id,
        channel_name,
        invite_link,
        current_time()
    ))

    conn.commit()
    conn.close()


def get_required_channels(target_group_id):

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM required_channels
        WHERE target_group_id = ?
    """, (target_group_id,)).fetchall()

    conn.close()

    return rows


def remove_required_channel(channel_id, target_group_id=None):

    conn = get_connection()

    conn.execute("""
        DELETE FROM required_channels
        WHERE id = ?
        AND (? IS NULL OR target_group_id = ?)
    """, (channel_id, target_group_id, target_group_id))

    conn.commit()
    conn.close()


# ==========================================
# REQUIRED GROUP MANAGEMENT
# LEGACY FUNCTIONS - PRESERVED
# ==========================================

def add_required_group(
    target_group_id,
    required_group_id,
    group_name,
    invite_link
):

    conn = get_connection()

    conn.execute("""
        INSERT INTO required_groups (
            target_group_id,
            required_group_id,
            group_name,
            invite_link,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)

        ON CONFLICT(target_group_id, required_group_id)
        DO UPDATE SET
            group_name = excluded.group_name,
            invite_link = excluded.invite_link
    """, (
        target_group_id,
        required_group_id,
        group_name,
        invite_link,
        current_time()
    ))

    conn.commit()
    conn.close()


def get_required_groups(target_group_id):

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM required_groups
        WHERE target_group_id = ?
    """, (target_group_id,)).fetchall()

    conn.close()

    return rows


def remove_required_group(required_group_id, target_group_id=None):

    conn = get_connection()

    conn.execute("""
        DELETE FROM required_groups
        WHERE id = ?
        AND (? IS NULL OR target_group_id = ?)
    """, (required_group_id, target_group_id, target_group_id))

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
        INSERT INTO source_groups (
            group_id,
            group_name,
            username,
            added_by,
            target_group_id,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, 'active', ?)

        ON CONFLICT(group_id)
        DO UPDATE SET
            group_name = excluded.group_name,
            username = excluded.username,
            added_by = excluded.added_by,
            target_group_id = excluded.target_group_id,
            status = 'active'
    """, (
        group_id,
        group_name,
        username,
        added_by,
        target_group_id,
        current_time()
    ))

    conn.commit()
    conn.close()


def get_source_groups():

    conn = get_connection()

    rows = conn.execute("""
        SELECT *
        FROM source_groups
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
    now = current_time()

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
        current_time()
    ))

    conn.commit()
    conn.close()


# ==========================================
# DATABASE STATISTICS
# ==========================================

def get_database_statistics():

    conn = get_connection()

    stats = {}

    stats["target_groups"] = conn.execute("""
        SELECT COUNT(*)
        FROM target_groups
        WHERE chat_type IN ('group', 'supergroup')
        AND status = 'active'
    """).fetchone()[0]

    stats["target_channels"] = conn.execute("""
        SELECT COUNT(*)
        FROM target_groups
        WHERE chat_type = 'channel'
        AND status = 'active'
    """).fetchone()[0]

    stats["required_channels"] = conn.execute("""
        SELECT COUNT(*)
        FROM required_channels
    """).fetchone()[0]

    stats["required_groups"] = conn.execute("""
        SELECT COUNT(*)
        FROM required_groups
    """).fetchone()[0]

    stats["source_groups"] = conn.execute("""
        SELECT COUNT(*)
        FROM source_groups
    """).fetchone()[0]

    stats["users"] = conn.execute("""
        SELECT COUNT(*)
        FROM users
        WHERE is_bot = 0
    """).fetchone()[0]

    stats["private_users"] = conn.execute("""
        SELECT COUNT(*)
        FROM users
        WHERE is_bot = 0
        AND private_chat_started = 1
    """).fetchone()[0]

    stats["verified_users"] = conn.execute("""
        SELECT COUNT(DISTINCT user_id)
        FROM user_group_status
        WHERE verification_status = 'verified'
    """).fetchone()[0]

    stats["restricted_users"] = conn.execute("""
        SELECT COUNT(*)
        FROM user_group_status
        WHERE restriction_status = 'restricted'
    """).fetchone()[0]

    stats["verification_history"] = conn.execute("""
        SELECT COUNT(*)
        FROM verification_history
    """).fetchone()[0]

    stats["backup_records"] = conn.execute("""
        SELECT COUNT(*)
        FROM backup_records
    """).fetchone()[0]

    conn.close()

    return stats


# ==========================================
# APPLICATION SETTINGS
# ==========================================

def get_setting(setting_key, default=None):

    conn = get_connection()

    row = conn.execute("""
        SELECT setting_value
        FROM app_settings
        WHERE setting_key = ?
    """, (setting_key,)).fetchone()

    conn.close()

    if row is None:
        return default

    return row["setting_value"]


def set_setting(setting_key, setting_value):

    conn = get_connection()

    conn.execute("""
        INSERT INTO app_settings (
            setting_key,
            setting_value,
            updated_at
        )
        VALUES (?, ?, ?)

        ON CONFLICT(setting_key)
        DO UPDATE SET
            setting_value = excluded.setting_value,
            updated_at = excluded.updated_at
    """, (
        setting_key,
        str(setting_value),
        current_time()
    ))

    conn.commit()
    conn.close()


def is_auto_backup_enabled():

    value = get_setting(
        "auto_backup_enabled",
        "1" if AUTO_BACKUP_ENABLED else "0"
    )

    return value == "1"


# ==========================================
# END DATABASE SYSTEM
# ==========================================

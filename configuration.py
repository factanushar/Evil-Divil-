import os

# ==========================================
# FORCE JOIN MANAGER
# MAIN CONFIGURATION
# ==========================================

# BOT DETAILS
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
BOT_NAME = "Force Join Manager"

# MAIN ADMINS
MAIN_ADMIN_IDS = (6095020876, 7331380618)

# Primary Admin (backup delivery etc.)
MAIN_ADMIN_ID = MAIN_ADMIN_IDS[0]

# DATABASE
DATABASE_FILE = "database/forcejoin.db"

# BACKUP SETTINGS
BACKUP_DIR = "backups"
AUTO_BACKUP_ENABLED = True
BACKUP_TIME = "00:00"
BACKUP_TIMEZONE = "Asia/Kolkata"

# BOT SETTINGS
VERIFY_BUTTON_TEXT = "🔐 VERIFY NOW"
START_COMMAND = "/start"

# RESTRICTION SETTINGS
AUTO_RESTRICT = True
AUTO_UNRESTRICT = True

# MEMBERSHIP CHECK
VERIFY_ON_MESSAGE = True

# PAGINATION
USERS_PER_PAGE = 10
GROUPS_PER_PAGE = 10

# LOGGING
LOG_LEVEL = "INFO"

# ==========================================
# VALIDATION
# ==========================================

if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN is missing. Set it in hosting Environment Variables."
    )

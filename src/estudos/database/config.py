"""Database location, configurable through an environment variable."""

import os
from pathlib import Path

ENV_VAR = "ESTUDOS_DB_PATH"
DEFAULT_DIR_NAME = ".estudos"
DEFAULT_FILE_NAME = "estudos.db"


def get_database_path() -> Path:
    """Return the database file path.

    Uses ESTUDOS_DB_PATH when set, otherwise ~/.estudos/estudos.db.
    """
    custom = os.environ.get(ENV_VAR)
    if custom:
        return Path(custom).expanduser()
    return Path.home() / DEFAULT_DIR_NAME / DEFAULT_FILE_NAME

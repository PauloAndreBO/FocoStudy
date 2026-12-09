"""Engine creation and schema initialization."""

from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import URL

from estudos.database.models import Base

MEMORY = ":memory:"


def _enable_foreign_keys(dbapi_connection, connection_record) -> None:
    # SQLite ignores foreign keys unless this is set on every connection.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database: Path | str) -> Engine:
    """Create an SQLite engine for a file path or ':memory:'."""
    if str(database) != MEMORY:
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(database)))
    event.listen(engine, "connect", _enable_foreign_keys)
    return engine


def init_db(engine: Engine) -> None:
    """Create all tables that do not exist yet."""
    Base.metadata.create_all(engine)

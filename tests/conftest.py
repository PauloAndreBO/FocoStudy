import pytest
from sqlalchemy.orm import Session

from estudos.database.connection import create_db_engine, init_db


@pytest.fixture
def engine():
    """Isolated in-memory database: never touches the real data."""
    engine = create_db_engine(":memory:")
    init_db(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    with Session(engine) as session:
        yield session

from pathlib import Path

from estudos.database.config import ENV_VAR, get_database_path
from estudos.database.connection import create_db_engine, init_db


def test_env_var_overrides_default_path(monkeypatch, tmp_path):
    custom = tmp_path / "custom.db"
    monkeypatch.setenv(ENV_VAR, str(custom))
    assert get_database_path() == custom


def test_default_path_is_inside_user_home(monkeypatch, tmp_path):
    monkeypatch.delenv(ENV_VAR, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert get_database_path() == tmp_path / ".estudos" / "estudos.db"


def test_engine_creates_missing_parent_directory(tmp_path):
    db_path = tmp_path / "nested" / "dir" / "estudos.db"
    engine = create_db_engine(db_path)
    init_db(engine)
    engine.dispose()
    assert db_path.exists()

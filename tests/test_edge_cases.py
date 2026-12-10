import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from estudos.cli import main as cli_main
from estudos.cli.main import app
from estudos.database.config import ENV_VAR, get_database_path
from estudos.database.connection import create_db_engine
from estudos.database.models import Review, Topic
from estudos.database.repository import (
    MAX_TITLE_LENGTH,
    add_topic,
    list_topics,
    record_review,
)

DAY = date(2026, 1, 10)
runner = CliRunner()


@pytest.fixture
def cli_environment(monkeypatch, tmp_path):
    """Temporary database and fixed 'today' for tests that call the CLI."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path / "cli-test.db"))
    monkeypatch.setattr(cli_main, "get_today", lambda: DAY)


def run(*args):
    return runner.invoke(app, list(args))


# --- Repository: unusual input -------------------------------------------


def test_sql_metacharacters_in_title_are_stored_literally(session):
    nasty = "Robert'); DROP TABLE topics;--"
    topic = add_topic(session, nasty, DAY)
    session.commit()
    assert session.get(Topic, topic.id).title == nasty
    add_topic(session, "Outro", DAY)  # table is still there and working
    assert session.scalar(select(func.count()).select_from(Topic)) == 2


@pytest.mark.parametrize(
    "title",
    ["C\u00e1lculo \u2014 s\u00e9ries", "\u65e5\u672c\u8a9e", "\U0001F600 revisar"],
    ids=["accents", "cjk", "emoji"],
)
def test_unicode_titles_round_trip(session, title):
    topic = add_topic(session, title, DAY)
    session.commit()
    session.expire_all()
    assert session.get(Topic, topic.id).title == title


def test_title_with_exactly_max_length_is_accepted(session):
    topic = add_topic(session, "a" * MAX_TITLE_LENGTH, DAY)
    session.commit()
    assert len(topic.title) == MAX_TITLE_LENGTH


def test_duplicate_titles_are_allowed(session):
    first = add_topic(session, "Derivadas", DAY)
    second = add_topic(session, "Derivadas", DAY)
    assert first.id != second.id
    assert len(list_topics(session)) == 2


def test_reviewing_twice_on_same_day_counts_two_repetitions(session):
    """Documents a known limitation: nothing blocks a second review on the same day."""
    topic = add_topic(session, "Derivadas", DAY)
    record_review(session, topic.id, 5, DAY)
    record_review(session, topic.id, 5, DAY)
    assert topic.repetitions == 2
    assert topic.interval_days == 6
    assert topic.next_review_on == date(2026, 1, 16)
    assert len(topic.reviews) == 2


# --- Configuration -------------------------------------------------------


def test_empty_env_var_falls_back_to_default_path(monkeypatch, tmp_path):
    monkeypatch.setenv(ENV_VAR, "")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert get_database_path() == tmp_path / ".estudos" / "estudos.db"


# --- CLI: unexpected situations ------------------------------------------


def test_overdue_topic_is_listed_with_original_due_date(cli_environment, monkeypatch):
    run("adicionar", "Derivadas")
    monkeypatch.setattr(cli_main, "get_today", lambda: date(2026, 1, 20))
    result = run("hoje")
    assert "Para revisar hoje (20/01/2026): 1" in result.output
    assert "10/01/2026" in result.output


def test_late_review_counts_interval_from_review_day(cli_environment, monkeypatch):
    run("adicionar", "Derivadas")
    run("revisar", "1", "4")
    monkeypatch.setattr(cli_main, "get_today", lambda: date(2026, 1, 20))
    result = run("revisar", "1", "4")
    assert "Próxima revisão: 26/01/2026 (em 6 dias)" in result.output


def test_cli_review_persists_history_in_database(cli_environment, tmp_path):
    run("adicionar", "Derivadas")
    run("revisar", "1", "4")
    engine = create_db_engine(tmp_path / "cli-test.db")
    try:
        with Session(engine) as session:
            reviews = list(session.scalars(select(Review)))
    finally:
        engine.dispose()
    assert len(reviews) == 1
    assert reviews[0].quality == 4
    assert reviews[0].reviewed_on == DAY
    assert reviews[0].interval_after == 1


def test_corrupted_database_shows_friendly_message(cli_environment, tmp_path):
    (tmp_path / "cli-test.db").write_bytes(b"this is not a sqlite database" * 100)
    result = run("hoje")
    assert result.exit_code == 1
    assert "banco de dados" in result.output


def test_huge_topic_id_is_rejected_as_usage_error(cli_environment):
    result = run("revisar", "99999999999999999999", "4")
    assert result.exit_code == 2


def test_largest_valid_topic_id_is_reported_as_not_found(cli_environment):
    result = run("revisar", "9223372036854775807", "4")
    assert result.exit_code == 1
    assert "não encontrado" in result.output


def test_cli_rejects_title_too_long(cli_environment):
    result = run("adicionar", "a" * (MAX_TITLE_LENGTH + 1))
    assert result.exit_code == 1
    assert "Erro" in result.output
    assert "Nenhum tópico cadastrado" in run("listar").output


def test_cli_rejects_subject_too_long(cli_environment):
    result = run("adicionar", "Derivadas", "-m", "a" * 101)
    assert result.exit_code == 1
    assert "Erro" in result.output


def test_module_entry_point_runs():
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(
        [sys.executable, "-m", "estudos", "--help"],
        capture_output=True,
        encoding="utf-8",
        env=env,
        timeout=60,
    )
    assert result.returncode == 0
    assert "adicionar" in result.stdout
from datetime import date

import pytest
from typer.testing import CliRunner

from estudos.cli import main as cli_main
from estudos.cli.main import app
from estudos.database.config import ENV_VAR

TODAY = date(2026, 1, 10)
runner = CliRunner()


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """Every CLI test uses a temporary database and a fixed 'today'."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path / "cli-test.db"))
    monkeypatch.setattr(cli_main, "get_today", lambda: TODAY)


def run(*args):
    return runner.invoke(app, list(args))


def test_help_lists_commands():
    result = run("--help")
    assert result.exit_code == 0
    for command in ("adicionar", "hoje", "revisar", "listar"):
        assert command in result.output


def test_no_arguments_shows_help():
    result = run()
    assert "adicionar" in result.output


def test_add_topic():
    result = run("adicionar", "Derivadas")
    assert result.exit_code == 0
    assert "Tópico 1 cadastrado: Derivadas" in result.output


@pytest.mark.parametrize("title", ["", "   "], ids=["empty", "blank"])
def test_add_rejects_invalid_title(title):
    result = run("adicionar", title)
    assert result.exit_code == 1
    assert "Erro" in result.output
    assert "Nenhum tópico cadastrado" in run("listar").output


def test_due_when_empty():
    result = run("hoje")
    assert result.exit_code == 0
    assert "Nenhum tópico para revisar hoje" in result.output


def test_due_lists_topics_added_today():
    run("adicionar", "Derivadas", "-m", "Cálculo")
    run("adicionar", "Integrais")
    result = run("hoje")
    assert result.exit_code == 0
    assert "Para revisar hoje (10/01/2026): 2" in result.output
    assert "Derivadas" in result.output
    assert "Integrais" in result.output


def test_review_schedules_next_review_and_updates_due_list(monkeypatch):
    run("adicionar", "Derivadas")
    result = run("revisar", "1", "4")
    assert result.exit_code == 0
    assert "Próxima revisão: 11/01/2026 (em 1 dia)" in result.output
    assert "Nenhum tópico para revisar hoje" in run("hoje").output

    monkeypatch.setattr(cli_main, "get_today", lambda: date(2026, 1, 11))
    assert "Derivadas" in run("hoje").output
    result = run("revisar", "1", "4")
    assert "Próxima revisão: 17/01/2026 (em 6 dias)" in result.output


def test_review_with_low_quality_restarts_sequence():
    run("adicionar", "Derivadas")
    result = run("revisar", "1", "2")
    assert result.exit_code == 0
    assert "reiniciada" in result.output
    assert "Próxima revisão: 11/01/2026 (em 1 dia)" in result.output


def test_review_unknown_topic():
    result = run("revisar", "99", "4")
    assert result.exit_code == 1
    assert "não encontrado" in result.output


@pytest.mark.parametrize(
    ("topic_id", "quality"),
    [("1", "6"), ("1", "abc"), ("0", "4")],
    ids=["quality-too-high", "quality-not-a-number", "id-below-one"],
)
def test_review_rejects_invalid_arguments(topic_id, quality):
    result = run("revisar", topic_id, quality)
    assert result.exit_code == 2


def test_list_when_empty():
    result = run("listar")
    assert result.exit_code == 0
    assert "Nenhum tópico cadastrado" in result.output


def test_list_filters_by_subject():
    run("adicionar", "Derivadas", "-m", "Cálculo")
    run("adicionar", "Cinemática", "--materia", "Física")
    everything = run("listar").output
    assert "Derivadas" in everything
    assert "Cinemática" in everything
    filtered = run("listar", "-m", "Física").output
    assert "Cinemática" in filtered
    assert "Derivadas" not in filtered


def test_database_is_created_at_configured_path(tmp_path):
    run("adicionar", "Derivadas")
    assert (tmp_path / "cli-test.db").exists()


def test_database_error_shows_friendly_message(monkeypatch, tmp_path):
    monkeypatch.setenv(ENV_VAR, str(tmp_path))  # a directory, not a file
    result = run("hoje")
    assert result.exit_code == 1
    assert "banco de dados" in result.output
    assert "Traceback" not in result.output
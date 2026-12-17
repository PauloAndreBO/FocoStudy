"""Command-line interface (Typer). User-facing messages are in Portuguese."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Annotated, NoReturn

import typer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from estudos.core.sm2 import MAX_QUALITY, MIN_QUALITY, PASSING_QUALITY
from estudos.database.config import get_database_path
from estudos.database.connection import create_db_engine, init_db
from estudos.database.repository import (
    MAX_SUBJECT_LENGTH,
    MAX_TITLE_LENGTH,
    TopicNotFoundError,
    add_topic,
    list_due_topics,
    list_topics,
    record_review,
)

MAX_TOPIC_ID = 2**63 - 1  # largest integer SQLite can store

app = typer.Typer(
    help="Organizador de estudos com repetição espaçada (algoritmo SM-2).",
    no_args_is_help=True,
    add_completion=False,
)


def get_today() -> date:
    """The only place that reads the clock (tests replace this function)."""
    return date.today()


def fail(message: str) -> NoReturn:
    typer.echo(f"Erro: {message}", err=True)
    raise typer.Exit(code=1)


@contextmanager
def open_session() -> Iterator[Session]:
    """One transaction per command: commit on success, rollback on error."""
    path = get_database_path()
    engine = None
    try:
        engine = create_db_engine(path)
        init_db(engine)
        with Session(engine, expire_on_commit=False) as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise
    except (SQLAlchemyError, OSError) as exc:
        fail(f"não foi possível acessar o banco de dados em {path} ({type(exc).__name__}).")
    finally:
        if engine is not None:
            engine.dispose()


def format_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def days_label(days: int) -> str:
    return f"{days} dia" if days == 1 else f"{days} dias"


def format_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [
        max(len(header), *(len(row[index]) for row in rows))
        for index, header in enumerate(headers)
    ]
    lines = ["  ".join(h.ljust(w) for h, w in zip(headers, widths))]
    lines.append("  ".join("-" * w for w in widths))
    for row in rows:
        lines.append("  ".join(c.ljust(w) for c, w in zip(row, widths)))
    return "\n".join(line.rstrip() for line in lines)


@app.command("adicionar")
def add(
    title: Annotated[
        str, typer.Argument(metavar="TÍTULO", help="Título do tópico estudado.")
    ],
    subject: Annotated[
        str | None,
        typer.Option("--materia", "-m", help="Matéria do tópico (opcional)."),
    ] = None,
) -> None:
    """Cadastra um tópico de estudo (ele já aparece para revisar hoje)."""
    try:
        with open_session() as session:
            topic = add_topic(session, title, get_today(), subject)
    except ValueError:
        fail(
            f"o título deve ter de 1 a {MAX_TITLE_LENGTH} caracteres "
            f"e a matéria, no máximo {MAX_SUBJECT_LENGTH}."
        )
    typer.echo(f"Tópico {topic.id} cadastrado: {topic.title}")
    typer.echo("Use 'estudos hoje' para ver o que revisar.")


@app.command("hoje")
def due() -> None:
    """Lista os tópicos que precisam ser revisados hoje."""
    today = get_today()
    with open_session() as session:
        topics = list_due_topics(session, today)
    if not topics:
        typer.echo("Nenhum tópico para revisar hoje.")
        return
    typer.echo(f"Para revisar hoje ({format_date(today)}): {len(topics)}")
    typer.echo("")
    rows = [
        [str(t.id), t.subject or "-", t.title, format_date(t.next_review_on)]
        for t in topics
    ]
    typer.echo(format_table(["ID", "Matéria", "Tópico", "Prevista"], rows))


@app.command("revisar")
def review_topic(
    topic_id: Annotated[
        int,
        typer.Argument(
            min=1,
            max=MAX_TOPIC_ID,
            metavar="ID",
            help="ID do tópico (veja em 'estudos listar').",
        ),
    ],
    quality: Annotated[
        int,
        typer.Argument(
            min=MIN_QUALITY,
            max=MAX_QUALITY,
            metavar="NOTA",
            help="Nota de 0 a 5: 5 = lembrei perfeitamente, "
            "3 = acertei com muita dificuldade, 0 = esqueci tudo.",
        ),
    ],
) -> None:
    """Registra uma revisão e calcula a próxima data."""
    try:
        with open_session() as session:
            topic = record_review(session, topic_id, quality, get_today())
    except TopicNotFoundError:
        fail(
            f"tópico {topic_id} não encontrado. "
            "Use 'estudos listar' para ver os IDs."
        )
    typer.echo(f"Revisão registrada: {topic.title} (nota {quality})")
    if quality < PASSING_QUALITY:
        typer.echo(
            f"Nota abaixo de {PASSING_QUALITY}: a sequência de revisões foi reiniciada."
        )
    typer.echo(
        f"Próxima revisão: {format_date(topic.next_review_on)} "
        f"(em {days_label(topic.interval_days)})"
    )


@app.command("listar")
def list_all(
    subject: Annotated[
        str | None,
        typer.Option("--materia", "-m", help="Mostra só os tópicos desta matéria."),
    ] = None,
) -> None:
    """Lista todos os tópicos cadastrados."""
    with open_session() as session:
        topics = list_topics(session, subject)
    if not topics:
        if subject:
            typer.echo(f"Nenhum tópico encontrado para a matéria '{subject}'.")
        else:
            typer.echo("Nenhum tópico cadastrado ainda. Use 'estudos adicionar'.")
        return
    typer.echo(f"Tópicos cadastrados: {len(topics)}")
    typer.echo("")
    rows = [
        [
            str(t.id),
            t.subject or "-",
            t.title,
            format_date(t.next_review_on),
            str(t.repetitions),
        ]
        for t in topics
    ]
    typer.echo(
        format_table(["ID", "Matéria", "Tópico", "Próxima revisão", "Sequência"], rows)
    )
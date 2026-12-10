r"""Create a demo database (used to record the README GIF).

Requires ESTUDOS_DB_PATH so the real database is never touched.

Usage (PowerShell):
    $env:ESTUDOS_DB_PATH = "$env:TEMP\estudos-demo.db"
    python scripts\seed_demo.py
"""

import os
import sys
from datetime import date, timedelta

from sqlalchemy.orm import Session

from estudos.core.sm2 import ReviewState, review
from estudos.database.config import ENV_VAR, get_database_path
from estudos.database.connection import create_db_engine, init_db
from estudos.database.repository import add_topic, list_topics, record_review

# (title, subject, qualities of past on-time reviews)
DEMO_TOPICS = [
    ("Derivadas", "Cálculo", [5, 4, 5]),
    ("Integrais por partes", "Cálculo", [4, 3]),
    ("Leis de Newton", "Física", [3]),
    ("Termodinâmica", "Física", []),
]


def total_days(qualities: list[int]) -> int:
    """Days between creation and the next review, with on-time reviews."""
    state = ReviewState()
    total = 0
    for quality in qualities:
        state = review(state, quality, date(2000, 1, 1))
        total += state.interval_days
    return total


def seed(session: Session, today: date) -> None:
    """Create topics whose schedule makes all of them due today."""
    for title, subject, qualities in DEMO_TOPICS:
        start = today - timedelta(days=total_days(qualities))
        topic = add_topic(session, title, start, subject)
        day = start
        for quality in qualities:
            record_review(session, topic.id, quality, day)
            day = topic.next_review_on


def main() -> int:
    if not os.environ.get(ENV_VAR):
        print(
            f"Defina {ENV_VAR} antes, para nao tocar nos dados reais.",
            file=sys.stderr,
        )
        return 1
    engine = create_db_engine(get_database_path())
    try:
        init_db(engine)
        with Session(engine) as session:
            if list_topics(session):
                print(
                    "O banco de demonstracao ja tem topicos; apague o arquivo.",
                    file=sys.stderr,
                )
                return 1
            seed(session, date.today())
            session.commit()
    finally:
        engine.dispose()
    print(f"Banco de demonstracao criado em {get_database_path()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
"""Data access functions.

These functions never commit: the caller (CLI) controls the transaction, so
a review and its history entry are saved or discarded together.
"""

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from estudos.core.sm2 import ReviewState, review
from estudos.database.models import Review, Topic

# Must match the column sizes in models.py (a test checks this).
MAX_TITLE_LENGTH = 200
MAX_SUBJECT_LENGTH = 100


class TopicNotFoundError(LookupError):
    def __init__(self, topic_id: int) -> None:
        super().__init__(f"topic {topic_id} not found")
        self.topic_id = topic_id


def _require_date(name: str, value: date) -> None:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise TypeError(f"{name} must be a datetime.date, got {type(value).__name__}")


def add_topic(
    session: Session, title: str, created_on: date, subject: str | None = None
) -> Topic:
    """Create a topic that is due on the day it was created."""
    _require_date("created_on", created_on)

    clean_title = title.strip()
    if not clean_title:
        raise ValueError("title must not be empty")
    if len(clean_title) > MAX_TITLE_LENGTH:
        raise ValueError(f"title must have at most {MAX_TITLE_LENGTH} characters")

    clean_subject = subject.strip() if subject is not None else None
    if not clean_subject:
        clean_subject = None
    elif len(clean_subject) > MAX_SUBJECT_LENGTH:
        raise ValueError(f"subject must have at most {MAX_SUBJECT_LENGTH} characters")

    topic = Topic(
        title=clean_title,
        subject=clean_subject,
        created_on=created_on,
        next_review_on=created_on,
    )
    session.add(topic)
    session.flush()
    return topic


def get_topic(session: Session, topic_id: int) -> Topic | None:
    return session.get(Topic, topic_id)


def list_topics(session: Session, subject: str | None = None) -> list[Topic]:
    """List all topics, optionally filtered by exact subject."""
    statement = select(Topic).order_by(Topic.id)
    if subject is not None:
        statement = statement.where(Topic.subject == subject.strip())
    return list(session.scalars(statement))


def list_due_topics(session: Session, today: date) -> list[Topic]:
    """Topics whose next review date is today or earlier (oldest first)."""
    _require_date("today", today)
    statement = (
        select(Topic)
        .where(Topic.next_review_on <= today)
        .order_by(Topic.next_review_on, Topic.id)
    )
    return list(session.scalars(statement))


def record_review(
    session: Session, topic_id: int, quality: int, today: date
) -> Topic:
    """Apply SM-2 to a topic and append the review to its history."""
    topic = session.get(Topic, topic_id)
    if topic is None:
        raise TopicNotFoundError(topic_id)

    state = ReviewState(
        repetitions=topic.repetitions,
        easiness_factor=topic.easiness_factor,
        interval_days=topic.interval_days,
        next_review_on=topic.next_review_on,
    )
    new_state = review(state, quality, today)  # validates quality and today

    topic.repetitions = new_state.repetitions
    topic.easiness_factor = new_state.easiness_factor
    topic.interval_days = new_state.interval_days
    topic.next_review_on = new_state.next_review_on
    topic.reviews.append(
        Review(
            reviewed_on=today,
            quality=quality,
            ef_after=new_state.easiness_factor,
            interval_after=new_state.interval_days,
        )
    )
    session.flush()
    return topic

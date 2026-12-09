from datetime import date, datetime

import pytest
from sqlalchemy import func, select

from estudos.database.models import Review, Topic
from estudos.database.repository import (
    MAX_SUBJECT_LENGTH,
    MAX_TITLE_LENGTH,
    TopicNotFoundError,
    add_topic,
    get_topic,
    list_due_topics,
    list_topics,
    record_review,
)

DAY = date(2026, 1, 10)


def test_add_topic_sets_defaults_and_is_due_on_creation(session):
    topic = add_topic(session, "Derivadas", DAY, "Calculo")
    assert topic.id is not None
    assert topic.subject == "Calculo"
    assert topic.created_on == DAY
    assert topic.next_review_on == DAY
    assert topic.repetitions == 0
    assert topic.easiness_factor == 2.5
    assert topic.interval_days == 0


@pytest.mark.parametrize(
    ("title", "subject", "expected_title", "expected_subject"),
    [
        pytest.param("  Derivadas  ", "  Calculo  ", "Derivadas", "Calculo", id="strips"),
        pytest.param("Derivadas", "   ", "Derivadas", None, id="blank-subject"),
        pytest.param("Derivadas", None, "Derivadas", None, id="no-subject"),
    ],
)
def test_add_topic_normalizes_text(
    session, title, subject, expected_title, expected_subject
):
    topic = add_topic(session, title, DAY, subject)
    assert topic.title == expected_title
    assert topic.subject == expected_subject


@pytest.mark.parametrize(
    "title",
    ["", "   ", "a" * (MAX_TITLE_LENGTH + 1)],
    ids=["empty", "blank", "too-long"],
)
def test_add_topic_rejects_invalid_title(session, title):
    with pytest.raises(ValueError):
        add_topic(session, title, DAY)


def test_add_topic_rejects_subject_too_long(session):
    with pytest.raises(ValueError):
        add_topic(session, "Derivadas", DAY, "a" * (MAX_SUBJECT_LENGTH + 1))


@pytest.mark.parametrize(
    "created_on",
    [datetime(2026, 1, 10, 8, 0), "2026-01-10", None],
    ids=["datetime", "string", "none"],
)
def test_add_topic_rejects_invalid_date(session, created_on):
    with pytest.raises(TypeError):
        add_topic(session, "Derivadas", created_on)


def test_length_limits_match_the_columns():
    assert Topic.__table__.c.title.type.length == MAX_TITLE_LENGTH
    assert Topic.__table__.c.subject.type.length == MAX_SUBJECT_LENGTH


def test_list_due_topics_filters_and_orders(session):
    add_topic(session, "B", date(2026, 1, 10))
    add_topic(session, "A", date(2026, 1, 8))
    add_topic(session, "C", date(2026, 1, 12))
    titles = [topic.title for topic in list_due_topics(session, DAY)]
    assert titles == ["A", "B"]


def test_list_due_topics_empty(session):
    assert list_due_topics(session, DAY) == []


def test_record_review_updates_state_and_history(session):
    topic = add_topic(session, "Derivadas", DAY)
    record_review(session, topic.id, 5, DAY)
    assert topic.repetitions == 1
    assert topic.easiness_factor == 2.6
    assert topic.interval_days == 1
    assert topic.next_review_on == date(2026, 1, 11)
    assert len(topic.reviews) == 1
    entry = topic.reviews[0]
    assert entry.reviewed_on == DAY
    assert entry.quality == 5
    assert entry.ef_after == 2.6
    assert entry.interval_after == 1


def test_reviewed_topic_leaves_and_returns_to_due_list(session):
    topic = add_topic(session, "Derivadas", DAY)
    record_review(session, topic.id, 4, DAY)
    assert list_due_topics(session, DAY) == []
    assert list_due_topics(session, date(2026, 1, 11)) == [topic]


def test_sequence_of_reviews_builds_history_in_order(session):
    topic = add_topic(session, "Derivadas", DAY)
    today = DAY
    for quality in (4, 5, 4):
        record_review(session, topic.id, quality, today)
        today = topic.next_review_on
    assert [entry.quality for entry in topic.reviews] == [4, 5, 4]
    assert [entry.interval_after for entry in topic.reviews] == [1, 6, 16]
    assert topic.next_review_on == date(2026, 2, 2)


def test_failed_review_restarts_but_keeps_easiness_factor(session):
    topic = add_topic(session, "Derivadas", DAY)
    record_review(session, topic.id, 4, date(2026, 1, 10))
    record_review(session, topic.id, 4, date(2026, 1, 11))
    record_review(session, topic.id, 1, date(2026, 1, 17))
    assert topic.repetitions == 0
    assert topic.interval_days == 1
    assert topic.easiness_factor == 2.5
    assert topic.next_review_on == date(2026, 1, 18)
    assert len(topic.reviews) == 3
    assert topic.reviews[-1].quality == 1


def test_record_review_unknown_topic(session):
    with pytest.raises(TopicNotFoundError):
        record_review(session, 999, 4, DAY)


@pytest.mark.parametrize("quality", [-1, 6])
def test_invalid_quality_changes_nothing(session, quality):
    topic = add_topic(session, "Derivadas", DAY)
    with pytest.raises(ValueError):
        record_review(session, topic.id, quality, DAY)
    assert topic.repetitions == 0
    assert topic.reviews == []
    assert session.scalar(select(func.count()).select_from(Review)) == 0


def test_rollback_discards_state_and_history_together(session):
    topic = add_topic(session, "Derivadas", DAY)
    session.commit()
    record_review(session, topic.id, 5, DAY)
    session.rollback()
    assert topic.repetitions == 0
    assert topic.reviews == []


def test_list_topics_with_and_without_subject_filter(session):
    add_topic(session, "Derivadas", DAY, "Calculo")
    add_topic(session, "Integrais", DAY, "Calculo")
    add_topic(session, "Cinematica", DAY, "Fisica")
    assert [t.title for t in list_topics(session)] == [
        "Derivadas",
        "Integrais",
        "Cinematica",
    ]
    assert [t.title for t in list_topics(session, "Calculo")] == [
        "Derivadas",
        "Integrais",
    ]


def test_get_topic_missing_returns_none(session):
    assert get_topic(session, 999) is None

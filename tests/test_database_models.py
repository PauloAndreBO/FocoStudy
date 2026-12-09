from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from estudos.database.models import Review, Topic

DAY = date(2026, 1, 10)


def make_topic(**overrides) -> Topic:
    values = {"title": "Derivadas", "created_on": DAY, "next_review_on": DAY}
    values.update(overrides)
    return Topic(**values)


def make_review(**overrides) -> Review:
    values = {
        "reviewed_on": DAY,
        "quality": 4,
        "ef_after": 2.5,
        "interval_after": 1,
    }
    values.update(overrides)
    return Review(**values)


def test_topic_defaults(session):
    topic = make_topic()
    session.add(topic)
    session.commit()
    assert topic.id is not None
    assert topic.subject is None
    assert topic.repetitions == 0
    assert topic.easiness_factor == 2.5
    assert topic.interval_days == 0


def test_topic_and_review_relationship(session):
    topic = make_topic()
    review = make_review()
    topic.reviews.append(review)
    session.add(topic)
    session.commit()
    assert review.topic_id == topic.id
    assert review.topic is topic
    assert topic.reviews == [review]


def test_deleting_topic_removes_its_reviews(session):
    topic = make_topic()
    topic.reviews.append(make_review())
    session.add(topic)
    session.commit()
    session.delete(topic)
    session.commit()
    assert session.scalar(select(func.count()).select_from(Review)) == 0


def test_foreign_key_is_enforced(session):
    session.add(make_review(topic_id=999))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("quality", [0, 5])
def test_review_quality_boundaries_are_accepted(session, quality):
    topic = make_topic()
    topic.reviews.append(make_review(quality=quality))
    session.add(topic)
    session.commit()
    assert topic.reviews[0].quality == quality


@pytest.mark.parametrize("quality", [-1, 6])
def test_review_quality_out_of_range_is_rejected(session, quality):
    topic = make_topic()
    topic.reviews.append(make_review(quality=quality))
    session.add(topic)
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("easiness_factor", [1.0, 1.29])
def test_topic_easiness_factor_below_minimum_is_rejected(session, easiness_factor):
    session.add(make_topic(easiness_factor=easiness_factor))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("field", ["interval_days", "repetitions"])
def test_topic_negative_values_are_rejected(session, field):
    session.add(make_topic(**{field: -1}))
    with pytest.raises(IntegrityError):
        session.commit()

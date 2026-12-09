from dataclasses import FrozenInstanceError
from datetime import date, datetime, timedelta

import pytest

from estudos.core.sm2 import ReviewState, review

TODAY = date(2026, 1, 10)


@pytest.mark.parametrize(
    ("state", "quality", "expected"),
    [
        pytest.param(
            ReviewState(), 5,
            ReviewState(1, 2.6, 1, date(2026, 1, 11)),
            id="new-q5",
        ),
        pytest.param(
            ReviewState(), 4,
            ReviewState(1, 2.5, 1, date(2026, 1, 11)),
            id="new-q4",
        ),
        pytest.param(
            ReviewState(), 3,
            ReviewState(1, 2.36, 1, date(2026, 1, 11)),
            id="new-q3-passes",
        ),
        pytest.param(
            ReviewState(), 2,
            ReviewState(0, 2.5, 1, date(2026, 1, 11)),
            id="new-q2-fails",
        ),
        pytest.param(
            ReviewState(), 0,
            ReviewState(0, 2.5, 1, date(2026, 1, 11)),
            id="new-q0-fails",
        ),
        pytest.param(
            ReviewState(1, 2.5, 1), 4,
            ReviewState(2, 2.5, 6, date(2026, 1, 16)),
            id="second-repetition",
        ),
        pytest.param(
            ReviewState(2, 2.5, 6), 5,
            ReviewState(3, 2.6, 15, date(2026, 1, 25)),
            id="third-repetition-q5",
        ),
        pytest.param(
            ReviewState(2, 2.5, 6), 3,
            ReviewState(3, 2.36, 15, date(2026, 1, 25)),
            id="interval-uses-ef-before-update",
        ),
        pytest.param(
            ReviewState(4, 2.5, 38), 1,
            ReviewState(0, 2.5, 1, date(2026, 1, 11)),
            id="late-stage-failure-resets",
        ),
        pytest.param(
            ReviewState(2, 1.3, 6), 3,
            ReviewState(3, 1.3, 8, date(2026, 1, 18)),
            id="easiness-floor-holds",
        ),
    ],
)
def test_review_single_step(state, quality, expected):
    assert review(state, quality, TODAY) == expected


@pytest.mark.parametrize(
    ("today", "expected_next"),
    [
        pytest.param(date(2026, 1, 31), date(2026, 2, 1), id="month-end"),
        pytest.param(date(2026, 12, 31), date(2027, 1, 1), id="year-end"),
        pytest.param(date(2028, 2, 28), date(2028, 2, 29), id="leap-year"),
        pytest.param(date(2027, 2, 28), date(2027, 3, 1), id="non-leap-year"),
    ],
)
def test_next_review_date_boundaries(today, expected_next):
    assert review(ReviewState(), 5, today).next_review_on == expected_next


@pytest.mark.parametrize(
    ("quality", "expected_steps"),
    [
        pytest.param(5, [(1, 2.6), (6, 2.7), (17, 2.8), (48, 2.9)], id="always-q5"),
        pytest.param(
            4, [(1, 2.5), (6, 2.5), (15, 2.5), (38, 2.5), (95, 2.5)], id="always-q4"
        ),
        pytest.param(3, [(1, 2.36), (6, 2.22), (14, 2.08), (30, 1.94)], id="always-q3"),
    ],
)
def test_sequence_of_on_time_reviews(quality, expected_steps):
    state = ReviewState()
    today = date(2026, 1, 1)
    for expected_interval, expected_ef in expected_steps:
        state = review(state, quality, today)
        assert state.interval_days == expected_interval
        assert state.easiness_factor == expected_ef
        assert state.next_review_on == today + timedelta(days=expected_interval)
        today = state.next_review_on


def test_failure_restarts_the_sequence():
    state = ReviewState()
    today = date(2026, 1, 1)
    for _ in range(3):
        state = review(state, 4, today)
        today = state.next_review_on
    assert (state.repetitions, state.interval_days) == (3, 15)

    state = review(state, 2, today)
    assert state.repetitions == 0
    assert state.interval_days == 1
    assert state.easiness_factor == 2.5
    assert state.next_review_on == today + timedelta(days=1)
    today = state.next_review_on

    state = review(state, 4, today)
    assert (state.repetitions, state.interval_days) == (1, 1)
    today = state.next_review_on

    state = review(state, 4, today)
    assert (state.repetitions, state.interval_days) == (2, 6)


@pytest.mark.parametrize("quality", [0, 2])
def test_failed_review_keeps_easiness_factor(quality):
    state = ReviewState(3, 2.36, 15)
    assert review(state, quality, TODAY).easiness_factor == 2.36


def test_late_review_counts_interval_from_review_date():
    state = ReviewState(2, 2.5, 6, date(2026, 1, 5))
    result = review(state, 4, date(2026, 1, 20))
    assert result.interval_days == 15
    assert result.next_review_on == date(2026, 2, 4)


def test_review_does_not_mutate_received_state():
    state = ReviewState(2, 2.5, 6)
    review(state, 5, TODAY)
    assert state == ReviewState(2, 2.5, 6)


def test_state_is_frozen():
    state = ReviewState()
    with pytest.raises(FrozenInstanceError):
        state.repetitions = 5


@pytest.mark.parametrize(
    "today",
    [datetime(2026, 1, 10, 12, 0), "2026-01-10", None],
    ids=["datetime", "string", "none"],
)
def test_rejects_invalid_today(today):
    with pytest.raises(TypeError):
        review(ReviewState(), 4, today)


@pytest.mark.parametrize("quality", [-1, 6])
def test_rejects_quality_out_of_range(quality):
    with pytest.raises(ValueError):
        review(ReviewState(), quality, TODAY)


@pytest.mark.parametrize("quality", [3.5, "4", True])
def test_rejects_quality_of_wrong_type(quality):
    with pytest.raises(TypeError):
        review(ReviewState(), quality, TODAY)

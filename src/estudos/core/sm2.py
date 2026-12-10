"""Pure SM-2 functions (no database, no CLI, no clock).

Source: P. A. Wozniak, "Application of a computer to improve the results
obtained in working with the SuperMemo method" (1990).
https://www-v1.supermemo.com/archives1990-2015/english/ol/sm2

Simplifications and interpretation choices (see README):
- Step 7 (repeat items scoring < 4 again on the same day) is not implemented.
- The interval uses the E-Factor from before the current review.
- After a failed review (q < 3) the item restarts at I(1) = 1 day, E-Factor unchanged.
- Intervals are counted from the review date, not from the scheduled date.
"""

import math
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

INITIAL_EASINESS_FACTOR = 2.5
MIN_EASINESS_FACTOR = 1.3
MIN_QUALITY = 0
MAX_QUALITY = 5
PASSING_QUALITY = 3
FIRST_INTERVAL_DAYS = 1
SECOND_INTERVAL_DAYS = 6


@dataclass(frozen=True)
class ReviewState:
    """Current SM-2 state of one topic.

    repetitions: consecutive successful reviews (the n of SM-2).
    interval_days: current interval in days (0 while never reviewed).
    next_review_on: None means the topic was never reviewed.
    """

    repetitions: int = 0
    easiness_factor: float = INITIAL_EASINESS_FACTOR
    interval_days: int = 0
    next_review_on: date | None = None


def validate_quality(quality: int) -> None:
    """Raise if quality is not an integer between 0 and 5."""
    if isinstance(quality, bool) or not isinstance(quality, int):
        raise TypeError(f"quality must be an int, got {type(quality).__name__}")
    if not MIN_QUALITY <= quality <= MAX_QUALITY:
        raise ValueError(
            f"quality must be between {MIN_QUALITY} and {MAX_QUALITY}, got {quality}"
        )


def calculate_easiness_factor(easiness_factor: float, quality: int) -> float:
    """Return the new E-Factor (step 5 of SM-2).

    EF' = EF + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), never below 1.3.
    Whether to apply it after a failed review (q < 3) is decided by the caller.
    """
    validate_quality(quality)
    delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    new_value = round(easiness_factor + delta, 2)
    return max(new_value, MIN_EASINESS_FACTOR)


def calculate_interval(
    repetition_number: int, previous_interval: int, easiness_factor: float
) -> int:
    """Return the next interval in days (step 3 of SM-2).

    repetition_number is the n of the repetition just completed (1-based):
    I(1) = 1, I(2) = 6, I(n) = ceil(I(n-1) * EF) for n > 2.
    The original text says to round fractions up to the nearest integer.
    """
    if isinstance(repetition_number, bool) or not isinstance(repetition_number, int):
        raise TypeError(
            f"repetition_number must be an int, got {type(repetition_number).__name__}"
        )
    if repetition_number < 1:
        raise ValueError(f"repetition_number must be >= 1, got {repetition_number}")
    if easiness_factor < MIN_EASINESS_FACTOR:
        raise ValueError(
            f"easiness_factor must be >= {MIN_EASINESS_FACTOR}, got {easiness_factor}"
        )

    if repetition_number == 1:
        return FIRST_INTERVAL_DAYS
    if repetition_number == 2:
        return SECOND_INTERVAL_DAYS

    if previous_interval < 1:
        raise ValueError(f"previous_interval must be >= 1, got {previous_interval}")
    # round(..., 6) removes float noise (e.g. 59.00000000000001) before ceil.
    return math.ceil(round(previous_interval * easiness_factor, 6))


def review(state: ReviewState, quality: int, today: date) -> ReviewState:
    """Return the new state after reviewing a topic on `today` with `quality`.

    Pure function: `today` is injected, nothing is read from the clock and
    the received state is never modified.
    """
    validate_quality(quality)
    if isinstance(today, datetime) or not isinstance(today, date):
        raise TypeError(f"today must be a datetime.date, got {type(today).__name__}")

    if quality < PASSING_QUALITY:
        repetitions = 0
        easiness_factor = state.easiness_factor
        interval_days = FIRST_INTERVAL_DAYS
    else:
        repetitions = state.repetitions + 1
        interval_days = calculate_interval(
            repetitions, state.interval_days, state.easiness_factor
        )
        easiness_factor = calculate_easiness_factor(state.easiness_factor, quality)

    return replace(
        state,
        repetitions=repetitions,
        easiness_factor=easiness_factor,
        interval_days=interval_days,
        next_review_on=today + timedelta(days=interval_days),
    )

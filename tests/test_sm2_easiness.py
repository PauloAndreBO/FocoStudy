import pytest

from estudos.core.sm2 import (
    INITIAL_EASINESS_FACTOR,
    calculate_easiness_factor,
)


@pytest.mark.parametrize(
    ("easiness_factor", "quality", "expected"),
    [
        pytest.param(INITIAL_EASINESS_FACTOR, 5, 2.6, id="q5-increases"),
        pytest.param(INITIAL_EASINESS_FACTOR, 4, 2.5, id="q4-unchanged"),
        pytest.param(INITIAL_EASINESS_FACTOR, 3, 2.36, id="q3-decreases"),
        pytest.param(INITIAL_EASINESS_FACTOR, 2, 2.18, id="q2-decreases"),
        pytest.param(INITIAL_EASINESS_FACTOR, 1, 1.96, id="q1-decreases"),
        pytest.param(INITIAL_EASINESS_FACTOR, 0, 1.7, id="q0-decreases"),
        pytest.param(1.3, 4, 1.3, id="floor-q4-stays"),
        pytest.param(1.3, 3, 1.3, id="floor-q3-clamped"),
        pytest.param(1.35, 3, 1.3, id="floor-near-limit-clamped"),
        pytest.param(1.4, 0, 1.3, id="floor-q0-clamped"),
        pytest.param(2.6, 5, 2.7, id="no-ceiling-2.6"),
        pytest.param(3.0, 5, 3.1, id="no-ceiling-3.0"),
    ],
)
def test_calculate_easiness_factor(easiness_factor, quality, expected):
    assert calculate_easiness_factor(easiness_factor, quality) == expected


@pytest.mark.parametrize("quality", [-1, 6, 100])
def test_rejects_quality_out_of_range(quality):
    with pytest.raises(ValueError):
        calculate_easiness_factor(2.5, quality)


@pytest.mark.parametrize("quality", [3.5, "4", None, True])
def test_rejects_non_integer_quality(quality):
    with pytest.raises(TypeError):
        calculate_easiness_factor(2.5, quality)

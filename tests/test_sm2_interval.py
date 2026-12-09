import pytest

from estudos.core.sm2 import calculate_interval


@pytest.mark.parametrize(
    ("repetition_number", "previous_interval", "easiness_factor", "expected"),
    [
        pytest.param(1, 0, 2.5, 1, id="first-repetition"),
        pytest.param(1, 50, 2.5, 1, id="first-ignores-previous"),
        pytest.param(2, 1, 2.5, 6, id="second-repetition"),
        pytest.param(2, 99, 1.3, 6, id="second-ignores-ef"),
        pytest.param(3, 6, 2.5, 15, id="third-exact"),
        pytest.param(4, 15, 2.5, 38, id="fourth-rounds-up-37.5"),
        pytest.param(5, 38, 2.5, 95, id="fifth-exact"),
        pytest.param(3, 6, 2.36, 15, id="ceil-not-round-14.16"),
        pytest.param(3, 6, 1.3, 8, id="min-ef-7.8"),
        pytest.param(3, 10, 1.3, 13, id="exact-product-13"),
        pytest.param(4, 15, 2.6, 39, id="exact-product-39"),
        pytest.param(4, 25, 2.36, 59, id="exact-product-59"),
    ],
)
def test_calculate_interval(
    repetition_number, previous_interval, easiness_factor, expected
):
    result = calculate_interval(repetition_number, previous_interval, easiness_factor)
    assert result == expected


@pytest.mark.parametrize("repetition_number", [0, -1])
def test_rejects_repetition_number_below_one(repetition_number):
    with pytest.raises(ValueError):
        calculate_interval(repetition_number, 1, 2.5)


@pytest.mark.parametrize("repetition_number", [2.0, "3", None, True])
def test_rejects_non_integer_repetition_number(repetition_number):
    with pytest.raises(TypeError):
        calculate_interval(repetition_number, 1, 2.5)


@pytest.mark.parametrize("easiness_factor", [1.29, 0.0])
def test_rejects_easiness_factor_below_minimum(easiness_factor):
    with pytest.raises(ValueError):
        calculate_interval(3, 6, easiness_factor)


def test_rejects_invalid_previous_interval_after_second_repetition():
    with pytest.raises(ValueError):
        calculate_interval(3, 0, 2.5)


def test_interval_sequence_with_constant_easiness():
    intervals = []
    previous = 0
    for n in range(1, 6):
        previous = calculate_interval(n, previous, 2.5)
        intervals.append(previous)
    assert intervals == [1, 6, 15, 38, 95]

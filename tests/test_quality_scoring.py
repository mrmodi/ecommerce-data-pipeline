from decimal import Decimal
from src.validation.quality_scoring import (
    DIMENSION_WEIGHTS,
    round_score,
)


import pytest

from src.validation.quality_scoring import (
    calculate_dimension_score,
    calculate_overall_score,
    classify_quality,
)


def test_perfect_score():
    result = calculate_dimension_score(100, 0)

    assert result["score"] == Decimal("100.00")


def test_partial_score():
    result = calculate_dimension_score(100, 5)

    assert result["passed"] == 95
    assert result["failed"] == 5
    assert result["score"] == Decimal("95.00")


def test_zero_evaluated():
    result = calculate_dimension_score(0, 0)

    assert result["score"] is None


def test_invalid_counts():
    with pytest.raises(ValueError):
        calculate_dimension_score(100, 101)


def test_negative_counts():
    with pytest.raises(ValueError):
        calculate_dimension_score(-1, 0)


def test_score_rounding():
    result = calculate_dimension_score(3, 1)

    assert result["score"] == Decimal("66.67")


def test_weighted_score():
    dimensions = {
        "completeness": {"score": Decimal("100")},
        "uniqueness": {"score": Decimal("90")},
        "validity": {"score": Decimal("95")},
        "consistency": {"score": Decimal("80")},
    }

    assert calculate_overall_score(
        dimensions
    ) == Decimal("91.50")


def test_missing_dimension_score():
    dimensions = {
        "completeness": {"score": Decimal("100")},
        "uniqueness": {"score": None},
        "validity": {"score": Decimal("95")},
        "consistency": {"score": Decimal("80")},
    }

    assert calculate_overall_score(dimensions) is None


@pytest.mark.parametrize(
    "score, expected",
    [
        (Decimal("100"), "Excellent"),
        (Decimal("95"), "Excellent"),
        (Decimal("90"), "Good"),
        (Decimal("80"), "Acceptable"),
        (Decimal("70"), "Poor"),
        (Decimal("69"), "Critical"),
        (None, "Not Evaluated"),
    ],
)
def test_quality_classification(score, expected):
    assert classify_quality(score) == expected

    from src.validation.quality_scoring import (
    DIMENSION_WEIGHTS,
    round_score,
)


def test_dimension_weights_total():
    assert sum(DIMENSION_WEIGHTS.values()) == Decimal("100.00")


def test_dimension_weight_configuration():
    assert DIMENSION_WEIGHTS == {
        "completeness": Decimal("25.00"),
        "uniqueness": Decimal("20.00"),
        "validity": Decimal("30.00"),
        "consistency": Decimal("25.00"),
    }


@pytest.mark.parametrize(
    "evaluated, failed, expected",
    [
        (100, 100, Decimal("0.00")),
        (1000, 1, Decimal("99.90")),
        (6, 1, Decimal("83.33")),
        (8, 1, Decimal("87.50")),
        (1, 0, Decimal("100.00")),
        (1, 1, Decimal("0.00")),
        (10000000, 302439, Decimal("96.98")),
    ],
)
def test_additional_dimension_scores(
    evaluated, failed, expected
):
    result = calculate_dimension_score(evaluated, failed)

    assert result["score"] == expected
    assert result["evaluated"] == evaluated
    assert result["passed"] + result["failed"] == evaluated


@pytest.mark.parametrize(
    "evaluated, failed",
    [
        (100, -1),
        (0, 1),
        (-1, -1),
        (1, 2),
    ],
)
def test_additional_invalid_counts(evaluated, failed):
    with pytest.raises(ValueError):
        calculate_dimension_score(evaluated, failed)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("90.005", "90.01"),
        ("90.004", "90.00"),
        ("99.995", "100.00"),
        ("0.005", "0.01"),
    ],
)
def test_half_up_rounding(value, expected):
    assert round_score(
        Decimal(value)
    ) == Decimal(expected)


@pytest.mark.parametrize(
    "score, expected",
    [
        ("94.99", "Good"),
        ("89.99", "Acceptable"),
        ("79.99", "Poor"),
        ("69.99", "Critical"),
        ("0.00", "Critical"),
    ],
)
def test_quality_classification_boundaries(score, expected):
    assert classify_quality(Decimal(score)) == expected


@pytest.mark.parametrize(
    "score",
    ["0", "50", "90", "100"],
)
def test_uniform_weighted_score(score):
    dimensions = {
        name: {"score": Decimal(score)}
        for name in DIMENSION_WEIGHTS
    }

    assert calculate_overall_score(dimensions) == Decimal(score)


@pytest.mark.parametrize(
    "dimension, expected",
    [
        ("completeness", "75.00"),
        ("uniqueness", "80.00"),
        ("validity", "70.00"),
        ("consistency", "75.00"),
    ],
)
def test_individual_dimension_weight(dimension, expected):
    dimensions = {
        name: {"score": Decimal("100")}
        for name in DIMENSION_WEIGHTS
    }

    dimensions[dimension]["score"] = Decimal("0")

    assert calculate_overall_score(
        dimensions
    ) == Decimal(expected)
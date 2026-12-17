from decimal import Decimal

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
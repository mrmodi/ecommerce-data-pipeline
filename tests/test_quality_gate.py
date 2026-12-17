from decimal import Decimal
import pytest
from src.validation.quality_gate import (
    evaluate_quality_gate,
)


def make_dimensions(score):
    return {
        name: {"score": Decimal(str(score))}
        for name in [
            "completeness",
            "uniqueness",
            "validity",
            "consistency",
        ]
    }


def test_quality_gate_pass():
    result = evaluate_quality_gate(
        make_dimensions(98),
        Decimal("98"),
        0,
    )

    assert result["passed"] is True
    assert result["reasons"] == []


def test_critical_issue_failure():
    result = evaluate_quality_gate(
        make_dimensions(98),
        Decimal("98"),
        1,
    )

    assert result["passed"] is False


def test_overall_threshold_failure():
    result = evaluate_quality_gate(
        make_dimensions(85),
        Decimal("85"),
        0,
    )

    assert result["passed"] is False


def test_individual_dimension_failure():
    dimensions = make_dimensions(98)

    dimensions["consistency"]["score"] = Decimal("85")

    result = evaluate_quality_gate(
        dimensions,
        Decimal("95"),
        0,
    )

    assert result["passed"] is False


def test_exact_threshold():
    result = evaluate_quality_gate(
        make_dimensions(90),
        Decimal("90"),
        0,
    )

    assert result["passed"] is True


def test_missing_score():
    dimensions = make_dimensions(98)
    dimensions["validity"]["score"] = None

    result = evaluate_quality_gate(
        dimensions,
        None,
        0,
    )

    assert result["passed"] is False


def test_missing_critical_issue_count():
    result = evaluate_quality_gate(
        make_dimensions(98),
        Decimal("98"),
        None,
    )

    assert result["passed"] is False

    import pytest


@pytest.mark.parametrize(
    "score, expected",
    [
        ("89.99", False),
        ("90.00", True),
        ("90.01", True),
        ("100.00", True),
        ("0.00", False),
    ],
)
def test_quality_gate_threshold_boundaries(score, expected):
    result = evaluate_quality_gate(
        make_dimensions(score),
        Decimal(score),
        0,
    )

    assert result["passed"] is expected


@pytest.mark.parametrize(
    "threshold, score, expected",
    [
        ("95", "94.99", False),
        ("95", "95", True),
        ("80", "85", True),
    ],
)
def test_custom_quality_threshold(threshold, score, expected):
    result = evaluate_quality_gate(
        make_dimensions(score),
        Decimal(score),
        0,
        threshold=Decimal(threshold),
    )

    assert result["passed"] is expected


@pytest.mark.parametrize(
    "dimension",
    [
        "completeness",
        "uniqueness",
        "validity",
        "consistency",
    ],
)
def test_each_dimension_can_fail_gate(dimension):
    dimensions = make_dimensions(100)

    dimensions[dimension]["score"] = Decimal("89.99")

    result = evaluate_quality_gate(
        dimensions,
        Decimal("95"),
        0,
    )

    assert result["passed"] is False

    assert any(
        dimension in reason
        for reason in result["reasons"]
    )


def test_gate_multiple_failure_reasons():
    dimensions = make_dimensions(100)

    dimensions["validity"]["score"] = Decimal("80")
    dimensions["consistency"]["score"] = None

    result = evaluate_quality_gate(
        dimensions,
        Decimal("85"),
        5,
    )

    assert result["passed"] is False
    assert len(result["reasons"]) == 4

    assert "5 unresolved critical issues" in result["reasons"]


def test_missing_overall_score_with_valid_dimensions():
    result = evaluate_quality_gate(
        make_dimensions(100),
        None,
        0,
    )

    assert result["passed"] is False
    assert "Overall score not evaluated" in result["reasons"]


def test_all_dimensions_not_evaluated():
    dimensions = {
        name: {"score": None}
        for name in make_dimensions(100)
    }

    result = evaluate_quality_gate(
        dimensions,
        None,
        None,
    )

    assert result["passed"] is False
    assert len(result["reasons"]) == 6
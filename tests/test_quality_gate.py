from decimal import Decimal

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
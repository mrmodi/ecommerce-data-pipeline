from decimal import Decimal


DEFAULT_THRESHOLD = Decimal("90.00")


def evaluate_quality_gate(
    dimensions,
    overall_score,
    critical_issue_count,
    threshold=DEFAULT_THRESHOLD,
):
    reasons = []

    if overall_score is None:
        reasons.append("Overall score not evaluated")

    elif overall_score < threshold:
        reasons.append(
            f"Overall score below {threshold}%"
        )

    for name, result in dimensions.items():
        score = result["score"]

        if score is None:
            reasons.append(
                f"{name} not evaluated"
            )

        elif score < threshold:
            reasons.append(
                f"{name} score below {threshold}%"
            )

    if critical_issue_count is None:
        reasons.append(
            "Critical issue count not evaluated"
        )

    elif critical_issue_count > 0:
        reasons.append(
            f"{critical_issue_count} unresolved critical issues"
        )

    return {
        "passed": not reasons,
        "reasons": reasons,
    }
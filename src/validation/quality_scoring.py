from decimal import Decimal, ROUND_HALF_UP


DIMENSION_WEIGHTS = {
    "completeness": Decimal("25.00"),
    "uniqueness": Decimal("20.00"),
    "validity": Decimal("30.00"),
    "consistency": Decimal("25.00"),
}


def round_score(value):
    return value.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def calculate_dimension_score(evaluated, failed):
    if evaluated < 0 or failed < 0:
        raise ValueError("Counts cannot be negative")

    if failed > evaluated:
        raise ValueError("Failed count exceeds evaluated count")

    passed = evaluated - failed

    score = (
        round_score(
            Decimal(passed) * 100 / Decimal(evaluated)
        )
        if evaluated else None
    )

    return {
        "evaluated": evaluated,
        "passed": passed,
        "failed": failed,
        "score": score,
    }


def calculate_overall_score(dimensions):
    total = Decimal("0")

    for name, weight in DIMENSION_WEIGHTS.items():
        score = dimensions[name]["score"]

        if score is None:
            return None

        total += score * weight

    return round_score(total / 100)


def classify_quality(score):
    if score is None:
        return "Not Evaluated"

    if score >= 95:
        return "Excellent"

    if score >= 90:
        return "Good"

    if score >= 80:
        return "Acceptable"

    if score >= 70:
        return "Poor"

    return "Critical"
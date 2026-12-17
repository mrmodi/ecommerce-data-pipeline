import json

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from xml.etree.ElementTree import (
    Element,
    SubElement,
    ElementTree,
)

import pytest

from src.orchestration import (
    pipeline_orchestrator as pipeline,
)


# ============================================================
# TEST UTILITIES
# ============================================================


def make_junit(
    path,
    count,
    failed=0,
    skipped=0,
    errors=0,
):

    root = Element("testsuites")

    suite = SubElement(
        root,
        "testsuite",
        tests=str(count),
        failures=str(failed),
        skipped=str(skipped),
        errors=str(errors),
    )

    for index in range(count):

        case = SubElement(
            suite,
            "testcase",
            name=f"case_{index}",
        )

        if index < failed:

            SubElement(case, "failure")

        elif index < failed + skipped:

            SubElement(case, "skipped")

        elif index < failed + skipped + errors:

            SubElement(case, "error")

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    ElementTree(root).write(
        path,
        encoding="utf-8",
        xml_declaration=True,
    )


# ============================================================
# ORCHESTRATION TESTS
# ============================================================


def test_steps_execute_in_order():

    visited = []

    results = pipeline.execute_steps([
        ("first", lambda: visited.append("first")),
        ("second", lambda: visited.append("second")),
    ])

    assert visited == [
        "first",
        "second",
    ]

    assert [
        stage["status"]
        for stage in results
    ] == ["Passed", "Passed"]


def test_steps_fail_fast_and_skip_later_operations():

    visited = []

    def failure():

        visited.append("failure")

        raise pipeline.VerificationError(
            "deliberate test"
        )

    results = pipeline.execute_steps([
        (
            "first",
            lambda: visited.append("first"),
        ),
        (
            "failure",
            failure,
        ),
        (
            "must not execute",
            lambda: visited.append("bad"),
        ),
    ])

    assert visited == [
        "first",
        "failure",
    ]

    assert [
        stage["status"]
        for stage in results
    ] == [
        "Passed",
        "Failed",
        "Skipped",
    ]

    assert (
        results[1]["error_type"]
        == "VerificationError"
    )


def test_step_preserves_returned_details():

    results = pipeline.execute_steps([
        (
            "evidence",
            lambda: {"checks": 3},
        ),
    ])

    assert results[0]["details"] == {
        "checks": 3,
    }

    assert results[0]["execution_seconds"] >= 0


def test_verification_checks_record_and_reject_mismatch():

    checks = []

    assert pipeline.check(
        checks,
        "success",
        5,
        5,
    )

    assert not pipeline.check(
        checks,
        "mismatch",
        4,
        5,
    )

    with pytest.raises(
        pipeline.VerificationError,
        match="mismatch",
    ):

        pipeline.ensure_checks(checks)


# ============================================================
# REPORT GENERATION TESTS
# ============================================================


def test_json_serialization_and_atomic_report(tmp_path):

    path = pipeline.write_json(
        tmp_path / "nested" / "report.json",
        {
            "decimal": Decimal("100.10"),
            "datetime": datetime(2024, 1, 1),
            "path": Path("example"),
        },
    )

    actual = json.loads(
        path.read_text(encoding="utf-8")
    )

    assert actual == {
        "decimal": "100.10",
        "datetime": "2024-01-01T00:00:00",
        "path": "example",
    }

    assert not list(
        path.parent.glob("*.tmp")
    )


def test_invalid_serialization_does_not_replace_original(
    tmp_path,
):

    path = tmp_path / "report.json"

    pipeline.write_json(
        path,
        {"status": "Passed"},
    )

    with pytest.raises(TypeError):

        pipeline.write_json(
            path,
            {"unsafe": object()},
        )

    assert json.loads(
        path.read_text(encoding="utf-8")
    ) == {
        "status": "Passed",
    }

    assert not list(
        tmp_path.glob("*.tmp")
    )


# ============================================================
# JUNIT EVIDENCE VERIFICATION TESTS
# ============================================================


def test_junit_report_valid(tmp_path):

    path = tmp_path / "report.xml"

    make_junit(path, 3)

    result = pipeline.read_junit(path, 3)

    assert result["passed"] == 3


def test_junit_report_rejects_failed_case(tmp_path):

    path = tmp_path / "report.xml"

    make_junit(
        path,
        3,
        failed=1,
    )

    with pytest.raises(
        pipeline.VerificationError,
        match="failed",
    ):

        pipeline.read_junit(path, 3)


def test_junit_report_rejects_skipped_case(tmp_path):

    path = tmp_path / "report.xml"

    make_junit(
        path,
        3,
        skipped=1,
    )

    with pytest.raises(
        pipeline.VerificationError,
        match="skipped",
    ):

        pipeline.read_junit(path, 3)


def test_junit_report_rejects_incorrect_test_count(
    tmp_path,
):

    path = tmp_path / "report.xml"

    make_junit(path, 3)

    with pytest.raises(
        pipeline.VerificationError,
        match="expected 4",
    ):

        pipeline.read_junit(path, 4)


def test_junit_report_rejects_missing_report(tmp_path):

    with pytest.raises(FileNotFoundError):

        pipeline.read_junit(
            tmp_path / "missing.xml",
            3,
        )


# ============================================================
# CONSOLIDATED PROJECT EVIDENCE TEST
# ============================================================


def test_combined_evidence_uses_all_three_packages(
    tmp_path,
):

    testing = tmp_path / "testing"

    make_junit(
        testing / "unit_test_results.xml",
        381,
    )

    make_junit(
        testing / "database_integration_test_results.xml",
        52,
    )

    make_junit(
        testing / "orchestration_test_results.xml",
        14,
    )

    pipeline.write_json(
        testing / "coverage.json",
        {
            "totals": {
                "percent_covered": 98.0,
            }
        },
    )

    pipeline.write_json(
        tmp_path
        / "benchmarks"
        / "consolidated_performance_report.json",

        {
            "status": "Passed",

            "verification_summary": {
                "passed_checks": 29,
                "failed_checks": 0,
                "total_checks": 29,
                "status": "Passed",
            },
        },
    )

    result = pipeline.read_project_evidence(
        testing,
    )

    assert result["combined_passed_tests"] == 447

    assert (
        result["package_10a_scoped_coverage_percent"]
        == 98.0
    )

    assert (
        result["benchmark_verification"]["passed_checks"]
        == 29
    )


# ============================================================
# FAILURE HANDLING TESTS
# ============================================================


def test_workflow_failure_writes_report_without_running_downstream(
    monkeypatch,
    tmp_path,
):

    calls = []

    def failure():

        raise RuntimeError(
            "deliberate orchestration failure"
        )

    monkeypatch.setattr(
        pipeline,
        "build_steps",
        lambda mode: [
            (
                "evidence",
                failure,
            ),
            (
                "smoke",
                lambda: calls.append(
                    "must not execute"
                ),
            ),
        ],
    )

    result = pipeline.run_orchestration(
        "final",
        tmp_path,
    )

    assert result["status"] == "Failed"

    assert result["failed_stages"] == 1

    assert result["skipped_stages"] == 1

    assert calls == []

    report_path = (
        tmp_path
        / "pipeline_verification_report.json"
    )

    report = json.loads(
        report_path.read_text(
            encoding="utf-8",
        )
    )

    assert (
        report["stages"][0]["error_type"]
        == "RuntimeError"
    )


def test_manager_overrides_are_restored_on_failure(
    tmp_path,
):

    original_transaction = object()

    manager = SimpleNamespace(
        database_transaction=original_transaction,
        SOURCE_FILE="original.csv",
        REPORTS_DIR="original_reports",
    )

    with pytest.raises(
        RuntimeError,
        match="deliberate",
    ):

        with pipeline.manager_transaction_overrides(
            manager,
            object(),
            tmp_path / "synthetic.csv",
            tmp_path / "reports",
        ):

            assert (
                manager.database_transaction
                is not original_transaction
            )

            assert (
                manager.SOURCE_FILE
                == tmp_path / "synthetic.csv"
            )

            raise RuntimeError("deliberate")

    assert (
        manager.database_transaction
        is original_transaction
    )

    assert manager.SOURCE_FILE == "original.csv"

    assert manager.REPORTS_DIR == "original_reports"
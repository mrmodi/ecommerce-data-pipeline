$ErrorActionPreference = "Stop"

$testFile = "tests/test_pipeline_orchestration.py"

if (-not (Test-Path -LiteralPath $testFile)) {

    throw "Run from the ecommerce-data-pipeline project root."

}

New-Item `
    -ItemType Directory `
    -Force `
    -Path "reports/testing" | Out-Null

Write-Host ""
Write-Host "PACKAGE 10C - ORCHESTRATOR UNIT TESTS"
Write-Host "===================================="

& python -m pytest `
    $testFile `
    -v `
    --tb=short `
    --junitxml=reports/testing/orchestration_test_results.xml

if ($LASTEXITCODE -ne 0) {

    throw "Package 10C unit tests failed. Final orchestration stopped."

}

Write-Host ""
Write-Host "PACKAGE 10C - FINAL PIPELINE ORCHESTRATION"
Write-Host "=========================================="

& python -m src.orchestration.pipeline_orchestrator --mode final

if ($LASTEXITCODE -ne 0) {

    throw "Final orchestration failed. Review the console and final verification report."

}

Write-Host ""
Write-Host "PACKAGE 10C: All orchestration stages passed."

Write-Host "Read-only historical production verification and rollback-only isolated workflow completed."

Write-Host "Final report: reports/testing/pipeline_verification_report.json"
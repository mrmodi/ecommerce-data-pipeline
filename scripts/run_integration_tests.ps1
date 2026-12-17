# Run from the repository root with the existing .venv activated.
$ErrorActionPreference = "Stop"
$testFile = "tests/test_database_integration.py"
if (-not (Test-Path -LiteralPath $testFile)) {
    throw "Run this script from the e-commerce project root after extracting the package."
}
$securePassword = Read-Host "PostgreSQL password for postgres (test DB only)" -AsSecureString
$credential = New-Object System.Management.Automation.PSCredential("postgres", $securePassword)
$env:PHASE16_TEST_DB = "ecommerce_phase16_test"
$env:PHASE16_TEST_HOST = "localhost"
$env:PHASE16_TEST_PORT = "5432"
$env:PHASE16_TEST_USER = "postgres"
$env:PHASE16_TEST_PASSWORD = $credential.GetNetworkCredential().Password

try {
    New-Item -ItemType Directory -Force -Path "reports/testing" | Out-Null
    & python -m pytest $testFile -v --tb=short --junitxml=reports/testing/database_integration_test_results.xml
    $testExitCode = $LASTEXITCODE
    if ($testExitCode -ne 0) { throw "Package 10B tests did not all pass (exit code $testExitCode)." }
    # pytest may exit successfully when tests skip. Require every collected case to pass.
    [xml]$report = Get-Content -LiteralPath "reports/testing/database_integration_test_results.xml" -Raw
    $suite = $report.testsuites.testsuite
    if ([int]$suite.tests -le 0 -or [int]$suite.skipped -gt 0 -or [int]$suite.failures -gt 0 -or [int]$suite.errors -gt 0) {
        throw "The JUnit report has missing, failed, skipped or errored tests."
    }
    Write-Host ""
    Write-Host ("PACKAGE 10B: " + $suite.tests + "/" + $suite.tests + " tests passed")
    Write-Host "Report: reports/testing/database_integration_test_results.xml"
}
finally {
    foreach ($name in @("PHASE16_TEST_DB", "PHASE16_TEST_HOST", "PHASE16_TEST_PORT", "PHASE16_TEST_USER", "PHASE16_TEST_PASSWORD")) {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
    $credential = $null
    $securePassword = $null
}

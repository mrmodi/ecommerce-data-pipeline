# Run from the repository root. This script never drops a database.
$ErrorActionPreference = "Stop"
$sourceDatabase = "ecommerce_db"
$testDatabase = "ecommerce_phase16_test"
$databaseHost = "localhost"
$databasePort = 5432
$databaseUser = "postgres"
$postgresArgs = @("-h", $databaseHost, "-p", "$databasePort", "-U", $databaseUser)

foreach ($command in @("pg_dump", "createdb", "psql")) {
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
        throw "PostgreSQL command not found: $command. Add the PostgreSQL bin folder to PATH."
    }
}

$previousPassword = $env:PGPASSWORD
$securePassword = Read-Host "PostgreSQL password for $databaseUser" -AsSecureString
$credential = New-Object System.Management.Automation.PSCredential($databaseUser, $securePassword)
$env:PGPASSWORD = $credential.GetNetworkCredential().Password
$dump = Join-Path ([System.IO.Path]::GetTempPath()) ("phase16_schema_" + [guid]::NewGuid().ToString("N") + ".sql")

try {
    Write-Host "Exporting schemas from $sourceDatabase (no table data)..."
    & pg_dump @postgresArgs -d $sourceDatabase --schema-only --no-owner --no-privileges --schema=core --schema=staging --schema=audit -f $dump
    if ($LASTEXITCODE -ne 0) { throw "Schema export failed." }

    Write-Host "Creating dedicated empty database: $testDatabase"
    # createdb fails safely if a database with this name already exists.
    & createdb @postgresArgs --maintenance-db=postgres $testDatabase
    if ($LASTEXITCODE -ne 0) {
        throw "Creation failed (possibly because the test database already exists). No existing database was overwritten. If an earlier setup succeeded, skip setup and run the tests."
    }

    Write-Host "Installing the schema in the TEST database..."
    & psql @postgresArgs -X -d $testDatabase -v ON_ERROR_STOP=1 --single-transaction -f $dump
    if ($LASTEXITCODE -ne 0) { throw "Test schema restore failed. The test database is not marked as ready." }

    $guardSql = @"
CREATE TABLE public.package_10b_guard (token text PRIMARY KEY);
INSERT INTO public.package_10b_guard VALUES ('phase16-package10b-isolated-v1');
"@
    & psql @postgresArgs -X -d $testDatabase -v ON_ERROR_STOP=1 --single-transaction -c $guardSql
    if ($LASTEXITCODE -ne 0) { throw "Test database guard creation failed." }

    Write-Host ""
    Write-Host "TEST DATABASE READY: $testDatabase"
    Write-Host "Production database rows were not copied, altered or deleted."
}
finally {
    if (Test-Path -LiteralPath $dump) { Remove-Item -LiteralPath $dump -Force }
    if ($null -eq $previousPassword) {
        Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    } else {
        $env:PGPASSWORD = $previousPassword
    }
    $credential = $null
    $securePassword = $null
}

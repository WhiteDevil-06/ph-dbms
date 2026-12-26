[CmdletBinding()]
param(
    [string]$Postman = "postman",
    [string]$BackendImage = ""
)
$ErrorActionPreference = "Stop"
Push-Location (Join-Path $PSScriptRoot "..")
try {
    $cli = (Get-Command $Postman -CommandType Application).Source
    $env:TEST_BACKEND_IMAGE = $BackendImage
    $project = $null
    $out = New-Item -ItemType Directory -Path ("tmp/run-" + [guid]::NewGuid().ToString('N'))
    . "$PSScriptRoot/start_api_tests.ps1"
    $reports = Join-Path $out 'results'
    # Local v2.1 collection. Never upload requests, responses or run events.
    & $cli collection run postman/PH-DBMS.postman_collection.json `
        -e postman/PH-DBMS.postman_environment.json `
        --env-var "admin_password=$env:TEST_ADMIN_PASSWORD" `
        --env-var "operator_password=$env:TEST_OPERATOR_PASSWORD" `
        --no-report-events -r cli,json,html `
        --reporter-omitHeaders --reporter-omitRequestBodies --reporter-omitResponseBodies `
        --reporter-html-export "$reports.html" --reporter-json-export "$reports.json"
    $exitCode = $LASTEXITCODE
    Write-Output "Local test results in $out"
    if ($exitCode -ne 0) { throw "Collection failed. Review the local results." }
    $result = Get-Content -Raw "$reports.json" | ConvertFrom-Json
    $collection = Get-Content -Raw postman/PH-DBMS.postman_collection.json | ConvertFrom-Json
    $expected = ($collection.item | ForEach-Object { $_.item.Count } | Measure-Object -Sum).Sum
    if ($result.run.executions.Count -ne $expected -or $result.run.summary.tests.failed -ne 0 -or
        $result.run.summary.tests.skipped -ne 0 -or $result.run.summary.tests.passed -lt $expected -or
        $result.run.summary.executedRequests.errors -ne 0 -or $result.run.runError) { throw "Incomplete collection run" }
    foreach ($file in @("$reports.json","$reports.html")) {
        $raw = [IO.File]::ReadAllText($file)
        if ($raw.Contains($env:TEST_ADMIN_PASSWORD) -or $raw.Contains($env:TEST_OPERATOR_PASSWORD) -or
            $raw -match 'eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.') {
            throw "Private values detected. Never share raw results."
        }
    }
    $evidence = & docker @compose exec -T backend python /app/check_persistence.py
    if ($LASTEXITCODE -ne 0) { throw "Database verification failed" }
    $evidence
    $evidence | Set-Content -Encoding UTF8 "$out/persistence.json"
    Write-Output "Verified $expected requests. Reports remain in the ignored run directory."
} finally {
    if ($project -match '^ph-crud-[0-9a-f]{10}$') {
        & docker @compose down --timeout 8
    }
    foreach ($name in 'DB_PASSWORD','ADMIN_PASSWORD','OPERATOR_PASSWORD','SIGNING_KEY','BACKEND_IMAGE') {
        [Environment]::SetEnvironmentVariable("TEST_$name", $null, 'Process')
    }
    Pop-Location
}

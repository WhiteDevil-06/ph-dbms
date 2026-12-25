# Dot-source from the runner so credentials remain scoped to this process.
$ErrorActionPreference = 'Stop'
$env:TEST_DB_PASSWORD = [guid]::NewGuid().ToString("N")
$env:TEST_SIGNING_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
$env:TEST_ADMIN_PASSWORD = [guid]::NewGuid().ToString("N")
$env:TEST_OPERATOR_PASSWORD = [guid]::NewGuid().ToString("N")
$project = "ph-crud-" + [guid]::NewGuid().ToString('N').Substring(0,10)
$compose = @('compose','-p',$project,'-f','docker-compose.test.yml')
$stage = New-Item -ItemType Directory -Path 'tmp/api-tests' -Force
$utf8 = New-Object System.Text.UTF8Encoding($false)
# Fresh schema only. Never run the baseline file's DROP preamble.
$ddl = Get-Content -Raw database/mysql/schema/01_baseline_schema.sql
$ddl = $ddl.Substring($ddl.IndexOf('CREATE TABLE session ('))
if ($ddl -match '(?im)^\s*(DROP|TRUNCATE|DELETE)\b') { throw "Unexpected destructive DDL" }
[IO.File]::WriteAllText("$stage/schema.sql", $ddl, $utf8)
foreach ($name in @("collections", "indexes")) {
    $source = Get-ChildItem "database/mongodb/$name/01_create_*.js"
    # mongosh supplies db in its global scope. Avoid redeclaring that binding.
    $js = (Get-Content -Raw $source.FullName).Replace('const db = db.getSiblingDB', 'db = db.getSiblingDB')
    [IO.File]::WriteAllText("$stage/$name.js", $js, $utf8)
}
Write-Output "Starting isolated project $project on 127.0.0.1:18080"
& docker @compose up -d --wait --wait-timeout 180
if ($LASTEXITCODE -ne 0) { throw "Could not start test stack" }
$health = Invoke-RestMethod http://127.0.0.1:18080/health
if ($health.status -ne 'healthy' -or $health.data_source_mode -ne 'SIMULATION') {
    throw "Both isolated databases must be healthy"
}

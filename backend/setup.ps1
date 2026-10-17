<# Safe, idempotent project setup for Windows PowerShell.
#
# Runs the new-machine initialization in the correct order:
#   1. Prerequisite checks (Python 3.11+, Node.js, PostgreSQL client + service)
#   2. Backend virtualenv + Python dependencies
#   3. backend/.env presence (created from .env.example only if missing)
#   4. PostgreSQL database creation ONLY when missing (never drops data)
#   5. Schema migration ONLY when needed (skipped at head; refused on non-empty non-head DBs)
#   6. Administrator initialization via seed.py (idempotent)
#
# Never prints secrets; never deletes databases, tables, or rows.
# Run from the project root:  powershell -ExecutionPolicy Bypass -File backend/setup.ps1
#>
$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$VenvPy = Join-Path $Root '.venv\Scripts\python.exe'
$SqlFile = Join-Path $Root 'database_full_migration.sql'
$AlembicHead = 'd4e5f6a7b8c9'

function Step($msg) { Write-Host ''; Write-Host "==> $msg" -ForegroundColor Cyan }

function Require-Command($name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        Write-Host "MISSING: '$name' is not on PATH. Install it first (see SETUP.md)." -ForegroundColor Red
        exit 1
    }
    Write-Host "  found: $name"
}

# ---- 1) Prerequisites -------------------------------------------------------
Step '1. Checking prerequisites'
$py = Get-Command python -ErrorAction SilentlyContinue
if ($py -and $py.Source -like '*.venv*') { $py = $null }
if (-not $py) {
    $probe = @('C:\Users\moham\AppData\Local\Programs\Python\Python311\python.exe',
               "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
               'C:\Program Files\Python311\python.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $probe) { Write-Host 'MISSING: Python 3.10+ not found (https://www.python.org/downloads/).' -ForegroundColor Red; exit 1 }
    $PyExe = $probe
} else { $PyExe = $py.Source }
$ver = & $PyExe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "  Python $ver ($PyExe)"
if ([version]$ver -lt [version]'3.10') { Write-Host 'Python 3.10+ is required.' -ForegroundColor Red; exit 1 }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    $nodeProbe = @('C:\Users\moham\nodejs\node-v24.20.0-win-x64',
                   "$env:LOCALAPPDATA\nodejs\node-v24.20.0-win-x64",
                   'C:\Program Files\nodejs') | Where-Object { Test-Path (Join-Path $_ 'node.exe') } | Select-Object -First 1
    if (-not $nodeProbe) { Write-Host 'MISSING: node is not on PATH. Install it first (see SETUP.md).' -ForegroundColor Red; exit 1 }
    $env:Path = $nodeProbe + ';' + $env:Path
    Write-Host "  found: node ($nodeProbe)"
} else { Write-Host '  found: node' }
$npmProbe = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npmProbe) { Write-Host 'MISSING: npm is not on PATH. Install it first (see SETUP.md).' -ForegroundColor Red; exit 1 }
Write-Host '  found: npm'
if (-not (Get-Command psql -ErrorAction SilentlyContinue)) {
    $probe = @('C:\Program Files\PostgreSQL\18\bin\psql.exe',
               'C:\Program Files\PostgreSQL\17\bin\psql.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $probe) { Write-Host 'MISSING: psql not found (see SETUP.md).' -ForegroundColor Red; exit 1 }
    $env:Path = (Split-Path $probe) + ';' + $env:Path
}
Write-Host '  PostgreSQL tools OK'
$svc = Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($svc -and $svc.Status -ne 'Running') {
    Write-Host "  starting PostgreSQL service '$($svc.Name)' ..." -ForegroundColor Yellow
    Start-Service $svc.Name
}
if (-not (Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Running' })) {
    Write-Host 'The PostgreSQL service is not running. Start it (services.msc) and retry.' -ForegroundColor Red
    exit 1
}
Write-Host '  PostgreSQL service running'

# ---- helper: parse DATABASE_URL (no secrets are printed) ---------------------
function Get-DbInfo($envFile) {
    $map = @{}
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') { $map[$matches[1]] = $matches[2].Trim() }
    }
    $u = $envMapUnused = $null
    $m = [regex]::Match($map['DATABASE_URL'], 'postgresql(\+\w+)?:\/\/([^:]+):([^@]+)@([^:\/]+)(:(\d+))?\/(.+)')
    if (-not $m.Success) { return $null }
    return @{ User = $m.Groups[2].Value; Pass = $m.Groups[3].Value; Host = $m.Groups[4].Value;
              Port = $(if ($m.Groups[6].Value) { $m.Groups[6].Value } else { '5432' }); Db = $m.Groups[7].Value }
}

function Psql2($dbName, $statement, $info) {
    $script:SqlDb = $dbName
    $script:SqlText = $statement
    $script:SqlInfo = $info
    return Invoke-DbQuery
}

function Invoke-DbQuery {
    & psql -U $script:SqlInfo.User -h $script:SqlInfo.Host -p $script:SqlInfo.Port -d $script:SqlDb -At -c $script:SqlText 2>$null
}

# SETUP PART 2 FOLLOWS


# ---- 2) Backend virtualenv + dependencies ------------------------------------
Step '2. Preparing backend virtualenv'
if (-not (Test-Path $VenvPy)) {
    Write-Host '  creating venv ...'
    & $PyExe -m venv (Join-Path $Root '.venv')
}
& $VenvPy -m pip install -q -r (Join-Path $Backend 'requirements.txt')
Write-Host '  backend dependencies installed.'

# ---- 3) Environment file ------------------------------------------------------
Step '3. Checking backend/.env'
$envFile = Join-Path $Backend '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $Backend '.env.example') $envFile
    Write-Host '  created backend/.env from .env.example.' -ForegroundColor Yellow
    Write-Host '  Edit DATABASE_URL, SECRET_KEY and ADMIN passwords, then re-run.' -ForegroundColor Yellow
    exit 1
}
Write-Host '  backend/.env exists (kept untouched).'
$need = @()
foreach ($k in @('DATABASE_URL', 'SECRET_KEY', 'ADMIN_MOHAMED_PASSWORD', 'ADMIN_OMAR_PASSWORD')) {
    if (-not (Select-String -Path $envFile -Pattern ('^\s*' + $k + '\s*=') -Quiet)) { $need += $k }
}
if ($need.Count -gt 0) {
    Write-Host '  backend/.env is missing required keys.' -ForegroundColor Red
    foreach ($k in $need) { Write-Host "    missing: $k" -ForegroundColor Red }
    exit 1
}

# The Parse helper handles values safely; no secrets are printed.
$db = Get-DbInfo $envFile
if ($null -eq $db) {
    Write-Host 'Could not parse DATABASE_URL (expected postgresql://USER:PASS@HOST:PORT/DB).' -ForegroundColor Red
    exit 1
}
$env:PGPASSWORD = $db.Pass

# ---- 4) Database: create ONLY if missing --------------------------------------
$dbLabel = $db.Db
Step "4. Ensuring database"
$dbExists = Psql2 'postgres' "SELECT 1 FROM pg_database WHERE datname = '$dbLabel';" $db
if ($dbExists -match '1') {
    Write-Host '  database already exists (left untouched).'
} else {
    Write-Host '  creating database ...'
    Psql2 'postgres' "CREATE DATABASE $dbLabel;" $db | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Host '  CREATE DATABASE failed.' -ForegroundColor Red; exit 1 }
    Write-Host '  database created.'
}

# ---- 5) Migration: apply ONLY when needed -------------------------------------
Step '5. Checking schema state'
$head = Psql2 $dbLabel 'SELECT version_num FROM alembic_version;' $db
$tableCount = Psql2 $dbLabel 'SELECT COUNT(*) FROM information_schema.tables;' $db
if ($head -eq $AlembicHead) {
    Write-Host '  schema already at Alembic head: migration skipped (safe rerun).'
} elseif ([int]$tableCount -gt 0) {
    Write-Host '  DB is NOT empty, and NOT at head.' -ForegroundColor Red
    Write-Host '  Automatic migration is refused to protect existing data.' -ForegroundColor Red
    Write-Host '  Inspect manually, then retry.' -ForegroundColor Red
    exit 1
} else {
    Write-Host '  empty database: applying database_full_migration.sql ...'
    & psql -v ON_ERROR_STOP=1 -U $db.User -h $db.Host -p $db.Port -d $dbLabel -f $SqlFile | Select-Object -Last 3
    $migExit = $LASTEXITCODE
    if ($migExit -ne 0) { Write-Host '  Migration failed: see output above.' -ForegroundColor Red; exit 1 }
}

Push-Location $Backend
try {
    & (Join-Path $Root '.venv\Scripts\flask.exe') --app run.py db upgrade | Select-Object -Last 3
    Write-Host ''
    & $VenvPy seed.py
} finally {
    Pop-Location
}

Write-Host ''
Write-Host 'Setup complete.' -ForegroundColor Green
Write-Host '  backend : see SETUP.md step 7 for the run command'
Write-Host '  frontend: see SETUP.md steps 8-9 for build and dev commands'
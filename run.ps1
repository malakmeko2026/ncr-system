# NCR - Non-Conformance Management System
# PowerShell Run Script

$ErrorActionPreference = "Stop"
$BASE_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$VENV_PYTHON = Join-Path $BASE_DIR "venv\Scripts\python.exe"

function Print-Banner {
    Write-Host ("=" * 55) -ForegroundColor Cyan
    Write-Host "  NCR - Non-Conformance Management System" -ForegroundColor Cyan
    Write-Host ("=" * 55) -ForegroundColor Cyan
    Write-Host ""
}

function Step-Status {
    param([int]$Step, [int]$Total, [string]$Message)
    Write-Host "[$Step/$Total] $Message" -ForegroundColor Yellow
}

function Compile-Translations {
    Step-Status -Step 1 -Total 3 -Message "Compiling translation files..."
    try {
        & $VENV_PYTHON -c "import polib; po=polib.pofile('locale/ar/LC_MESSAGES/django.po'); po.save_as_mofile('locale/ar/LC_MESSAGES/django.mo'); print(f'  Translated {len(po)} messages')"
        Write-Host "  [OK] Translations compiled" -ForegroundColor Green
    } catch {
        Write-Host "  [WARNING] Translation failed - text may appear in English" -ForegroundColor Yellow
    }
    Write-Host ""
}

function Setup-Database {
    $dbPath = Join-Path $BASE_DIR "db.sqlite3"
    if (-not (Test-Path $dbPath)) {
        Step-Status -Step 2 -Total 3 -Message "Database not found - creating..."
        & $VENV_PYTHON manage.py migrate --run-syncdb 2>$null
        & $VENV_PYTHON manage.py createsuperuser --username admin --email admin@example.com --noinput 2>$null
        $seedPath = Join-Path $BASE_DIR "seed.py"
        if (Test-Path $seedPath) {
            & $VENV_PYTHON manage.py seed_ncr
        }
        Write-Host "  [OK] Database created successfully" -ForegroundColor Green
        Write-Host ""
    }
}

function Start-Server {
    Step-Status -Step 3 -Total 3 -Message "Starting server..."
    $localIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like "192.168.*" -or $_.IPAddress -like "10.*" }).IPAddress | Select-Object -First 1
    $networkUrl = "http://${localIp}:8000"
    Write-Host ""
    Write-Host ("=" * 55) -ForegroundColor Cyan
    Write-Host "  الخادم يعمل على:  http://localhost:8000" -ForegroundColor White
    Write-Host "  الشبكة المحلية:   $networkUrl" -ForegroundColor White
    Write-Host "  دخول:             admin / admin123" -ForegroundColor White
    Write-Host "  Press Ctrl+C to stop" -ForegroundColor White
    Write-Host ("=" * 55) -ForegroundColor Cyan
    Write-Host ""
    Start-Sleep -Seconds 3
    Start-Process "http://localhost:8000/"
    & $VENV_PYTHON manage.py runserver 0.0.0.0:8000
}

# --- Main ---
Set-Location -Path $BASE_DIR
Print-Banner
Compile-Translations
Setup-Database
Start-Server

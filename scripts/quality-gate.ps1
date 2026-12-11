$ErrorActionPreference = "Stop"
Set-Location "$HOME\caravan-club-bot"
Write-Host "=== 1. py_compile ==="
python -m py_compile bot.py; if ($LASTEXITCODE -ne 0) { exit 1 }
Write-Host "=== 2. pytest ==="
python -m pytest tests/ -q; if ($LASTEXITCODE -ne 0) { exit 1 }
Write-Host "=== 3. secret scan ==="
$hits = git grep -n -I -E "BOT_TOKEN\s*=\s*[`"'][A-Za-z0-9:_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}" -- "*.py" "*.json" "*.yml" 2>&1
if ($hits) { Write-Host "SECRETS FOUND:"; $hits; exit 1 }
Write-Host "=== QUALITY GATE: ALL PASS ==="

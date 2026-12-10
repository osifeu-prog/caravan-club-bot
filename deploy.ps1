param([Parameter(Mandatory)][string]$Message, [string[]]$Files = @("bot.py"))
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m py_compile bot.py; if ($LASTEXITCODE) { throw "SYNTAX FAIL" }
python -m pytest -q;         if ($LASTEXITCODE) { throw "TESTS FAIL" }
function Get-Dep {
  $s = railway status | Out-String
  [pscustomobject]@{
    Id     = [regex]::Match($s, 'deployment ID:\s+(\S+)').Groups[1].Value
    Status = [regex]::Match($s, 'status:\s+(.+)').Groups[1].Value.Trim()
  }
}
git add $Files
if (-not (git status --porcelain)) { Write-Host "Nothing to commit - nothing to deploy."; return }
$old = (Get-Dep).Id
git commit -m $Message
git push
$deadline = (Get-Date).AddMinutes(10)
do {
  Start-Sleep 15
  $d = Get-Dep
  Write-Host ("{0}  {1}" -f $d.Id.Substring(0, 8), $d.Status)
  if ($d.Status -match 'Crashed|Failed') { throw "DEPLOY FAILED - run: git revert --no-edit HEAD; git push" }
} until (($d.Id -ne $old -and $d.Status -match 'Online' -and $d.Status -notmatch 'Building|Initializing|Deploying') -or (Get-Date) -gt $deadline)
if ($d.Id -eq $old) { throw "Deployment did not change within 10 minutes" }
Start-Sleep 10
$logs = railway logs -n 60 | Out-String
if ($logs -notmatch 'BOT COMMANDS SET') { throw "Bot did not finish starting - check railway logs" }
if ($logs -match 'Traceback') { Write-Warning "Traceback in recent logs - check railway logs" }
Write-Host "OK - live on $($d.Id.Substring(0,8))"
function sync_all {
  cd C:\Users\USER\caravan-club-bot
  Write-Host "--- SYNC_ALL START ---"
  git add -A
  git commit -m "sync: $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
  git pull --rebase
  git push
  git log --oneline -1
  git status --short
  Write-Host "--- SYNC_ALL DONE - הכל שמור בענן  ---"
}

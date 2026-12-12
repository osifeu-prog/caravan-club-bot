#!/bin/bash
# Caravan Bridge Agent - מבצע רק פעולות מאושרות, טוקנים רק על הטלפון
set -e
cd ~/caravan-club-bot
CMD="$1"
case "$CMD" in
  status)
    git status --short; echo "---"; git log --oneline -3
    ;;
  check)
    python3 -c "import re,pathlib; t=pathlib.Path('webapp/index.html').read_text(); m=re.search(r'<script>(.*?)</script>', t, re.S); open('check.js','w').write(m.group(1))"
    node --check check.js && echo "✅ JS תקין" || echo "❌ JS שבור"
    rm -f check.js
    ;;
  sync)
    git add -A && git commit -m "bridge: $2" 2>/dev/null || echo "אין מה לקמט"
    git push && echo "✅ נדחף"
    ;;
  live)
    curl -s "https://caravan.slh-nft.com/webapp/" -o ~/live.html
    python3 -c "import re,pathlib; t=pathlib.Path.home().joinpath('live.html').read_text(); m=re.search(r'<script>(.*?)</script>', t, re.S); open('check_live.js','w').write(m.group(1))"
    node --check ~/check_live.js && echo "✅ אתר חי תקין" || echo "⏳ אתר חי ישן"
    rm -f ~/check_live.js ~/live.html
    ;;
  *)
    echo "שימוש: bash ~/scan/agent.sh [status|check|sync <הודעה>|live]"
    ;;
esac

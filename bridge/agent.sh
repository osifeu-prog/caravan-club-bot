#!/bin/bash
# Caravan Bridge Agent v2 - סוכן טרמוקס
# שימוש: bash bridge/agent.sh status|check|sync|live
# סוכן אוטומטי: bash bridge/agent.sh run - קורא משימה מ-bridge/task.txt, מבצע, כותב תוצאה
set -e
cd ~/caravan-club-bot 2>/dev/null || cd "$(dirname "$0")/.."
CMD="$1"
case "$CMD" in
  status) git status --short; echo "---"; git log --oneline -3 ;;
  check)
    python3 -c "import re,pathlib; t=pathlib.Path('webapp/index.html').read_text(); m=re.search(r'<script>(.*?)</script>', t, re.S); open('check.js','w').write(m.group(1))"
    node --check check.js && echo "✅ JS תקין" || echo "❌ JS שבור"; rm -f check.js ;;
  sync) git add bot.py webapp/index.html docs bridge 2>/dev/null; git commit -m "bridge: $2" 2>/dev/null || echo "אין מה לקמט"; git push && echo "✅ נדחף" ;;
  live)
    curl -s "https://caravan.slh-nft.com/webapp/" -o ~/live.html
    python3 -c "import re,pathlib; t=pathlib.Path.home().joinpath('live.html').read_text(); m=re.search(r'<script>(.*?)</script>', t, re.S); open('check_live.js','w').write(m.group(1))"
    node --check ~/check_live.js && echo "✅ אתר חי תקין" || echo "⏳ אתר חי ישן"; rm -f ~/check_live.js ~/live.html ;;
  run)
    if [ ! -f bridge/task.txt ]; then echo "אין משימה - צור bridge/task.txt עם: status / check / live"; exit 0; fi
    TASK=$(cat bridge/task.txt | head -1)
    echo "מבצע משימה: $TASK"
    bash bridge/agent.sh $TASK > bridge/result.txt 2>&1
    cat bridge/result.txt; rm -f bridge/task.txt; echo "✅ תוצאה ב-bridge/result.txt" ;;
  *) echo "שימוש: bash bridge/agent.sh [status|check|sync <הודעה>|live|run]" ;;
esac

# --- Bridge CRM v3 - הוסף לסוף ה-case ---
# שימוש: bash bridge/agent.sh bookings|price|calendar|verify|report

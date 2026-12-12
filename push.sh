#!/bin/bash
# שימוש: ./push.sh "הודעת commit"
set -e
MSG="${1:-auto: update}"
echo "=== טסטים ==="
python -m pytest tests/ -q 2>&1 | tail -2
echo ""
echo "=== Push: $MSG ==="
git add -A
git commit -m "$MSG" || echo "אין מה לשלוח"
git push origin master
echo ""
echo "✅ עלה - חכה דקה ל-Railway"

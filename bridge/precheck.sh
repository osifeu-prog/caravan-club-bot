#!/bin/bash
# Caravan Bridge - בדיקה מקדימה v2 - תיקון df לטרמוקס
echo "=== בדיקה מקדימה - Caravan Bridge ==="
echo ""
echo "--- מקום פנוי ---"
df -h ~ | tail -1
# טרמוקס: df -k בלבד, בלי -m. מחשבים MB מ-KB
FREE_KB=$(df -k ~ | tail -1 | awk '{print $4}')
FREE_MB=$((FREE_KB / 1024))
echo "פנוי: ${FREE_MB}MB"
if [ "$FREE_MB" -lt 4000 ]; then echo "⚠️ פחות מ-4GB פנוי - חובה לפנות מקום"; else echo "✅ מקום מספיק"; fi
echo ""
echo "--- זיכרון ---"
free -m | head -2
echo ""
echo "--- מה מותקן ---"
for cmd in node python3 git ollama termux-wake-lock; do
  command -v $cmd >/dev/null 2>&1 && echo "✅ $cmd" || echo "❌ $cmd חסר"
done
echo ""
echo "--- מודלים של Ollama ---"
if command -v ollama >/dev/null 2>&1; then ollama list 2>/dev/null || echo "Ollama לא רץ"; else echo "Ollama לא מותקן"; fi
echo ""
echo "--- קבצי זבל ---"
du -sh ~/scan 2>/dev/null; du -sh ~/.cache 2>/dev/null
echo ""
echo "=== סיכום ==="
if [ "$1" = "--clean" ]; then
  echo "מנקה cache + קבצי .bak..."
  rm -rf ~/.cache/* 2>/dev/null
  rm -f ~/caravan-club-bot/*.bak.* ~/caravan-club-bot/webapp/*.bak.* 2>/dev/null
  echo "✅ ניקוי בוצע"
else
  echo "לניקוי: bash bridge/precheck.sh --clean"
fi

#!/bin/bash
# Caravan Bridge - בדיקה מקדימה לפני התקנה + פינוי מקום
# רץ אצל הרוכש, לפני install.sh, לא מוחק כלום בלי אישור
echo "=== בדיקה מקדימה - Caravan Bridge ==="
echo ""
echo "--- מקום פנוי ---"
df -h ~ | tail -1
FREE_MB=$(df -m ~ | tail -1 | awk '{print $4}')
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
echo "--- מודלים כבדים של Ollama (חונקים טלפון) ---"
if command -v ollama >/dev/null 2>&1; then
  ollama list 2>/dev/null || echo "Ollama לא רץ"
else echo "Ollama לא מותקן"; fi
echo ""
echo "--- קבצי זבל ---"
du -sh ~/scan 2>/dev/null; du -sh ~/.cache 2>/dev/null
echo ""
echo "=== סיכום ==="
echo "אם יש ⚠️ - הרץ: bash bridge/precheck.sh --clean"
if [ "$1" = "--clean" ]; then
  echo "מנקה cache + קבצי .bak..."
  rm -f ~/caravan-club-bot/*.bak.* ~/caravan-club-bot/webapp/*.bak.* 2>/dev/null
  echo "✅ ניקוי בסיסי בוצע. מודלים כבדים - מחק ידנית: ollama rm <שם-מודל>"
fi

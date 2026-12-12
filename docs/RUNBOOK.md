# Runbook - כשמשהו נשבר

## מיני-אפ תקוע על "טוען..."
1. bash bridge/agent.sh check
2. bash bridge/agent.sh live
3. אם check נכשל: תקן JS, node --check, sync
4. אם live ישן: חכה דקה, רענן מיני-אפ

## טרמינל נופל / טלפון נתקע
1. אל תריץ Ollama 3B - רק llama3.2:1b
2. או Ollama או דשבורד, לא שניהם
3. Acquire Wakelock בטרמוקס

## תמונה לא מופיעה
1. בדוק caravans.json - photo מתחיל ב-https?
2. אם AgAC - Publisher לא המיר, חסר טוקן ב-Railway

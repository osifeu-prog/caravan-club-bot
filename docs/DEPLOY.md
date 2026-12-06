# DEPLOY - GitHub + Railway

## GitHub
- Repo: osifeu-prog/caravan-club-bot
- Branch ראשי: main. כל שינוי = push ל-main בשלב בטא בלבד.
- .env לעולם לא עולה. gitignore מכסה אותו.

## Railway
- Service: caravan-club-bot, סוג worker.
- Start: python bot.py, מ-Procfile.
- Variables חובה:
    - BOT_TOKEN = טוקן של CaravanIL_bot, מ-BotFather, מודבק רק ב-Railway Dashboard, לא בצאט.
    - ADMIN_ID = 7757102350
- Deploy: כל push ל-main מפעיל deploy אוטומטי.
- Logs: railway logs --tail 100
- Restart: railway restart

## סדר העלאה ראשונה
1. gh repo create, push
2. railway link, railway init
3. railway variables set BOT_TOKEN, ADMIN_ID
4. railway up
5. railway logs - מוודאים Caravan bot running
6. בודקים start בבוט החי

## אם Deploy נכשל
- בודקים logs - לרוב חסר requirements או שגיאת SYNTAX.
- מתקנים מקומית, push שוב. לא עורכים ב-Railway.

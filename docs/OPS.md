# OPS - תפעול יומיומי | Caravan Club Israel

## סטטוס מהיר כל בוקר
- railway status
- railway logs --tail 50
- gh repo view osifeu-prog/caravan-club-bot

## הבוט נפל - סדר בדיקה
1. railway logs - רואים שגיאה?
2. InvalidToken = טוקן בוטל. מחליפים רק ב-Railway Variables, לא בקוד, לעולם לא בצאט.
3. Conflict = שני בוטים רצים. עוצרים את המקומי עם Ctrl+C, נשאר רק Railway.
4. ModuleNotFound = חסר ב-requirements.txt. מוסיפים, push, Railway בונה מחדש.

## כללי ברזל
- לעולם לא מדביקים BOT_TOKEN בצאט, בלוג, בצילום מסך, או ב-【entity-GitHub¦canonical_name=GitHub】.
- לעולם לא עורכים ישירות ב-Railway. עורכים מקומית, push, Railway בונה.
- לעולם לא דוחפים .env. הוא ב-gitignore. סודות רק ב-Railway Variables.
- כל שינוי בקוד = commit אחד ברור + בדיקת SYNTAX.
- לפני פרסום לבעלים חדשים - בודקים start, owners, admin על הבוט החי.

## גיבוי לפני שינוי מסוכן
Copy-Item owners.json owners_backup_YYYYMMDD_HHMM.json
Copy-Item bot.py bot_backup_YYYYMMDD_HHMM.py

## רולבק
git log --oneline -10
git revert HEAD
git push

## הוספת בעל קרוואן חדש בטא
1. הבעלים שולח join מהבוט.
2. אדמין מאשר ב-admin.
3. בודקים owners - השם בעברית נקיה, UTF8.
4. בודקים שהקרוואן מופיע ב-start ללקוח.

## אנשי קשר
- Owner Admin: 7757102350
- Bot: CaravanIL_bot
- Repo: 【entity-github¦canonical_name=GitHub】.com/osifeu-prog/caravan-club-bot
- Railway: project caravan-club-bot

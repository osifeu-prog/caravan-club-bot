# ONBOARDING - כניסה למפתח חדש ב-15 דקות

## מה זה
פלטפורמת הזמנות קרוואנים רב-בעלים בטלגרם. בעל קרוואן נרשם, לקוח מזמין, בעל קרוואן מאשר.

## התקנה 5 דקות
- git clone https://github.com/osifeu-prog/caravan-club-bot.git
- cd caravan-club-bot
- python -m venv .venv
- .venv Scripts Activate.ps1
- pip install -r requirements.txt
- Copy-Item .env.example .env
- ממלאים BOT_TOKEN ב-.env בעורך, לא בצאט
- python bot.py

## איפה מתחילים לקרוא
1. docs OPS.md - איך מתפעלים
2. docs ARCHITECTURE.md - איך בנוי
3. bot.py - נקודת כניסה, מלמטה למעלה, main
4. pricing.py - דוגמה ל-core נקי

## איך מוסיפים פיצר חדש - חוק
1. קודם כותבים את הלוגיקה ב-core, בלי טלגרם.
2. כותבים טסט קטן ב-tests.
3. רק אז כותבים handler ב-handlers שקורא ל-core.
4. בודקים SYNTAX + IMPORT.
5. commit אחד, push, בודקים ב-Railway logs.

## איך בודקים בלי לשבור פרודקשן
- בוט טסט נפרד: יוצרים ב-BotFather בוט טסט, שמים את הטוקן שלו ב-.env מקומי בלבד.
- לעולם לא בודקים על CaravanIL_bot עם נתונים אמיתיים.

## דברים שאסור לעשות
- אסור להדביק טוקן בצאט, GitHub, לוג.
- אסור לערוך ישירות ב-Railway.
- אסור לשנות מחירים או לוגיקת תשלום בלי טסט.
- אסור להוסיף תלות חדשה בלי לעדכן requirements.txt.

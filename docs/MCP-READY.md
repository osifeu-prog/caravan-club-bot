# MCP-READY - הכנה ל-MCP

## מה זה MCP ולמה מתכוננים
MCP מאפשר לכלי AI חיצוני לקרוא ולפעול במערכת שלנו דרך כלים מוגדרים, בלי לגעת בקוד ישירות.
אנחנו לא בונים MCP עכשיו. אנחנו בונים את הקוד כך ש-MCP יהיה קל להוסיף אחר כך.

## עקרונות שכבר מיושמים
1. לוגיקה ב-core בלבד. כל פעולה ש-MCP יצטרך חייבת להיות פונקציה ב-core, לא בתוך handler של טלגרם.
2. פונקציות טהורות. מקבלות נתונים, מחזירות נתונים. לא שולחות טלגרם, לא קוראות .env.
3. אין סודות בקוד. טוקנים רק במשתני סביבה.

## כלים ש-MCP יצטרך בעתיד - רשימה, לא מימוש
- list_caravans - מתוך owners.json
- check_availability - caravan_id, start, end - מתוך core calendar
- quote_price - caravan_id, start, end, guests - מתוך core pricing
- create_booking - מתוך core bookings
- block_dates - caravan_id, start, end, reason - בעלים בלבד, עם אימות ADMIN_ID
- list_bookings - owner_id - בעלים בלבד

## אבטחה ל-MCP - חובה כשנבנה
- MCP לעולם לא מקבל BOT_TOKEN.
- פעולות בעלים דורשות אימות - מי הבעלים, לא רק שהכלי נקרא.
- פעולות כסף, החזר, שינוי מחיר - רק עם אישור בעלים, לא אוטומטי.
- כל פעולת MCP נרשמת ללוג: מי, מתי, מה.

## איפה יישב ה-MCP
- integrations mcp_server.py - עתידי, לא קיים עדיין.
- הוא יקרא רק ל-core, לעולם לא ל-bot.py ישירות.

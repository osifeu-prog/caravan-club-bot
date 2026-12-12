# Caravan Club - ארכיטקטורה

## רכיבים
- **Bot (bot.py)** - טלגרם, פקודות, הזמנות, תשלומים, /buy בעתיד
- **MiniApp (webapp/index.html)** - נטען מ-https://caravan.slh-nft.com/webapp/
- **Data (caravan-club-data)** - caravans.json + photos/*.jpg, נטען מ-raw.githubusercontent
- **Publisher (publish_data.py)** - בוט -> Data repo, ממיר file_id ל-jpg
- **Bridge (bridge/agent.sh)** - סוכן מקומי בטרמוקס, רק פעולות מאושרות, טוקנים רק על הטלפון
- **Railway (slh-fastapi)** - שרת בוט + משתני סביבה, אין GH_DATA_TOKEN (לבדוק)
- **Ollama (llama3.2:1b בלבד)** - סוכן מקומי קטן, לא 3B - חונק את הטלפון

## זרימת נתונים
בוט -> Publisher -> Data repo -> MiniApp -> משתמש -> Bot (webapp_data)
טרמוקס -> Bridge -> GitHub -> Railway -> אתר חי

## כללים
1. לא שולחים טוקנים בצ'אט
2. לא מריצים Ollama 3B + דשבורד ביחד
3. כל שינוי: node --check -> sync -> בדיקת אתר חי
4. סדר לפני קוד: תיעוד קודם, אחר כך פיצ'ר

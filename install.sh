#!/bin/bash
# Caravan Club Bot - התקנה גנרית ללקוח חדש
set -e
echo "🚐 Caravan Club Bot - התקנה"
echo "=========================="
read -p "🔑 Bot Token (מ-@BotFather): " BOT_TOKEN
read -p "👤 Admin Telegram ID שלך: " ADMIN_ID
read -p "🏷️ שם המועדון [Caravan Club]: " CLUB_NAME
CLUB_NAME=${CLUB_NAME:-Caravan Club}
read -p "📦 שם תיקייה [caravan-club-bot]: " DIR
DIR=${DIR:-caravan-club-bot}

echo "📥 מוריד..."
git clone https://github.com/osifeu-prog/caravan-club-bot.git "$DIR" 2>/dev/null || (cd "$DIR" && git pull)
cd "$DIR"
pip install -q -r requirements.txt 2>/dev/null || pip install -q python-telegram-bot

# קובץ הגדרות ללקוח - לא דורס את שלך
cat > .env << ENVEOF
BOT_TOKEN=$BOT_TOKEN
ADMIN_ID=$ADMIN_ID
CLUB_NAME=$CLUB_NAME
ENVEOF
chmod 600 .env
echo ""
echo "✅ הותקן!"
echo "📁 תיקייה: $(pwd)"
echo "🏷️ מועדון: $CLUB_NAME"
echo "▶️ להפעלה: python bot.py"
echo "☁️ ל-Railway: חבר את הריפו, שים את המשתנים מ-.env"

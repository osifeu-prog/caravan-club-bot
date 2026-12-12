# Caravan Club Bot - Summary 12.12.2026
- Agent Cloud: Gemini + Groq via menu [7]
- Keys: only in .env (600), update via [8], never paste in chat
- Tests: 227 passed
- GitHub: 2384abb
- Railway: GEMINI_API_KEY + GROQ_API_KEY in production
- Fixes: _MENU_RE + בעל קרוואן, publish_data photos = count only (no file_id leak)
- Never run: railway variables (prints values)
- Safe check: railway variables --project caravan-club-bot --environment production --json | python3 keys-only

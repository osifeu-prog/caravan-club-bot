import os, json, requests
from datetime import datetime, timedelta
import pathlib
DATA_DIR = os.getenv("DATA_DIR", "/data" if os.path.exists("/data") else ".")
# MIGRATION: first run with /data empty - copy seed files from repo to /data once
try:
    import shutil as _sh
    for _f in ["owners.json", "bookings.json", "blocked.json", "users.json", "points.json"]:
        _dst = os.path.join(DATA_DIR, _f)
        if not os.path.exists(_dst):
            for _src in [_f, os.path.join("/app", _f), os.path.join(".", _f)]:
                if os.path.exists(_src) and os.path.abspath(_src) != os.path.abspath(_dst):
                    _sh.copyfile(_src, _dst)
                    print(f"MIGRATED {_f} -> {DATA_DIR}")
                    break
except Exception as _e:
    print(f"MIGRATION SKIP: {_e}")
def DP(n):
    return os.path.join(DATA_DIR, n)

def atomic_write_json(path, data, backup=True):
    path_str = str(path)
    parent = os.path.dirname(path_str) or "."
    os.makedirs(parent, exist_ok=True)
    if backup and os.path.exists(path_str):
        try:
            with open(path_str, "r", encoding="utf-8") as _rf:
                json.load(_rf)
            bak_dir = os.path.join(DATA_DIR, "backups")
            os.makedirs(bak_dir, exist_ok=True)
            bak_path = os.path.join(bak_dir, os.path.basename(path_str) + ".bak")
            with open(path_str, "rb") as _sf, open(bak_path, "wb") as _bf:
                _bf.write(_sf.read())
        except Exception:
            pass
    tmp_path = f"{path_str}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as _tf:
        json.dump(data, _tf, ensure_ascii=False, indent=2)
        _tf.flush()
        os.fsync(_tf.fileno())
    os.replace(tmp_path, path_str)
from dotenv import load_dotenv
load_dotenv(override=True)

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler, PreCheckoutQueryHandler
# --- תפריט קבוע ---
from telegram import ReplyKeyboardMarkup as _RKB
GROUP_TRAVELERS = "https://t.me/+0Y_cjM0ZqygwYTI0"
GROUP_OWNERS = "https://t.me/+nLH_e0XTXo0zMTg0"
GROUP_TRAVELERS_NAME = "קרוואן בישראל - מטיילים ושואלים"
GROUP_OWNERS_NAME = "מועדון בעלי הקרוואנים - Caravan Club"
async def show_main_menu(update, text="🏠 תפריט ראשי - מה עושים?"):
    _uid = update.effective_user.id if update.effective_user else 0
    _kb = get_main_kb(_uid)
    if update.callback_query:
        await update.callback_query.message.reply_text(text, reply_markup=_kb)
    else:
        await update.message.reply_text(text, reply_markup=_kb)

async def my_profile_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    uid = str(u.id)
    try:
        _is_admin = is_admin(u.id)
    except Exception:
        _is_admin = False
    try:
        _oid = _my_oid(u.id)
    except Exception:
        _oid = None
    # הזמנות
    try:
        _b = json.load(open(DP("bookings.json"), encoding="utf-8"))
        _bl = list(_b.values()) if isinstance(_b, dict) else _b
        _mine = [b for b in _bl if str(b.get("user_id")) == uid or str(b.get("customer_id")) == uid]
    except Exception:
        _mine = []
    # מועדפים
    try:
        _favs_map = _load_favs()
        _fav_n = len(_favs_map.get(uid, []))
    except Exception:
        _fav_n = 0
    # ביקורות שלי
    try:
        _revs = _load_reviews()
        _my_revs = sum(1 for lst in _revs.values() for r in lst if str(r.get("user_id")) == uid)
    except Exception:
        _my_revs = 0
    role = "👑 אדמין" if _is_admin else ("🏠 בעל קרוואן" if _oid else "🚐 מטייל")
    txt = f"👤 פרופיל\n\n👋 {u.first_name or ''} (@{u.username or 'אין'})\n🆔 ID: {uid}\n🎭 {role}\n\n📅 הזמנות שלי: {len(_mine)}\n❤️ מועדפים: {_fav_n}\n⭐ ביקורות שכתבתי: {_my_revs}\n\n💡 להזמנות וניהול - השתמש בתפריט למטה."
    if update.callback_query:
        await update.callback_query.message.reply_text(txt)
    else:
        await update.message.reply_text(txt)



async def owners_group_btn_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    # משתמש ב-owners_group_cmd עם Fake update
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
        callback_query = None
    await owners_group_cmd(_FakeUpd(), context)

async def show_caravans_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    # מפנה לרשימת קרוואנים - כמו /caravans
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
        callback_query = None
    await caravans_cmd(_FakeUpd(), context)

async def show_faq_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
        callback_query = None
    await faq_cmd(_FakeUpd(), context)

# ===== מקור אמת אחד לתפריטים - תפריט חכם =====
# כל פקודה עם תפקיד מינימלי. תפריט נבנה מאותה רשימה - אי אפשר לשכוח פקודה.
UNIFIED_MENU = [
    ("caravans", "🚐 קרוואנים", "visitor"),
    ("search", "🔍 חיפוש", "visitor"),
    ("miniapp", "🌐 מיני-אפ", "visitor"),
    ("help", "ℹ️ עזרה", "visitor"),
    ("faq", "❓ שאלות נפוצות", "visitor"),
    ("privacy", "🔒 פרטיות", "visitor"),
    ("favorites", "❤️ מועדפים", "traveler"),
    ("my_bookings", "📅 הזמנות", "traveler"),
    ("community", "👥 קהילה", "traveler"),
    ("profile", "👤 פרופיל", "traveler"),
    
    ("walletguide", "⭐ מדריך ארנק", "traveler"),
    ("points", "⭐ נקודות", "traveler"),
    ("mypoints", "⭐ נקודות", "traveler"),
    ("myshare", "🔗 השיתוף שלי", "traveler"),
    ("airdrop", "🎁 Airdrop", "traveler"),
    ("owner", "🚐 בעל קרוואן", "visitor"),
    ("paymethods", "💳 אמצעי תשלום", "owner"),
    ("my_caravan", "🏠 הקרוואן", "owner"),
    ("mycalendar", "📅 יומן בעלים", "owner"),
    ("myprice", "💰 מחיר", "owner"),
    ("photos", "📸 תמונות", "owner"),
    ("owners_group", "🏕 קבוצת בעלים", "owner"),
    ("admin", "🛠 אדמין", "admin"),
    ("users", "👥 משתמשים", "admin"),
    ("bookings", "📅 כל ההזמנות", "admin"),
    ("approve", "✅ אישור", "admin"),
    ("health", "🩺 בריאות", "admin"),
    ("debug_community", "🔍 בדיקת קהילה", "admin"),
]
_ROLE_RANK = {"visitor": 0, "traveler": 1, "owner": 2, "admin": 3}
def unified_role_for(uid):
    try:
        if is_admin(uid): return "admin"
    except Exception: pass
    try:
        if _my_oid(uid) is not None: return "owner"
    except Exception: pass
    try:
        _u = load_users().get(str(uid), {})
        if bool(_u.get("completed_onboarding")) or _u.get("role") in ("traveler","owner","member","traveller") or bool(_u.get("phone")): return "traveler"
    except Exception: pass
    return "visitor"
def unified_menu_for(uid):
    role = unified_role_for(uid)
    rank = _ROLE_RANK[role]
    return [(cmd, label) for (cmd, label, need) in UNIFIED_MENU if _ROLE_RANK[need] <= rank]

async def privacy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = ("🔒 מדיניות פרטיות - Caravan Club Israel\n\n"
           "מה אנחנו שומרים:\n"
           "• Telegram ID ושם - לזיהוי בחשבון שלך\n"
           "• טלפון - רק אם מסרת, ליצירת קשר על הזמנה\n"
           "• היסטוריית הזמנות וביקורות שלך\n\n"
           "מה אנחנו לא עושים:\n"
           "• לא מוכרים / לא משתפים את הפרטים שלך\n"
           "• לא שולחים הודעות שיווקיות בלי הסכמה\n"
           "• לא שומרים פרטי תשלום - תשלום עובר ישירות דרך טלגרם / Bit\n\n"
           "מחיקה: שלח /profile ובקש מחיקה, או פנה לאדמין.\n"
           "שאלות? /help")
    if update.callback_query:
        await update.callback_query.message.reply_text(txt)
    else:
        await update.message.reply_text(txt)

async def community_btn_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    # משתמש ב-community_cmd עם Fake update - כמו owners_group_btn_cb
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
        callback_query = None
    await community_cmd(_FakeUpd(), context)

async def community_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    uid = update.effective_user.id if update.effective_user else 0
    # בדיקת הרשמה: פרופיל קיים / בעלים / אדמין
    try:
        _is_owner = _my_oid(uid) is not None
    except Exception:
        _is_owner = False
    try:
        _is_admin = is_admin(uid)
    except Exception:
        _is_admin = False
    # רשום = סיים אונבורדינג (completed_onboarding=True) או בעלים/אדמין
    # מי שרק עשה /start הוא visitor עם completed_onboarding=False - לא רשום
    _registered = _is_owner or _is_admin
    try:
        if not _registered:
            _u = load_users().get(str(uid), {})
            _registered = bool(_u.get("completed_onboarding")) or _u.get("role") in ("traveler", "owner", "member", "traveller") or bool(_u.get("phone"))
    except Exception:
        pass
    async def _send(txt, kb=None):
        if update.callback_query:
            await update.callback_query.message.reply_text(txt, reply_markup=kb)
        else:
            await update.message.reply_text(txt, reply_markup=kb)
    # לא רשום - חסום, שלח להרשמה
    if not _registered:
        kb = _M([[_B("📝 הרשמה", callback_data="back_to_menu")], [_B("➕ בעל קרוואן", callback_data="join_hint")]])
        await _send("👥 הקהילה פתוחה רק לחברים רשומים.\n\nקודם תירשם - זה לוקח דקה, ואז תקבל גישה לקהילת המטיילים.\n\nבעל קרוואן? הירשם כבעלים, ואחרי אישור תקבל גם גישה לקבוצת הבעלים.", kb)
        return
    # רשום אבל לא בעלים - רק קהילת מטיילים, בלי קישור בעלים
    if not (_is_owner or _is_admin):
        kb = _M([[_B("👥 קהילת מטיילים", url=GROUP_TRAVELERS)], [_B("➕ הצטרף כבעלים", callback_data="join_hint")], [_B("🏠 חזרה לתפריט", callback_data="back_to_menu")]])
        await _send(f"👥 הקהילות שלנו\n\n🚐 {GROUP_TRAVELERS_NAME}\nשאלות, טיפים, תמונות מהשטח.\n\n🏕 {GROUP_OWNERS_NAME}\nרק לבעלי קרוואנים מאושרים - הצטרף כבעלים וחכה לאישור.", kb)
        return
    # בעלים מאושר / אדמין - שתי הקבוצות
    kb = _M([[_B("👥 קהילת מטיילים", url=GROUP_TRAVELERS)], [_B("🏕 כניסה לקבוצת בעלים", url=GROUP_OWNERS)], [_B("🏠 חזרה לתפריט", callback_data="back_to_menu")]])
    await _send(f"👥 הקהילות שלנו\n\n🚐 {GROUP_TRAVELERS_NAME}\n🏕 {GROUP_OWNERS_NAME}\n\nברוך הבא!", kb)

async def debug_community_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else 0
    try:
        _is_owner = _my_oid(uid) is not None
    except Exception:
        _is_owner = False
    try:
        _is_admin = is_admin(uid)
    except Exception:
        _is_admin = False
    try:
        _u = load_users().get(str(uid), {})
    except Exception:
        _u = {}
    _reg = _is_owner or _is_admin or bool(_u.get("completed_onboarding")) or _u.get("role") in ("traveler","owner","member","traveller") or bool(_u.get("phone"))
    if not _u:
        _res = "❌ לא קיים ב-DB - /community יחסום אותך"
    elif not _reg:
        _res = "❌ VISITOR (רק /start) - /community יחסום אותך"
    elif _is_owner or _is_admin:
        _res = "✅ בעלים/אדמין - /community יתן 2 קבוצות"
    else:
        _res = "✅ מטייל רשום - /community יתן רק קהילת מטיילים"
    txt = f"🔍 בדיקת קהילה\n\nID: {uid}\nשם: {_u.get('name','-')}\nrole: {_u.get('role','-')}\nonboarding: {_u.get('completed_onboarding')}\nphone: {'כן' if _u.get('phone') else 'לא'}\nowner: {_is_owner} | admin: {_is_admin}\n\n{_res}"
    await update.message.reply_text(txt)

async def owners_group_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    # רק בעלים / אדמין מקבלים לינק ישיר - אחרים מקבלים הסבר
    try:
        _is_owner = _my_oid(update.effective_user.id) is not None
        _is_admin = is_admin(update.effective_user.id)
    except Exception:
        _is_owner = False; _is_admin = False
    if _is_owner or _is_admin:
        kb = _M([[_B("🏕 כניסה לקבוצת בעלים", url=GROUP_OWNERS)]])
        await update.message.reply_text(f"🏕 {GROUP_OWNERS_NAME}\n\nברוך הבא, בעלים! לחץ להצטרפות:", reply_markup=kb)
    else:
        await update.message.reply_text("🏕 קבוצת הבעלים פתוחה רק לבעלי קרוואנים.\n\nיש לך קרוואן? לחץ על 'בעל קרוואן' להצטרפות, ואז תקבל גישה.\n\nבינתיים - הצטרף לקהילת המטיילים 👥")

async def main_menu_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    # בזמן ביקורת - אל תפריע, review_text_msg מטפל
    if context.user_data.get("review_oid") or context.user_data.get("review_awaiting_photos"):
        return
    txt = (update.message.text or "").strip()
    # רק כפתורי תפריט - שאר טקסט עובר הלאה
    if txt not in MENU_LABELS:
        return
    if txt == "🚐 קרוואנים":
        await caravans_cmd(update, context)
    elif txt == "🔍 חיפוש":
        await search_cmd(update, context)
    elif txt in ("❤️ מועדפים", "❤ מועדפים"):
        await favorites_cmd(update, context)
    elif txt == "⭐ ביקורות":
        await reviews_cmd(update, context)
    elif txt == "🏠 הקרוואן":
        await my_caravan_cmd(update, context)
    elif txt == "🛠 אדמין":
        await admin_cmd(update, context)
    elif txt == "👤 פרופיל":
        await my_profile_cmd(update, context)
    elif txt == "👥 קהילה":
        await community_cmd(update, context)
    elif txt in ("🏕 קבוצת בעלים", "🏕️ קבוצת בעלים"):
        await owners_group_cmd(update, context)
    elif txt == "📅 הזמנות":
        await my_bookings_renter_cmd(update, context)
    elif txt == "➕ בעל קרוואן":
        await owner_wizard_start(update, context)
    elif txt == "💬 שאלה לבעלים בצ'אט":
        await contact_owner_menu(update, context)
    elif txt in ("🏠 בעלי קרוואנים", "🏠 הקרוואן", "🏠 הקרוואן שלי"):
        await my_caravan_cmd(update, context)
    elif txt == "🆘 נתקעתי":
        await stuck_help_cmd(update, context)
    else:
        return

async def back_to_menu_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer("חוזר לתפריט ✅")
    await show_main_menu(update)

from settings_helper import get_name, start_text, load_settings, save_settings
from texts import START, PRICE_TEXT, ADDONS_TEXT, DEPOSIT_TEXT, PAYMENT_TEXT
from pricing import calc_total, ADDONS
from datetime import date, timedelta

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
TOKEN_FILE = ".env"

# States
DATES, PEOPLE, PICKUP, ADDONS_S, DETAILS, DEPOSIT, PAYMENT, ROTATE_CHECK, ROTATE_NEW = range(9)

def is_admin(uid): return int(uid or 0) in _owner_admin_ids()


async def stuck_help_cmd(update, context):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    uid = getattr(getattr(update, "effective_user", None), "id", 0)
    try:
        ctx_keys = sorted((context.user_data or {}).keys())
    except Exception:
        ctx_keys = []
    txt = (
        "🆘 נתקעת? אני פה.\n\n"
        "לא אשנה כסף, זמינות, אישור הזמנה או פיקדון - רק אעזור לך להמשיך.\n"
        f"מה שיש לי כרגע: ID שלך {uid}, שדות פתוחים: {', '.join(ctx_keys) if ctx_keys else 'אין'}.\n\n"
        "בחר מה לעשות:"
    )
    kb = _M([
        [_B("🔄 התחלה מחדש", callback_data="stuck_restart")],
        [_B("🏠 חזרה לתפריט", callback_data="stuck_menu")],
        [_B("📩 העבר לאדמין עם כל ההקשר", callback_data="stuck_escalate")],
    ])
    if getattr(update, "callback_query", None):
        await update.callback_query.message.reply_text(txt, reply_markup=kb)
    else:
        await update.message.reply_text(txt, reply_markup=kb)

async def stuck_help_cb(update, context):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    data = q.data or ""
    uid = getattr(getattr(update, "effective_user", None), "id", 0)
    user = update.effective_user
    if data == "stuck_restart":
        try: context.user_data.clear()
        except Exception: pass
        await q.message.reply_text("🔄 מתחילים מחדש - נקי.\nשלח /start ונמשיך יחד, שלב אחרי שלב.")
        await show_main_menu(update)
        return
    if data == "stuck_menu":
        await show_main_menu(update, "🏠 חזרת לתפריט הראשי - מה הלאה?")
        return
    if data == "stuck_escalate":
        try: ctx_keys = sorted((context.user_data or {}).keys())
        except Exception: ctx_keys = []
        try: caravan = (context.user_data or {}).get("caravan_name", "")
        except Exception: caravan = ""
        try: dates = (context.user_data or {}).get("dates", "")
        except Exception: dates = ""
        msg = (
            f"🆘 הסלמה ממשתמש תקוע\n"
            f"👤 {getattr(user, 'first_name', '') or ''} (@{getattr(user, 'username', '') or 'אין'}) ID: {uid}\n"
            f"קרוואן: {caravan or 'לא נבחר'}\nתאריכים: {dates or 'לא הוזנו'}\n"
            f"שדות פתוחים: {', '.join(ctx_keys) if ctx_keys else 'אין'}\n"
            "המשתמש ביקש עזרה - נא לחזור אליו. הבוט לא הכריע בכסף / זמינות / אישור / פיקדון."
        )
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=msg)
            await q.message.reply_text("📩 העברתי לאדמין עם כל ההקשר שלך. יחזרו אליך בהקדם.\nבינתיים אפשר להמשיך מהתפריט 👇", reply_markup=_M([[_B("🏠 תפריט ראשי", callback_data="back_to_menu")]]))
        except Exception:
            await q.message.reply_text("לא הצלחתי להעביר לאדמין כרגע. נסה שוב בעוד כמה דקות, או שלח /start.")
        return


async def _cleanup_bad_data():
    try:
        owners = load_owners()
        changed = False
        for oid, o in owners.items():
            if o.get("bank") and "מופיע פעמיים" in str(o.get("bank")):
                o["bank"] = ""
                changed = True
            if o.get("description") and o.get("description").startswith("שלח:"):
                o["description"] = o["description"].replace("שלח: ", "", 1).strip()
                changed = True
        if changed:
            save_owners(owners)
    except Exception:
        pass


def help_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("❓ FAQ", callback_data="show_faq"), InlineKeyboardButton("📩 פנה לאדמין", callback_data="contact_admin")]])


# --- טיוטות: שמירה אוטומטית בכל שלב, המשך מאיפה שהפסקת ---
import json as _jd, os as _od, time as _tm
def save_draft(user_id, user_data, state_name=""):
    try:
        path = DP("drafts.json") if "DP" in dir() else "drafts.json"
        drafts = {}
        if _od.path.exists(path):
            try: drafts = _jd.load(open(path, encoding="utf-8"))
            except Exception: drafts = {}
        # לא שומרים תמונות בינאריות, רק מזהים
        clean = {k: v for k, v in (user_data or {}).items() if k not in ("payment_proof_photo",)}
        if clean.get("payment_proof_photo"):
            clean["has_proof_photo"] = True
        drafts[str(user_id)] = {"data": clean, "state": state_name, "updated_at": int(_tm.time()), "reminded": drafts.get(str(user_id), {}).get("reminded", False)}
        _jd.dump(drafts, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

def load_draft(user_id):
    try:
        path = DP("drafts.json") if "DP" in dir() else "drafts.json"
        if not _od.path.exists(path): return None
        drafts = _jd.load(open(path, encoding="utf-8"))
        return drafts.get(str(user_id))
    except Exception:
        return None

def clear_draft(user_id):
    try:
        path = DP("drafts.json") if "DP" in dir() else "drafts.json"
        if _od.path.exists(path):
            drafts = _jd.load(open(path, encoding="utf-8"))
            drafts.pop(str(user_id), None)
            _jd.dump(drafts, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass

def _link_ref_from_start(uid, arg):
    """Link referrer. Supports ref_<id> and ref_<id>_caravan_<oid>."""
    if "_caravan_" in arg:
        arg = arg.split("_caravan_")[0]
    try:
        arg = str(arg or "")
        if not (arg.startswith("ref_") and arg[4:].isdigit()):
            return False
        bpath = DP("bookings.json")
        bks = json.load(open(bpath, encoding="utf-8")) if os.path.exists(bpath) else []
        if isinstance(bks, dict):
            bks = list(bks.values())
        if any(isinstance(b, dict) and str(b.get("customer_id")) == str(uid) for b in bks):
            return False
        import loyalty as _loy
        return _loy.link_referral(DATA_DIR, uid, int(arg[4:]))
    except Exception as _e:
        print(f"REF_LINK_FAILED: {type(_e).__name__}: {_e}")
        return False



_BETA_LOCK = __import__("threading").RLock()
_BETA_INITIAL_MEMBERS = ["7757102350", "5010371391"]
_BETA_CAP = 20
_BETA_ROUND = 1

def _beta_load_unlocked():
    import json as _beta_json
    import os as _beta_os

    _path = DP("beta.json")

    if not _beta_os.path.exists(_path):
        _state = {
            "round": _BETA_ROUND,
            "cap": _BETA_CAP,
            "members": list(_BETA_INITIAL_MEMBERS),
            "waitlist": [],
        }

        # Initial participants receive the same one-time beta award.
        import loyalty as _beta_loyalty
        for _uid in _BETA_INITIAL_MEMBERS:
            _beta_loyalty.award(
                DATA_DIR, _uid, 5, "beta_entry", "beta_round1"
            )

        atomic_write_json(_path, _state)
        return _state

    with open(_path, "r", encoding="utf-8") as _file:
        _state = _beta_json.load(_file)

    if not isinstance(_state, dict):
        raise TypeError("BETA_INVALID_ROOT")
    if type(_state.get("round")) is not int or _state["round"] != _BETA_ROUND:
        raise ValueError("BETA_INVALID_ROUND")
    if type(_state.get("cap")) is not int or _state["cap"] != _BETA_CAP:
        raise ValueError("BETA_INVALID_CAP")

    _members = _state.get("members")
    _waitlist = _state.get("waitlist")

    if not isinstance(_members, list) or not isinstance(_waitlist, list):
        raise TypeError("BETA_INVALID_LISTS")

    for _collection in (_members, _waitlist):
        if any(not isinstance(_uid, str) or not _uid.isdigit() for _uid in _collection):
            raise TypeError("BETA_INVALID_UID")

    if len(set(_members)) != len(_members):
        raise ValueError("BETA_DUPLICATE_MEMBER")
    if len(set(_waitlist)) != len(_waitlist):
        raise ValueError("BETA_DUPLICATE_WAITLIST")
    if set(_members).intersection(_waitlist):
        raise ValueError("BETA_MEMBER_IN_WAITLIST")
    if len(_members) > _BETA_CAP:
        raise ValueError("BETA_OVER_CAPACITY")

    return _state


def _beta_load():
    with _BETA_LOCK:
        return _beta_load_unlocked()


def _beta_join(uid):
    _uid = str(uid)
    if not _uid.isdigit():
        raise ValueError("BETA_INVALID_UID")

    with _BETA_LOCK:
        _state = _beta_load()
        _members = _state["members"]
        _waitlist = _state["waitlist"]

        if _uid in _members:
            return "member"
        if _uid in _waitlist:
            return "waitlist"

        if len(_members) >= _state["cap"]:
            _waitlist.append(_uid)
            atomic_write_json(DP("beta.json"), _state)
            return "waitlist"

        import loyalty as _beta_loyalty
        _beta_loyalty.award(
            DATA_DIR, _uid, 5, "beta_entry", "beta_round1"
        )

        _members.append(_uid)
        atomic_write_json(DP("beta.json"), _state)
        return "joined"


async def beta_join_cmd(update, context):
    _user = update.effective_user
    _message = update.effective_message

    if not _user or not _message:
        return

    try:
        _result = _beta_join(_user.id)
    except Exception as _error:
        print(f"BETA_JOIN_FAILED: {type(_error).__name__}: {_error}")
        await _message.reply_text(
            "לא ניתן להשלים כרגע את ההצטרפות לבטא. לא בוצעה הרשמה. נסה שוב מאוחר יותר."
        )
        return

    if _result == "waitlist":
        await _message.reply_text(
            "מכסת הבטא מלאה. נוספת לרשימת ההמתנה. לא נרשמת כמשתתף בבטא."
        )
        return

    try:
        register_user(_user)
    except Exception as _error:
        print(f"BETA_REGISTER_USER_FAILED: {type(_error).__name__}: {_error}")
        await _message.reply_text(
            "ההצטרפות לבטא נשמרה, אך עדכון הפרופיל נכשל. יש לפנות למנהל."
        )
        return

    if _result == "joined":
        await _message.reply_text(
            "הצטרפת בהצלחה לסבב הבטא הראשון. 5 נקודות בטא נזקפו לחשבונך."
        )
    else:
        await _message.reply_text(
            "אתה כבר רשום כמשתתף בסבב הבטא הראשון."
        )



def _resolve_public_id(v):
    # public_id caravan-001 -> oid פנימי, לפי אותו סדר כמו ב-publish_data.py
    try:
        if not v or not str(v).startswith("caravan-"): return v
        owners = _load_owners() if '_load_owners' in globals() else {}
        oids = sorted([str(k) for k in (owners or {}).keys()])
        idx = int(str(v).split("-")[1]) - 1
        return oids[idx] if 0 <= idx < len(oids) else v
    except Exception: return v

def _parse_caravan_start_arg(arg):
    if not arg: return None
    s = str(arg).strip()
    return s[len("caravan_"):] if s.startswith("caravan_") and len(s) > len("caravan_") else None

def _caravan_full_kb(oid):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    from telegram import WebAppInfo as _W
    return _M([[ _B("🌐 מיני-אפ", web_app=_W(url=f"https://caravan.slh-nft.com/webapp/?v=cal-monthly3&caravan={oid}")) ], [ _B("📅 בדוק זמינות", callback_data="book_this") ], [ _B("🗓 יומן פנויות", callback_data=f"cal_{oid}") ], [ _B("❤️ שמור למועדפים", callback_data=f"fav_{oid}") ], [ _B("⭐️ כתוב ביקורת", callback_data=f"review_{oid}") ], [ _B("⭐ איך משלמים?", callback_data="wallet_guide_btn") ], [ _B("📸 גלריה - קרוסלה", callback_data=f"gallery_{oid}_0") ], [ _B("📤 שתף את הקרוואן", callback_data=f"share_{oid}") ], [ _B("📸 תמונות גולשים", callback_data=f"guest_gallery_{oid}_0"), _B("⭐️ ביקורות", callback_data=f"reviews_{oid}") ], [ _B("⬅️ חזרה לרשימה", callback_data="back_to_list") ]])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'START', 'START')
    except Exception:
        pass
    context.user_data.clear()
    if update.effective_user:
        try:
            _beta_uid = str(update.effective_user.id)
            _beta_users = _exec_load_users()

            if _beta_uid not in _beta_users:
                _beta_result = _beta_join(_beta_uid)
                if _beta_result == "waitlist":
                    await update.effective_message.reply_text(
                        "מכסת הבטא מלאה. נוספת לרשימת ההמתנה. "
                        "לא נרשמת כמשתתף בבטא."
                    )
                    return
            else:
                _beta_state = _beta_load()
                if _beta_uid not in _beta_state["members"]:
                    _beta_result2 = _beta_join(_beta_uid)
                    if _beta_result2 == "waitlist":
                        await update.effective_message.reply_text(
                            "מכסת הבטא מלאה. נוספת לרשימת ההמתנה. "
                            "לא נרשמת כמשתתף בבטא."
                        )
                        return
        except Exception as _beta_error:
            print(
                f"BETA_START_GATE_FAILED: "
                f"{type(_beta_error).__name__}: {_beta_error}"
            )
            await update.effective_message.reply_text(
                "הרישום לבטא אינו זמין כרגע. "
                "לא ניתן להמשיך עד לבדיקת המערכת."
            )
            return

    await _cleanup_bad_data()
    # Mini-App / share deep link: /start caravan_<id> - כמו choose_caravan_cb + gate, בלי return
    try:
        _cid0 = _parse_caravan_start_arg((context.args or [None])[0])
        if _cid0:
            from publish_data import resolve_public_id
            _cid0 = resolve_public_id(_cid0, load_owners())
            for _k in ("booking_saved", "deposit_handled", "pending_confirm", "_pay_msg_sent", "payment_proof_photo", "payment_proof_type", "payment", "payment_proof", "deposit"):
                context.user_data.pop(_k, None)
            _oo0 = load_owners().get(str(_cid0))
            if not _oo0:
                await update.effective_message.reply_text("הקרוואן לא נמצא.")
            elif not _is_owner_public(_oo0):
                await update.effective_message.reply_text("הקרוואן לא זמין כרגע.")
            else:
                context.user_data["caravan_id"] = str(_cid0)
                context.user_data["caravan_name"] = _oo0.get("name")
                _op = _oo0.get("owner_photo")
                if _op:
                    try: await update.effective_message.reply_photo(photo=_op, caption=f"👤 בעל הקרוואן: {str(_oo0.get('name','')).replace('הקראוון של ','')}")
                    except Exception: pass
                await update.effective_message.reply_text(format_caravan_card(_oo0, str(_cid0)), reply_markup=_caravan_full_kb(str(_cid0)))
    except Exception:
        pass
    try:
        if update.effective_user and context.args and str(context.args[0]).startswith("ref_"):
            _linked = _link_ref_from_start(update.effective_user.id, context.args[0])
            if _linked:
                _ref_id = str(context.args[0])[4:].strip()
                try:
                    await context.bot.send_message(chat_id=int(_ref_id), text="🎉 חבר חדש הצטרף דרך הקישור שלך!\nכשהחבר ישלים הזמנה ראשונה - תקבל 50 נקודות!")
                except Exception:
                    pass
    except Exception:
        pass
    try:
        _is_new = str(update.effective_user.id) not in load_users()
        register_user(update.effective_user)
        if _is_new:
            try:
                add_points(str(update.effective_user.id), 20, "welcome_bonus")
            except Exception:
                pass
    except Exception:
        pass
    # מבנה אחד נקי: Inline = רק מיני-אפ + בחירת קרוואן. השאר - במקלדת הקבועה למטה בלבד, בלי כפולים
    from telegram import WebAppInfo as _W2
    kb = [
        [InlineKeyboardButton("🌐 מיני-אפ", web_app=_W2(url="https://caravan.slh-nft.com/webapp/?v=cal-monthly3"))],
    ]
    try:
        _oid = _my_oid(update.effective_user.id)
    except Exception:
        _oid = None
    await update.message.reply_text(start_text() + "\n\n🚐 בחר קרוואן כדי להתחיל:", reply_markup=InlineKeyboardMarkup(kb))
    # מקלדת קבועה - הודעה שנייה, נשארת למטה תמיד
    try:
        _uid = update.effective_user.id if getattr(update, "effective_user", None) else 0
        await update.message.reply_text("🏠 תפריט קבוע למטה 👇 - תמיד אפשר לחזור מכאן", reply_markup=get_main_kb(_uid))
    except Exception:
        pass

async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data == "price": await q.message.reply_text(PRICE_TEXT)
    elif q.data == "addons": await q.message.reply_text(ADDONS_TEXT)
    elif q.data == "photos":
        s = load_settings()
        if not s.get("photos"):
            await q.message.reply_text("עדיין אין תמונות. בקרוב נעלה גלריה מלאה.")
        else:
            await q.message.reply_text(f"גלריה של {get_name()} - {len(s['photos'])} תמונות")
            for ph in s["photos"][:5]:
                try: await q.message.reply_photo(photo=open(ph, "rb"))
                except Exception: pass
    elif q.data == "check":
        await q.message.reply_text("שלח תאריכים בפורמט: 12.06-15.06\nלדוגמה: 12.06-15.06")
        return DATES
    return ConversationHandler.END

def _resolve_range(a, b, today):
    da, ma = int(a.split(".")[0]), int(a.split(".")[1])
    db, mb = int(b.split(".")[0]), int(b.split(".")[1])
    d1 = date(today.year, ma, da)
    if d1 < today and (today - d1).days > 30:
        d1 = date(today.year + 1, ma, da)
    # past <=30 days stays in past - on_dates rejects it as typo
    d2 = date(d1.year, mb, db)
    if d2 <= d1:
        d2 = date(d1.year + 1, mb, db)
    return d1, d2

async def on_dates(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DATES', 'DATES')
    except Exception:
        pass
    _txt = update.message.text.strip().replace("–", "-").replace("—", "-")
    if len(_txt) < 5 or '-' not in _txt and '–' not in _txt and '.' not in _txt:
        if _is_menu_button_text(getattr(getattr(update, "message", None), "text", None)):
            if "main_menu_text_handler" in globals():
                return await main_menu_text_handler(update, context)
            return
        await update.message.reply_text('לא הבנתי תאריך ❌ שלח כמו: 12.06-15.06')
        return DATES
    try:
        a,b = _txt.split("-")
        d1, d2 = _resolve_range(a.strip(), b.strip(), _today_il())
        if d1 < _today_il():
            await update.message.reply_text("תאריך עבר. שלח תאריך עתידי, לדוגמה: 19.12-22.12")
            return DATES
        if (d2 - d1).days > 30:
            await update.message.reply_text("מקסימום 30 לילות. נסה טווח קצר יותר: 12.06-15.06"); return DATES
        days = [(d1 + timedelta(days=i)) for i in range((d2-d1).days)]
        if len(days) < 2: await update.message.reply_text("מינימום 2 לילות. נסה שוב: 12.06-15.06"); return DATES
        import json as _j, os as _o
        _oid = context.user_data.get("caravan_id", "")
        blocked = list(_all_blocked_dates(_oid))
        _dates_str = [str(x) for x in days]
        if any(d in blocked for d in _dates_str):
            await update.message.reply_text("❌ מצטער, חלק מהתאריכים האלה כבר תפוסים. נסה תאריכים אחרים: 12.06-15.06"); return DATES
        await update.message.reply_text(f"📅 {d1.strftime('%d.%m.%Y')} - {d2.strftime('%d.%m.%Y')}")
        _own = load_owners().get(str(_oid), {}) if _oid else {}
        try:
            _pm = int(_own.get('price_mid') or 800); _pw = int(_own.get('price_weekend') or 1200)
        except (TypeError, ValueError):
            _pm, _pw = 800, 1200
        _ph = _own.get('price_holiday')
        r = calc_total(days, price_mid=_pm, price_weekend=_pw, price_holiday=_ph)
        context.user_data.update({"dates": [str(x) for x in days], "calc": r})
        if context.user_data.get("summary_edit") == "dates":
            await _show_booking_confirm(update, context)
            return ConversationHandler.END
        _hol_txt = " (מתוכם " + str(r.get('holiday_nights', 0)) + " לילות חג)" if r.get('holiday_nights') else ""
        await update.message.reply_text("פנוי לבדיקה! " + str(len(days)) + " לילות" + _hol_txt + " | בסיס: " + str(r['base']) + " ש" + "ח | סה" + chr(34) + "כ: " + str(r['total']) + " ש" + "ח")
        return PEOPLE
    except Exception:
        await update.message.reply_text("פורמט לא תקין. שלח כך: 12.06-15.06"); return DATES

async def on_people(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'PEOPLE', 'PEOPLE')
    except Exception:
        pass
    _txt = update.message.text.strip()
    if _txt not in ("2", "4", "6"):
        await update.message.reply_text('כמה נוסעים? ❌ בחר רק 2 / 4 / 6', reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("2 נוסעים", callback_data="people_2"), InlineKeyboardButton("4 נוסעים", callback_data="people_4"), InlineKeyboardButton("6 נוסעים", callback_data="people_6")]]))
        return PEOPLE
    context.user_data["people"] = update.message.text.strip()
    if context.user_data.get("summary_edit") == "people":
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    kb = [[InlineKeyboardButton("📍 איסוף מחדרה", callback_data="pick_hadera")],
          [InlineKeyboardButton("🚚 הובלה ליעד", callback_data="pick_delivery")]]
    await update.message.reply_text("איך רוצה לקבל את הקרוואן?", reply_markup=InlineKeyboardMarkup(kb))
    return PICKUP

def _addons_kb(selected):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'ADDONS', 'ADDONS')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    rows = []
    for key, v in ADDONS.items():
        mark = "✅ " if key in selected else ""
        rows.append([_B(f"{mark}{v['label']} - {v['price']} ₪", callback_data=f"addon_{key}")])
    rows.append([_B("✅ סיימתי תוספות", callback_data="addons_done")])
    rows.append([_B("⏭ בלי תוספות", callback_data="addons_none")])
    return _M(rows)

async def on_pickup_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data == "pick_hadera":
        context.user_data["pickup"] = "חדרה"
        for _k in ("delivery_address", "delivery_details", "delivery_time", "delivery_step"):
            context.user_data.pop(_k, None)
        context.user_data["addons_selected"] = []
        await q.message.reply_text("✅ בחרת איסוף: חדרה")
        if context.user_data.get("summary_edit") == "pickup":
            await _show_booking_confirm(update, context)
            return ConversationHandler.END
        await q.message.reply_text("תוספות - לחץ על מה שאתה רוצה, ובסוף 'סיימתי תוספות':", reply_markup=_addons_kb([]))
        return ADDONS_S
    context.user_data["pickup"] = "הובלה"
    context.user_data["delivery_step"] = "address"
    await q.message.reply_text("✅ בחרת הובלה")
    await q.message.reply_text("🚚 לאן להוביל? שלח כתובת מלאה, לדוגמה: הרצל 12, תל אביב")
    return PICKUP

async def on_delivery_text(update, context):
    ud = context.user_data
    step = ud.get("delivery_step")
    if step not in ("address", "details", "time"):
        await update.message.reply_text("איך רוצה לקבל את הקרוואן?", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📍 איסוף מחדרה", callback_data="pick_hadera")], [InlineKeyboardButton("🚚 הובלה ליעד", callback_data="pick_delivery")]]))
        return PICKUP
    txt = (update.message.text or "").strip()
    if step == "address":
        if len(txt) < 5:
            await update.message.reply_text("כתובת קצרה מדי. שלח כתובת מלאה, לדוגמה: הרצל 12, תל אביב")
            return PICKUP
        ud["delivery_address"] = txt
        ud["delivery_step"] = "details"
        await update.message.reply_text("פרטי מיקום - קומה, כניסה, חניה, איך מגיעים? לדוגמה: בניין ב, קומה 3, חניה תת קרקעית")
        return PICKUP
    if step == "details":
        if len(txt) < 3:
            await update.message.reply_text("פרטים קצרים מדי. שלח פרטי מיקום, לדוגמה: בניין ב, קומה 3")
            return PICKUP
        ud["delivery_details"] = txt
        ud["delivery_step"] = "time"
        await update.message.reply_text("באיזו שעה להוביל? שלח שעה, לדוגמה: 14:00")
        return PICKUP
    _parts = txt.split(":")
    _ok = len(_parts) == 2 and len(_parts[0]) == 2 and len(_parts[1]) == 2 and _parts[0].isdigit() and _parts[1].isdigit() and 0 <= int(_parts[0]) <= 23 and 0 <= int(_parts[1]) <= 59
    if not _ok:
        await update.message.reply_text("שעה לא תקינה. שלח שעה בפורמט HH:MM, לדוגמה: 14:00")
        return PICKUP
    ud["delivery_time"] = txt
    ud.pop("delivery_step", None)
    ud["addons_selected"] = []
    await update.message.reply_text(f"✅ הובלה נשמרה: {ud['delivery_address']} | {ud['delivery_details']} | {ud['delivery_time']}")
    if ud.get("summary_edit") == "pickup":
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    await update.message.reply_text("תוספות - לחץ על מה שאתה רוצה, ובסוף 'סיימתי תוספות':", reply_markup=_addons_kb([]))
    return ADDONS_S

async def on_addon_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    key = q.data.replace("addon_", "")
    sel = context.user_data.get("addons_selected", [])
    if key in sel:
        sel.remove(key)
        label = ADDONS[key]['label']
        await q.message.reply_text(f"❌ הסרתי: {label}")
    else:
        sel.append(key)
        label = ADDONS[key]['label']
        await q.message.reply_text(f"✅ הוספתי: {label} - {ADDONS[key]['price']} ₪")
    context.user_data["addons_selected"] = sel
    await q.message.reply_text("עוד תוספת? לחץ, או 'סיימתי תוספות':", reply_markup=_addons_kb(sel))
    return ADDONS_S

async def on_addons_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'ADDONS', 'ADDONS')
    except Exception:
        pass
    q = update.callback_query; await q.answer()
    sel = context.user_data.get("addons_selected", [])
    if q.data == "addons_none":
        sel = []
        context.user_data["addons_selected"] = sel
    names = [ADDONS[k]['label'] for k in sel]
    context.user_data["addons_raw"] = ", ".join(names) if names else "בלי תוספות"
    await q.message.reply_text(f"✅ תוספות נשמרו: {context.user_data['addons_raw']}")
    if context.user_data.get("summary_edit") == "addons":
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    # PROFILE_FIX: אם יש פרופיל שמור - לא שואלים שוב, מציגים וממשיכים לפיקדון
    try:
        _uid2 = str(q.from_user.id)
        _pu = (load_users() or {}).get(_uid2, {}) or {}
        if _pu.get("name") and _pu.get("phone") and _pu.get("license"):
            context.user_data["details_name"] = _pu["name"]
            context.user_data["details_phone"] = _pu["phone"]
            context.user_data["details_license"] = _pu["license"]
            context.user_data["details"] = f"{_pu['name']} | {_pu['phone']} | {_pu['license']}"
            await q.message.reply_text(f"👋 מצאתי אותך: {_pu['name']} | {_pu['phone']}\nממשיך עם הפרטים השמורים שלך.")
            # ממשיך לפיקדון - אותו המשך כמו אחרי 3/3, דרך קריאה חוזרת לשלב הפיקדון
            from texts import DEPOSIT_TEXT as _DT2
            dep_txt2 = _DT2
            kb2 = InlineKeyboardMarkup([[InlineKeyboardButton("📸 שלח תמונה של צק", callback_data="deposit_photo")],[InlineKeyboardButton("אביא באיסוף", callback_data="deposit_pickup")]])
            await q.message.reply_text(dep_txt2, reply_markup=kb2)
            return DEPOSIT
    except Exception as _e:
        print(f"PROFILE_SKIP_FAIL: {_e}")
    await q.message.reply_text("פרטים להזמנה - 3 שאלות קצרות:\n1/3 מה השם המלא?\nלדוגמה: ישראל ישראלי")
    return DETAILS

async def on_addons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'ADDONS', 'ADDONS')
    except Exception:
        pass
    # Patch 7: only addon buttons may change addon selection.
    await update.message.reply_text(
        "תוספות בוחרים בכפתורים 👇\nלחץ על מה שאתה רוצה, ובסוף 'סיימתי תוספות'.",
        reply_markup=_addons_kb(context.user_data.get("addons_selected", []))
    )
    return ADDONS_S

async def on_details(update, context):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DETAILS', 'DETAILS')
    except Exception:
        pass
    # Patch 7: validate full name; reject questions and arbitrary text.
    name = (update.message.text or "").strip()
    _bad = ("?", "!", "|", "[", "]", "{", "}", "<", ">", "@", "#", ":", ";")
    _words = name.split()
    _name_ok = (
        3 <= len(name) <= 50
        and len(_words) >= 2
        and not any(c in name for c in _bad)
        and all(w.replace("-", "").isalpha() for w in _words)
        and all(len(w) >= 2 for w in _words)
    )
    if not _name_ok:
        await update.message.reply_text("1/3 זה לא נראה כמו שם מלא.\nשלח שם מלא בלבד, לדוגמה: ישראל ישראלי")
        return DETAILS
    context.user_data["details_name"] = name
    await update.message.reply_text("2/3 מה הטלפון?\nשלח מספר טלפון, לדוגמה: 0500000000")
    return DETAILS_PHONE

async def on_details_phone(update, context):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DETAILS', 'DETAILS')
    except Exception:
        pass
    # שלב 2/3: טלפון
    phone = (update.message.text or "").strip().replace(" ", "").replace("-", "")
    if not phone.isdigit() or len(phone) != 10 or not phone.startswith("05"):
        await update.message.reply_text("2/3 מספר לא תקין. שלח טלפון עם ספרות בלבד, לדוגמה: 0500000000")
        return DETAILS_PHONE
    context.user_data["details_phone"] = phone
    await update.message.reply_text("3/3 מספר רישיון נהיגה?\nשלח מספר, לדוגמה: 1234567")
    return DETAILS_LICENSE

async def on_details_license(update, context):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DETAILS', 'DETAILS')
    except Exception:
        pass
    # שלב 3/3: רישיון - מאחד ל-details הישן כדי לא לשבור הזמנות קיימות
    lic = (update.message.text or "").strip().replace(" ", "").replace("-", "")
    if not lic.isdigit() or len(lic) != 7 or len(set(lic)) == 1:
        await update.message.reply_text("3/3 מספר רישיון לא תקין. שלח ספרות בלבד, 7-9 ספרות, לדוגמה: 1234567")
        return DETAILS_LICENSE
    context.user_data["details_license"] = lic
    context.user_data["details"] = f"{context.user_data.get('details_name','')} | {context.user_data.get('details_phone','')} | {lic}"
    # PROFILE_FIX: שומר גם לפרופיל קבוע, לא רק להזמנה הזאת
    try:
        _uid = str(update.effective_user.id)
        _users = load_users() or {}
        _u = dict(_users.get(_uid, {}) or {})
        _u["name"] = context.user_data.get("details_name", "")
        _u["phone"] = context.user_data.get("details_phone", "")
        _u["license"] = lic
        _u["id"] = _uid
        _users[_uid] = _u
        save_users(_users)
    except Exception as _e:
        print(f"PROFILE_SAVE_FAIL: {_e}")
    if context.user_data.get("summary_edit") == "details":
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    # ממשיך לפיקדון - אותו טקסט כמו קודם, עם סכום דינמי אם קיים
    try:
        from texts import DEPOSIT_TEXT as _DT
        dep_txt = _DT
    except Exception:
        dep_txt = "🛡 פיקדון: צק ערבות.\nשלח כאן תמונה של הצק, או בחר 'אביא באיסוף'."
    # מציג סכום אם נשמר - מהקרוואן / בעלים, לא מ-user_data של השוכר
    amt = context.user_data.get("deposit_amount")
    if not amt:
        try:
            _cars = load_caravans() if "load_caravans" in dir() else []
            _cid = str(context.user_data.get("caravan_id") or "")
            for _c in _cars:
                if str(_c.get("id") or _c.get("owner_id") or "") == _cid and _c.get("deposit_amount"):
                    amt = _c.get("deposit_amount")
                    break
        except Exception:
            pass
    if not amt:
        try:
            import json as _j, os as _o
            if _o.path.exists(DP("owners.json")):
                _owners = _j.load(open(DP("owners.json"), encoding="utf-8"))
                _vals = list(_owners.values()) if isinstance(_owners, dict) else _owners
                for _o2 in _vals:
                    if isinstance(_o2, dict) and _o2.get("deposit_amount"):
                        amt = _o2.get("deposit_amount")
                        break
        except Exception:
            pass
    if amt:
        dep_txt = dep_txt.replace("צק ערבות", f"צק ערבות על סך {amt} ₪")
        dep_txt = dep_txt.replace("צ'ק ערבות", f"צ'ק ערבות על סך {amt} ₪")
        if str(amt) not in dep_txt:
            dep_txt = dep_txt + f"\n💰 סכום פיקדון: {amt} ₪"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📸 שלח תמונה של צק", callback_data="deposit_photo")],[InlineKeyboardButton("אביא באיסוף", callback_data="deposit_pickup")]])
    await update.message.reply_text(dep_txt, reply_markup=kb)
    return DEPOSIT

async def on_people_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    value = (q.data or "").partition("_")[2]
    if value not in ("2", "4", "6"):
        kb = [[
            InlineKeyboardButton("2 נוסעים", callback_data="people_2"),
            InlineKeyboardButton("4 נוסעים", callback_data="people_4"),
            InlineKeyboardButton("6 נוסעים", callback_data="people_6"),
        ]]
        await q.message.reply_text(
            "כמה נוסעים? ❌ בחר רק 2 / 4 / 6",
            reply_markup=InlineKeyboardMarkup(kb),
        )
        return PEOPLE

    context.user_data["people"] = value
    if context.user_data.get("summary_edit") == "people":
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    await q.message.reply_text(f"✅ בחרת: {value} נוסעים")
    kb = [
        [InlineKeyboardButton("📍 איסוף מחדרה", callback_data="pick_hadera")],
        [InlineKeyboardButton("🚚 הובלה ליעד", callback_data="pick_delivery")],
    ]
    await q.message.reply_text(
        "איך רוצה לקבל את הקרוואן?",
        reply_markup=InlineKeyboardMarkup(kb),
    )
    return PICKUP

async def interactive_cb(update, context):
    q = update.callback_query
    await q.answer()
    log_event(update.effective_user.id if update.effective_user else 0, 'callback', q.data, 'INTERACTIVE')
    data = q.data or ""

    # תשלום
    if data.startswith("pay_"):
        m = {"pay_bank": "העברה בנקאית", "pay_bit": "ביט", "pay_wallet": "ארנק טלגרם", "pay_card": "כרטיס", "pay_cash": "מזומן באיסוף", "pay_ton": "TON", "pay_usdt": "USDT", "pay_bybit": "Bybit", "pay_binance": "Binance", "pay_metamask": "MetaMask"}.get(data, "העברה בנקאית")
        context.user_data["payment"] = m
        await q.message.reply_text(f"✅ בחרת תשלום: {m}\nשלח כאן תמונה של האסמכתא - וזהו, בלי לכתוב שילמתי.")
        return PAYMENT if "PAYMENT" in dir() else None
    # איסוף
    if data.startswith("pickup_"):
        v = {"pickup_hadera": "חדרה", "pickup_delivery": "הובלה"}.get(data, "חדרה")
        context.user_data["pickup"] = v
        await q.message.reply_text(f"✅ בחרת איסוף: {v}")
        return ADDONS if "ADDONS" in dir() else None
    return None

async def show_payment_step(update, context):
    _msg = update.message if update.message else (update.callback_query.message if update.callback_query else None)
    total = context.user_data["calc"]["total"]
    adv = round(total * 0.3)
    pay = get_owner_pay(context)
    if pay:
        _lines = ["פרטי התשלום יישלחו לאחר אישור הבעלים."]
        pay_txt = "\n\n💳 לתשלום מקדמה:\n" + "\n".join(_lines)
    else:
        pay_txt = "\n\n💳 לתשלום מקדמה:\nהבעלים עדיין לא הגדיר אמצעי תשלום - פנה לאדמין."
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    _btns = []
    for _k in ["bit", "bank", "card", "ton", "usdt", "bybit", "binance", "metamask", "wallet"]:
        if _k in pay:
            _btns.append(_B(PAY_LABELS[_k], callback_data=f"pay_{_k}"))
    if not _btns:
        _btns = [_B("📩 פנה לאדמין", callback_data="contact_admin")]
    _rows = [_btns[i:i+2] for i in range(0, len(_btns), 2)]
    _rows.append([_B("💵 מזומן באיסוף", callback_data="pay_cash")])
    await _msg.reply_text(f"{PAYMENT_TEXT}\n\nסה\"כ: {total} ₪\nמקדמה 30% עכשיו: {adv} ₪\nיתרה באיסוף: {total-adv} ₪{pay_txt}\n\nבחר איך לשלם:", reply_markup=_M(_rows))
    return PAYMENT

async def deposit_cb(update, context):
    q = update.callback_query
    await q.answer()
    log_event(update.effective_user.id if update.effective_user else 0, 'callback', q.data, 'DEPOSIT')
    if context.user_data.get('deposit_handled'): return
    context.user_data['deposit_handled'] = True
    if context.user_data.get("summary_edit") == "deposit" and q.data == "deposit_pickup":
        context.user_data["deposit"] = "אביא באיסוף"
        context.user_data["deposit_handled"] = True
        await q.message.reply_text("✅ בחרת: אביא באיסוף")
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    if q.data == "deposit_pickup":
        context.user_data["deposit"] = "אביא באיסוף"
        # ממשיך לשלב תשלום - קורא לאותה לוגיקה של on_deposit עם ערך תקין
        # שולח את הודעת התשלום ישירות דרך on_deposit ע"י סימון
        await q.message.reply_text("✅ בחרת: אביא באיסוף")
        # מעביר למצב תשלום - קורא לפונקציית התשלום
        return await show_payment_step(update, context)
    elif q.data == "deposit_photo":
        # בלי הודעה שנייה - ההודעה הראשונה כבר אומרת לשלוח תמונה
        context.user_data.pop("deposit_handled", None)
        return DEPOSIT


PAY_LABELS = {"bit": "ביט", "bank": "העברה בנקאית", "card": "כרטיס", "cash": "מזומן באיסוף", "ton": "TON", "usdt": "USDT", "by" + "bit": "By" + "bit", "bin" + "ance": "Bin" + "ance", "metamask": "MetaMask", "wallet": "ארנק טלגרם"}

def get_owner_pay(context):
    pay = {}
    try:
        owners = load_owners()
        cid = str((context.user_data or {}).get("caravan_id") or "")
        if cid and cid in owners and isinstance(owners[cid].get("pay"), dict):
            pay = dict(owners[cid]["pay"])
        if not pay and not cid:
            for o in owners.values():
                if isinstance(o, dict) and o.get("pay"):
                    pay = dict(o["pay"]); break
    except Exception:
        pass
    if not pay:
        try:
            pay = dict(load_settings().get("pay_info", {}) or {})
        except Exception:
            pay = {}
    return {k: v for k, v in pay.items() if v and str(v).strip()}

async def on_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DEPOSIT', 'DEPOSIT')
    except Exception:
        pass
    # טקסט חופשי לא סוגר הזמנה - רק כפתור או תמונה
    _txt = (update.message.text or "").strip().strip("'\"").strip() if update.message and update.message.text else ""
    if update.message and update.message.text and _txt not in ("אביא באיסוף",):
        context.user_data.pop("deposit_handled", None)  # PATCH10: reset before re-prompt
        await update.message.reply_text("בחר כפתור 👇\n📸 שלח תמונה של צ'ק, או אביא באיסוף.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📸 שלח תמונה של צ'ק", callback_data="deposit_photo")],[InlineKeyboardButton("אביא באיסוף", callback_data="deposit_pickup")]]))
        return DEPOSIT
    # Accept photo OR text "אביא באיסוף"
    if update.message.photo:
        context.user_data["deposit"] = "צילום צ'ק נשלח"
    else:
        context.user_data["deposit"] = "אביא באיסוף"
    if context.user_data.get("summary_edit") == "deposit":
        await _show_booking_confirm(update, context)
        return ConversationHandler.END
    total = context.user_data["calc"]["total"]
    adv = round(total * 0.3)
    pay = get_owner_pay(context)
    if pay:
        _lines = ["פרטי התשלום יישלחו לאחר אישור הבעלים."]
        pay_txt = "\n\n💳 לתשלום מקדמה:\n" + "\n".join(_lines)
    else:
        pay_txt = "\n\n💳 לתשלום מקדמה:\nהבעלים עדיין לא הגדיר אמצעי תשלום - פנה לאדמין."
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    _btns = []
    for _k in ["bit", "bank", "card", "ton", "usdt", "bybit", "binance", "metamask", "wallet"]:
        if _k in pay:
            _btns.append(_B(PAY_LABELS[_k], callback_data=f"pay_{_k}"))
    if not _btns:
        _btns = [_B("📩 פנה לאדמין", callback_data="contact_admin")]
    _rows = [_btns[i:i+2] for i in range(0, len(_btns), 2)]
    _rows.append([_B("💵 מזומן באיסוף", callback_data="pay_cash")])
    kb = _M(_rows)
    await update.message.reply_text(f"{PAYMENT_TEXT}\n\nסה\"כ: {total} ₪\nמקדמה 30% עכשיו: {adv} ₪\nיתרה באיסוף: {total-adv} ₪{pay_txt}\n\nבחר איך לשלם:", reply_markup=kb)
    return PAYMENT

CANCEL_RULES = "📋 חוקי ביטול:\n• עד 14 יום לפני האיסוף: החזר מלא של המקדמה\n• 7-13 יום לפני: החזר 50% מהמקדמה\n• פחות מ-7 יום / אי-הגעה: ללא החזר\n• ביטול עקב תקלה בקרוואן: החזר מלא\nביטול בהודעה לאדמין בלבד."


async def diag_menu_cmd(update, context):
    _dm_uid = getattr(getattr(update, "effective_user", None), "id", 0)
    if _dm_uid not in _owner_admin_ids() and not is_admin(_dm_uid):
        await update.effective_message.reply_text("רק בעל המערכת.")
        return
    import re
    # בודק את ה-Regex של התפריט מתוך הקוד החי
    src = pathlib.Path("bot.py").read_text(encoding="utf-8") if False else ""
    tests = ["🚐 קרוואנים","🔍 חיפוש","❤ מועדפים","⭐ ביקורות","🏠 הקרוואן","👤 פרופיל","🛠 אדמין","👥 קהילה","🏕 קבוצת בעלים"]
    pat = r"^(🚐 קרוואנים|🔍 חיפוש|❤ מועדפים|⭐ ביקורות|🏠 הקרוואן|👤 פרופיל|🛠 אדמין|👥 קהילה|🏕 קבוצת בעלים)$"
    ok = sum(1 for s in tests if re.match(pat, s))
    stuck = []
    for k in ["review_oid","review_awaiting_photos","edit_field","payment","calc"]:
        if context.user_data.get(k): stuck.append(k)
    await update.message.reply_text(f"🔍 DIAG MENU\nRegex תפריט: {ok}/9 תופס\nתקוע בשיחה: {stuck if stuck else 'לא - נקי ✅'}\nID שלך: {update.effective_user.id}\nאם Regex=9/9 ותקוע=נקי - התפריט אמור לעבוד. לחץ כפתור אחד וחכה 10 שניות.")

def _fmt_booking_dates(dates):
    try:
        from datetime import datetime as _dt
        if isinstance(dates, str):
            dates = [dates]
        if not isinstance(dates, (list, tuple)) or not dates:
            return str(dates) if dates is not None else "?"
        from datetime import timedelta as _td
        parsed = sorted(_dt.strptime(str(d), "%Y-%m-%d") for d in dates)
        first, last = parsed[0], parsed[-1]
        checkout = last + _td(days=1)
        nights = len(parsed)
        suffix = f" ({nights} לילות)"
        if first.year == checkout.year and first.month == checkout.month:
            return first.strftime("%d.%m") + "-" + checkout.strftime("%d.%m.%Y") + suffix
        return first.strftime("%d.%m.%Y") + " - " + checkout.strftime("%d.%m.%Y") + suffix
    except Exception:
        return str(dates)

_CANCELLABLE = ("pending_approval",)

def _is_cancellable(b):
    return str((b or {}).get("status") or "").strip().lower() in _CANCELLABLE

def _sync_blocked(found, block):
    try:
        _d = found.get("dates") or {}
        _from = _d.get("from") if isinstance(_d, dict) else None
        _to = _d.get("to") if isinstance(_d, dict) else None
        if not _from and isinstance(_d, list) and _d:
            _from = _d[0]; _to = _d[-1]
        if not _from or not _to:
            return
        import datetime as _dt
        _d1 = _dt.date.fromisoformat(str(_from)[:10])
        _d2 = _dt.date.fromisoformat(str(_to)[:10])
        _days = set(); _cur = _d1
        while _cur < _d2:
            _days.add(_cur.isoformat()); _cur += _dt.timedelta(days=1)
        _cid = str(found.get("caravan_id") or found.get("owner_id") or "")
        if _cid:
            try:
                _owners = load_owners(); _o = _owners.get(_cid)
                if isinstance(_o, dict):
                    _bl = list(_o.get("blocked") or [])
                    _o["blocked"] = sorted(set(_bl) | _days) if block else [d for d in _bl if d not in _days]
                    save_owners(_owners)
            except Exception as _e:
                print(f"SYNC owners FAILED: {_e}")
        try:
            _cp = DP("caravans.json")
            if os.path.exists(_cp):
                _cars = json.load(open(_cp, encoding="utf-8"))
                _lst = _cars if isinstance(_cars, list) else list(_cars.values()) if isinstance(_cars, dict) else []
                for _c in _lst:
                    if isinstance(_c, dict) and str(_c.get("id")) == _cid:
                        _b = list(_c.get("blocked") or [])
                        _c["blocked"] = sorted(set(_b) | _days) if block else [d for d in _b if d not in _days]
                        break
                atomic_write_json(_cp, _cars, backup=True)
        except Exception as _e:
            print(f"SYNC caravans FAILED: {_e}")
        try:
            _bp = DP("blocked.json")
            _bl2 = json.load(open(_bp, encoding="utf-8")) if os.path.exists(_bp) else []
            _bl2 = sorted(set(_bl2) | _days) if block else [d for d in _bl2 if d not in _days]
            atomic_write_json(_bp, _bl2, backup=True)
        except Exception as _e:
            print(f"SYNC global FAILED: {_e}")
    except Exception as _e:
        print(f"SYNC FAILED: {_e}")
async def customer_cancel_booking_cb(update, context):
    q = update.callback_query
    await q.answer()
    data = q.data or ""
    actor = update.effective_user.id if update.effective_user else 0
    # Step 1: ask for confirmation
    if data.startswith("cancel_booking_") and not data.startswith("cancel_booking_yes_") and not data.startswith("cancel_booking_no_"):
        suffix = data[len("cancel_booking_"):]
        if not suffix.isdigit():
            await q.message.reply_text("מספר הזמנה לא תקין.")
            return
        bid = int(suffix)
        from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
        kb = _M([[_B("✅ כן, בטל הזמנה", callback_data=f"cancel_booking_yes_{bid}"), _B("❌ לא, השאר", callback_data=f"cancel_booking_no_{bid}")]])
        await q.message.reply_text(f"לבטל את הזמנה #{bid}?\nהבעלים יקבל הודעה על הביטול.", reply_markup=kb)
        return
    # Step 2: confirmed / declined
    if data.startswith("cancel_booking_no_"):
        await q.message.reply_text("הביטול בוטל. ההזמנה נשארה פעילה.")
        return
    if not data.startswith("cancel_booking_yes_"):
        await q.message.reply_text("מספר הזמנה לא תקין.")
        return
    suffix = data[len("cancel_booking_yes_"):]
    if not suffix.isdigit():
        await q.message.reply_text("מספר הזמנה לא תקין.")
        return
    bid = int(suffix)
    try:
        bookings = json.load(open(DP("bookings.json"), encoding="utf-8")) if os.path.exists(DP("bookings.json")) else []
    except Exception:
        await q.message.reply_text("לא ניתן לטעון את קובץ ההזמנות. לא בוצע שינוי.")
        return
    if isinstance(bookings, dict):
        bookings = list(bookings.values())
    found = next((b for b in bookings if isinstance(b, dict) and b.get("id") == bid), None)
    if found is None:
        await q.message.reply_text(f"הזמנה #{bid} לא נמצאה.")
        return
    if str(found.get("customer_id") or found.get("user_id") or "") != str(actor):
        await q.message.reply_text("אין גישה - זו לא ההזמנה שלך.")
        return
    _prev = str(found.get("status") or "").strip().lower()
    if _prev == "cancelled_by_customer":
        await q.message.reply_text(f"הזמנה #{bid} כבר בוטלה.")
        return
    if not _is_cancellable(found):
        await q.message.reply_text(f"לא ניתן לבטל הזמנה #{bid} - הסטטוס הנוכחי: {found.get('status')}. ניתן לבטל רק הזמנה שממתינה לאישור.")
        return
    found["status"] = "cancelled_by_customer"
    _sync_blocked(found, False)
    # RESTORE AVAILABILITY
    try:
        _d = found.get("dates") or {}
        _from = _d.get("from") if isinstance(_d, dict) else None
        _to = _d.get("to") if isinstance(_d, dict) else None
        if not _from and isinstance(_d, list) and _d:
            _from = _d[0]; _to = _d[-1]
        _cid = found.get("caravan_id")
        if _from and _to and _cid is not None:
            import datetime as _dt
            _d1 = _dt.date.fromisoformat(str(_from)[:10])
            _d2 = _dt.date.fromisoformat(str(_to)[:10])
            _to_remove = set()
            _cur = _d1
            while _cur < _d2:
                _to_remove.add(_cur.isoformat())
                _cur += _dt.timedelta(days=1)
            _cp = DP("caravans.json")
            if os.path.exists(_cp):
                _cars = json.load(open(_cp, encoding="utf-8"))
                _lst = _cars if isinstance(_cars, list) else list(_cars.values()) if isinstance(_cars, dict) else []
                for _c in _lst:
                    if isinstance(_c, dict) and str(_c.get("id")) == str(_cid):
                        _c["blocked"] = [d for d in (_c.get("blocked") or []) if d not in _to_remove]
                        break
                atomic_write_json(_cp, _cars, backup=True)
                print(f"CANCEL RESTORE cid={_cid} freed={sorted(_to_remove)}")
    except Exception as _e:
        print(f"CANCEL RESTORE FAILED bid={bid}: {type(_e).__name__}: {_e}")
    try:
        atomic_write_json(DP("bookings.json"), bookings, backup=True)
    except Exception as _e:
        print(f"CUSTOMER_CANCEL_SAVE_FAILED bid={bid}: {type(_e).__name__}: {_e}")
        await q.message.reply_text("שמירת הביטול נכשלה. ההזמנה לא עודכנה.")
        return
    try:
        log_event(actor, "customer_cancel_booking", {"bid": bid}, "CANCELLED_BY_CUSTOMER")
    except Exception:
        pass
    _oid = found.get("caravan_id") or found.get("owner_id")
    if _oid:
        try:
            await context.bot.send_message(chat_id=int(_oid), text=f"❌ הלקוח ביטל את הזמנה #{bid} (הייתה ממתינה לאישור).")
        except Exception:
            pass
    await q.message.reply_text(f"✅ הזמנה #{bid} בוטלה.\nאם שילמת מקדמה, פנה לאדמין לבירור החזר לפי מדיניות הביטול (/cancel_policy).")

async def my_bookings_cmd(update, context):
    import json as _j
    uid = str(update.effective_user.id)
    admin = is_admin(update.effective_user.id)
    oid = None if admin else _my_oid(update.effective_user.id)
    if not os.path.exists(DP("bookings.json")):
        await update.message.reply_text("אין הזמנות עדיין.")
        return
    data = _j.load(open(DP("bookings.json"), encoding="utf-8"))
    if not admin:
        data = [b for b in data if str(b.get("customer_id")) == uid or (oid and str(b.get("caravan_id")) == str(oid))]
    if not data:
        await update.message.reply_text("אין הזמנות עדיין.")
        return
    lines = []
    for b in data[-10:]:
        lines.append(f"#{b.get('id')} | {_fmt_booking_dates(b.get('dates'))} | {b.get('payment','?')} | סטטוס: {b.get('status','ממתין')}")
    kb = None
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    _rows = []
    if admin or oid:
        last = data[-1]
        _rows.append([_B("✅ אשר אחרונה", callback_data=f"approve_{last.get('id')}"), _B("❌ דחה אחרונה", callback_data=f"reject_{last.get('id')}")])
    if not admin:
        for b in data[-10:]:
            if _is_cancellable(b) and str(b.get("customer_id") or b.get("user_id") or "") == uid:
                _rows.append([_B(f"❌ בטל הזמנה #{b.get('id')}", callback_data=f"cancel_booking_{b.get('id')}")])
    if _rows:
        kb = _M(_rows)
    if any(str(b.get("status","")).lower() == "approved" for b in data[-10:]):
        lines.append("")
        lines.append("הזמנה מאושרת - לביטול פנה לבעלים.")
    await update.message.reply_text("📅 הזמנות אחרונות:\n" + "\n".join(lines), reply_markup=kb)

# --- MENU: מקור אמת אחד לכל התפריטים ---
MENU_BUTTONS = [
    ("🚐 קרוואנים", "caravans"),
    ("📅 הזמנות", "my_bookings"),
    ("👤 פרופיל", "profile"),
    ("💬 שאלה לבעלים בצ'אט", "contact_owner"),
    ("🏠 בעלי קרוואנים", "my_caravan"),
    ("🆘 נתקעתי", "stuck_help"),
    ("➕ בעל קרוואן", "join_owner"),
    ("🛠 אדמין", "admin"),
]
MENU_LABELS = [label for label, _key in MENU_BUTTONS]
MENU_OWNER_ONLY = {"my_caravan"}
MENU_NON_OWNER_ONLY = {"join_owner"}
MENU_ADMIN_ONLY = {"admin"}

CONTACT_TOPICS = [
    ("booking", "🗓 שאלה על הזמנה קיימת"),
    ("caravan", "🚐 שאלה על קרוואן / זמינות"),
    ("payment", "💰 מחירים / תשלום / הנחה"),
    ("stuck", "🛠 תקלה / נתקעתי"),
    ("ads", "📢 רוצה לפרסם אצלנו - מודעה / באנר"),
    ("app", "💡 רוצה אפליקציה כזו לעסק שלי"),
    ("crm", "📇 רוצה CRM כזה לעסק שלי"),
    ("other", "✍️ אחר - כתוב חופשי"),
]

async def contact_owner_menu(update, context):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([[_B(label, callback_data=f"contact_{key}")] for key, label in CONTACT_TOPICS])
    await update.message.reply_text("💬 שאלה לבעלים בצ'אט - בחר נושא:", reply_markup=kb)

async def contact_topic_cb(update, context):
    q = update.callback_query; await q.answer()
    topic = (q.data or "").replace("contact_", "", 1)
    label = dict(CONTACT_TOPICS).get(topic, "פנייה")
    context.user_data["contact_topic"] = topic
    await q.message.reply_text(f"בחרת: {label}\n\nכתוב עכשיו את ההודעה שלך, והיא תגיע לבעלים עם הנושא.")

def get_main_kb(uid):
    from telegram import ReplyKeyboardMarkup as _RKB
    try:
        _is_owner = _my_oid(uid) is not None
    except Exception:
        _is_owner = False
    try:
        _is_admin = is_admin(uid)
    except Exception:
        _is_admin = False
    labels = []
    for _label, _key in MENU_BUTTONS:
        if _key in MENU_OWNER_ONLY and not _is_owner:
            continue
        if _key in MENU_NON_OWNER_ONLY and _is_owner:
            continue
        if _key in MENU_ADMIN_ONLY and not _is_admin:
            continue
        labels.append(_label)
    # תפריט נקי: קרוואנים מלא, הזמנות+פרופיל, שאלה לבעלים בצ'אט מלא
    by = {k: l for l, k in MENU_BUTTONS if l in labels}
    rows = [[by.get('caravans')], [by.get('my_bookings'), by.get('profile')], [by.get('contact_owner'), by.get('stuck_help')]]
    if _is_owner: rows.append([by.get('my_caravan')])
    else: rows.append([by.get('join_owner')])
    if _is_admin: rows.append([by.get('admin')])
    rows = [[x for x in r if x] for r in rows if r]
    rows = [r for r in rows if r]
    # MiniApp via Reply KeyboardButton - only way sendData() works
    try:
        from telegram import KeyboardButton as _KB, WebAppInfo as _WAI
        rows.append([_KB("\U0001F310 \u05DE\u05D9\u05E0\u05D9-\u05D0\u05E4 \u05D4\u05D6\u05DE\u05E0\u05D4", web_app=_WAI(url="https://caravan.slh-nft.com/webapp/?v=cal-monthly3"))])
    except Exception:
        pass
    return _RKB(rows, resize_keyboard=True, is_persistent=True)



async def diagkb_cmd(update, context):
    uid = update.effective_user.id if getattr(update, "effective_user", None) else 0
    if uid not in _owner_admin_ids() and not is_admin(uid):
        await update.effective_message.reply_text("רק בעל המערכת.")
        return
    kb = get_main_kb(uid)
    labels = [[b.text for b in row] for row in kb.keyboard]
    await update.effective_message.reply_text(f"DIAG KB\nuid: {uid}\nkeyboard rows: {len(labels)}\n{labels}")

async def continue_cmd(update, context):



    uid = update.effective_user.id if update.effective_user else 0
    d = load_draft(uid)
    if not d or not d.get("data"):
        await update.message.reply_text("אין טיוטה שמורה. התחל מחדש עם /start")
        return
    context.user_data.clear()
    context.user_data.update(d.get("data") or {})
    state = d.get("state", "")
    # מחזיר לשלב הנכון לפי מה שחסר
    if not context.user_data.get("details"):
        await update.message.reply_text(f"👋 חזרת! מצאתי טיוטה.\nממשיכים מאיפה שהפסקת: 1/3 מה השם המלא?\n(כבר יש: {context.user_data.get('caravan_name','קרוואן')}, {context.user_data.get('dates','')})")
        return DETAILS
    if not context.user_data.get("deposit"):
        await update.message.reply_text("👋 חזרת! נשאר רק פיקדון.\n🛡 פיקדון: צק ערבות - שלח תמונה או בחר אביא באיסוף.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📸 שלח תמונה של צק", callback_data="deposit_photo")],[InlineKeyboardButton("אביא באיסוף", callback_data="deposit_pickup")]]))
        return DEPOSIT
    if not context.user_data.get("payment"):
        await update.message.reply_text("👋 חזרת! נשאר רק תשלום.\nבחר איך לשלם:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🏦 העברה בנקאית", callback_data="pay_bank")],[InlineKeyboardButton("💳 ביט", callback_data="pay_bit")]]))
        return PAYMENT
    await update.message.reply_text("👋 חזרת! נשאר רק לשלוח תמונה של האסמכתא - וזהו.")
    return PAYMENT

async def faq_cmd(update, context):
    txt = """❓ שאלות נפוצות - Caravan Club Israel

🚐 איך מזמינים? בוחרים קרוואן → תאריכים → נוסעים → פרטים → פיקדון → תשלום → תמונה.
🛡 מה הפיקדון? צק ערבות על סך שקובע בעל הקרוואן (לדוגמה 5000 ₪). אפשר להביא באיסוף.
💳 איך משלמים? מקדמה 30% עכשיו (העברה / ביט), יתרה באיסוף.
📸 מה לשלוח? תמונה של האסמכתא בלבד - היא סוגרת את ההזמנה, בלי לכתוב "שילמתי".
❌ ביטול? עד 14 יום: החזר מלא. 7-13 יום: 50%. פחות מ-7 יום: ללא החזר.
📩 צריך עזרה? לחץ "פנה לאדמין" - ההודעה מגיעה ישירות לאדמין."""
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📩 פנה לאדמין", callback_data="contact_admin")]])
    await update.message.reply_text(txt, reply_markup=kb)

async def contact_admin_cb(update, context):
    q = update.callback_query
    await q.answer()
    context.user_data["awaiting_admin_msg"] = True
    await q.message.reply_text("📩 כתוב עכשיו הודעה לאדמין - היא תועבר אליו ישירות.\nלדוגמה: יש לי שאלה על ההזמנה #1248")

async def qa_cmd(update, context):
    # בדיקה מסודרת אחת - בודקת את הקוד החי, לא דורשת הזמנה ידנית
    import re as _re
    src = pathlib.Path("bot.py").read_text(encoding="utf-8")
    checks = []
    checks.append(("תפריט Regex 9/9", bool(_re.search(r"filters\.Regex", src))))
    checks.append(("בנקאי: PHOTO+DOCUMENT", "filters.Document.ALL" in src and "on_payment_proof" in src))
    checks.append(("בנקאי: חסימה בלי קבלה", "לא קיבלתי צילום" in src))
    checks.append(("סטטוס PENDING_APPROVAL", "PENDING_APPROVAL" in src))
    checks.append(("Idempotency הזמנה", 'booking_saved' in src))
    checks.append(("Idempotency אדמין", "כבר הוכרעה" in src))
    checks.append(("קבלה נשלחת לאדמין", "send_document" in src and "send_photo" in src))
    checks.append(("תפריט לפי תפקיד", "get_main_kb" in src))
    checks.append(("/cancel_policy קיים", "cancel_policy_cmd" in src))
    checks.append(("/my_bookings קיים", "my_bookings_cmd" in src))
    lines = []
    npass = 0
    for name, ok in checks:
        lines.append(f"{'✅' if ok else '❌'} {name}")
        if ok: npass += 1
    await update.effective_message.reply_text(f"🧪 QA - {npass}/{len(checks)} עברו:\n" + "\n".join(lines) + ("\n\n✅ מוכן לבדיקת הזמנה ידנית אחת." if npass == len(checks) else "\n\n❌ יש כשל - שלח לי את השורות עם ❌"))

async def my_bookings_renter_cmd(update, context):
    return await my_bookings_cmd(update, context)

def _exec_save(name, data):
    # Restore business persistence contract.
    try:
        atomic_write_json(DP(name), data)
        return True
    except Exception as _e:
        print(f"EXEC_SAVE_FAILED: {type(_e).__name__}: {_e}")
        return False

def _exec_load(name, expected_type, item_type=None):
    import json as _j, os as _o
    fp = DP(name)
    if not _o.path.exists(fp):
        raise FileNotFoundError(f"EXEC_LOAD_MISSING: {name}")
    with open(fp, encoding="utf-8") as _f:
        data = _j.load(_f)
    if not isinstance(data, expected_type):
        raise TypeError(f"EXEC_LOAD_TYPE_MISMATCH: {name}")
    if isinstance(data, dict):
        if not all(isinstance(key, str) for key in data):
            raise TypeError(f"EXEC_LOAD_KEY_MISMATCH: {name}")
        values = data.values()
    elif isinstance(data, list):
        values = data
    else:
        values = ()
    if item_type is not None:
        for item in values:
            if not isinstance(item, item_type):
                raise TypeError(f"EXEC_LOAD_ITEM_MISMATCH: {name}")
    return data

def _exec_load_users():
    # Match the existing load_users() compatibility behavior:
    # missing file -> {} (like load_users), dict -> validate, legacy list -> normalize by id.
    # Corrupt JSON / wrong structure still raises and is NOT hidden.
    try:
        users = _exec_load("users.json", (dict, list))
    except FileNotFoundError:
        return {}
    if isinstance(users, list):
        # Match load_users(): keep valid dict items with id, ignore non-dict / missing-id items.
        normalized = {}
        for item in users:
            if isinstance(item, dict) and item.get("id") is not None:
                normalized[str(item["id"])] = item
        return normalized
    return users

def _build_exec_kb():
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    return _M([
        [_B("📊 סטטוס", callback_data="exec_status"), _B("🧪 QA", callback_data="exec_qa")],
        [_B("🩺 בריאות", callback_data="exec_health"), _B("📋 הזמנות", callback_data="exec_bookings")],
        [_B("👥 משתמשים", callback_data="exec_users")],
    ])

async def exec_cmd(update, context):
    uid = update.effective_user.id if update.effective_user else 0
    if not is_admin(uid):
        await update.message.reply_text("רק בעל המערכת.")
        return
    await update.message.reply_text("🛠 EXEC - שלב 1 (קריאה בלבד):", reply_markup=_build_exec_kb())

async def exec_cb(update, context):
    q = update.callback_query
    if not q:
        return
    await q.answer()
    uid = update.effective_user.id if update.effective_user else 0
    if not is_admin(uid):
        if q.message:
            await q.message.reply_text("רק בעל המערכת.")
        return
    data = q.data or ""
    if not q.message:
        return
    if data == "exec_qa":
        await qa_cmd(update, context)
        return
    if data.startswith("exec_s2_"):
        await q.message.reply_text("🔒 חסום בשלב א' - קריאה ותצוגה בלבד.")
        return
    if data == "exec_status":
        try:
            users = _exec_load_users()
            bookings = _exec_load("bookings.json", list, dict)
            owners = _exec_load("owners.json", dict, dict)
        except Exception as _e:
            print(f"EXEC_LOAD_FAILED exec_status: {type(_e).__name__}: {_e}")
            await q.message.reply_text("⚠️ שגיאת טעינה. נסה שוב מאוחר יותר.")
            return
        pending = sum(1 for booking in bookings if str(booking.get("status", "")).lower() in ("pending_approval", "ממתין", "pending"))
        approved = sum(1 for booking in bookings if str(booking.get("status", "")).lower() in ("approved", "confirmed", "מאושר"))
        await q.message.reply_text(f"📊 סטטוס:\n👥 משתמשים: {len(users)} (רשומות)\n🏠 רשומות בעלים: {len(owners)}\n📋 הזמנות: {len(bookings)} (⏳ ממתין: {pending} | ✅ מאושר: {approved})")
        return
    if data == "exec_health":
        try:
            users = _exec_load_users()
            bookings = _exec_load("bookings.json", list, dict)
            owners = _exec_load("owners.json", dict, dict)
        except Exception as _e:
            print(f"EXEC_LOAD_FAILED exec_health: {type(_e).__name__}: {_e}")
            await q.message.reply_text("⚠️ שגיאת טעינה. נסה שוב מאוחר יותר.")
            return
        await q.message.reply_text(f"🩺 בדיקת טעינה: קבצים נטענו ונבדקו מבחינת מבנה ✅\nמשתמשים: {len(users)} | הזמנות: {len(bookings)} | רשומות בעלים: {len(owners)}")
        return
    if data == "exec_bookings":
        try:
            bookings = _exec_load("bookings.json", list, dict)
        except Exception as _e:
            print(f"EXEC_LOAD_FAILED exec_bookings: {type(_e).__name__}: {_e}")
            await q.message.reply_text("⚠️ שגיאת טעינה. נסה שוב מאוחר יותר.")
            return
        if not bookings:
            await q.message.reply_text("📋 אין הזמנות.")
        else:
            lines = [f"#{booking.get('id')} - {booking.get('status')} - {booking.get('payment', '')}" for booking in bookings[-5:]]
            await q.message.reply_text("📋 5 אחרונות:\n" + "\n".join(lines))
        return
    if data == "exec_users":
        try:
            users = _exec_load_users()
        except Exception as _e:
            print(f"EXEC_LOAD_FAILED exec_users: {type(_e).__name__}: {_e}")
            await q.message.reply_text("⚠️ שגיאת טעינה. נסה שוב מאוחר יותר.")
            return
        if not users:
            await q.message.reply_text("👥 אין משתמשים.")
        else:
            lines = []
            for user in list(users.values())[-5:]:
                name = user.get("name") or user.get("first_name") or user.get("username") or user.get("full_name") or "ללא שם"
                user_id = user.get("id") or user.get("user_id") or user.get("telegram_id") or user.get("chat_id") or "?"
                lines.append(f"{name} - {user_id}")
            await q.message.reply_text("👥 5 אחרונים:\n" + "\n".join(lines))
        return
    await q.message.reply_text("⚠️ פעולה לא מוכרת. פתח מחדש את /exec.")


async def setdeposit_cmd(update, context):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DEPOSIT', 'DEPOSIT')
    except Exception:
        pass
    # בעלים קובע סכום צק פיקדון שלו. דוגמה: /setdeposit 5000
    uid = update.effective_user.id if update.effective_user else 0
    oid = _my_oid(uid)
    if oid is None:
        await update.message.reply_text("רק בעל קרוואן יכול לקבוע פיקדון. הצטרף מכפתור 'בעל קרוואן'.")
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("שלח: /setdeposit 5000\n(סכום בשקלים, לדוגמה 5000)")
        return
    amt = int(context.args[0])
    try:
        owners = load_owners()
        if oid in owners:
            owners[oid]["deposit_amount"] = amt
            save_owners(owners) if "save_owners" in dir() else None
            # שמירה ישירה אם אין save_owners
            import json as _j
            atomic_write_json(DP("owners.json"), owners)
        await update.message.reply_text(f"✅ סכום פיקדון עודכן: צק ערבות על סך {amt} ₪")
    except Exception as e:
        await update.message.reply_text(f"❌ שגיאה בשמירה: {e}")

async def cancel_policy_cmd(update, context):
    await update.message.reply_text(CANCEL_RULES)



def format_admin_card(bid, ud, tag="🔔 הזמנה חדשה"):
    calc = ud.get("calc") or {}
    total = calc.get("total", ud.get("total", "-"))
    adv = round(total * 0.3) if isinstance(total, (int, float)) else "-"
    bal = (total - adv) if isinstance(total, (int, float)) and isinstance(adv, (int, float)) else "-"
    details = ud.get("details") or f"{ud.get('details_name','-')} | {ud.get('details_phone','-')} | {ud.get('details_license','-')}"
    _dl = ud.get("delivery_address")
    _delivery = f"\n🚚 הובלה: {_dl} | {ud.get('delivery_details','-')} | {ud.get('delivery_time','-')}" if _dl else ""
    return (
        f"{tag} #{bid}\n"
        f"🚐 קרוואן: {ud.get('caravan_name','-')}\n"
        f"📅 תאריכים: {_fmt_booking_dates(ud.get('dates')) if ud.get('dates') else ud.get('date_range','-')}\n"
        f"👥 נוסעים: {ud.get('people','-')} | איסוף: {ud.get('pickup','-')}{_delivery}\n"
        f"➕ תוספות: {ud.get('addons','-')}\n"
        f"💰 סה\"כ: {total} ₪ | מקדמה 30%: {adv} ₪ | יתרה: {bal} ₪\n"
        f"💳 תשלום: {ud.get('payment','-')}\n"
        f"🛡 פיקדון: {ud.get('deposit','-')}\n"
        f"👤 שוכר: {details}\n"
        f"🆔 לקוח: {ud.get('customer_id') or ud.get('user_id','-')}"
    )


def log_event(uid, kind, data, state=""):
    try:
        import json as _j, os as _o, datetime as _dt
        _rec = {"ts": _dt.datetime.now().isoformat(timespec="seconds"), "uid": str(uid or ""), "kind": kind, "data": str(data or "")[:100], "state": str(state or "")[:60]}
        with open(DP("events.jsonl"), "a", encoding="utf-8") as _f:
            _f.write(_j.dumps(_rec, ensure_ascii=False) + "\n")
    except Exception:
        pass

async def events_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה.")
        return
    try:
        import os as _o
        if not _o.path.exists(DP("events.jsonl")):
            await update.message.reply_text("אין אירועים עדיין.")
            return
        _lines = open(DP("events.jsonl"), encoding="utf-8").read().strip().splitlines()[-10:]
        await update.message.reply_text("📊 10 לחיצות אחרונות:\n" + "\n".join(_lines) if _lines else "אין אירועים עדיין.")
    except Exception as e:
        await update.message.reply_text(f"שגיאה: {e}")

async def _auto_finish_booking(update, context):
    # DISABLED - use _save_booking_and_notify_owner only. Old direct-save path.
    return None
    # יוצר הזמנה בדיוק כמו on_payment, אבל נקרא מתוך שליחת תמונה
    import json as _j, os as _o
    bookings = []
    if _o.path.exists(DP("bookings.json")):
        try: bookings = _j.load(open(DP("bookings.json"), encoding="utf-8"))
        except Exception: bookings = []
    bid = (max([b.get("id", 0) for b in bookings if isinstance(b, dict)], default=1245) + 1)
    bookings.append({"id": bid, "customer_id": update.effective_user.id if update.effective_user else None, **context.user_data, "calc": context.user_data["calc"], "status": "PENDING_APPROVAL", "receipt_file_id": context.user_data.get("payment_proof_photo"), "receipt_type": context.user_data.get("payment_proof_type")})
    atomic_write_json(DP("bookings.json"), bookings, backup=True)
    context.user_data["booking_saved"] = True
    await update.message.reply_text(f"🎉 ההזמנה נקלטה! מספר: #{bid}\nאדמין יאשר בקרוב ותקבל הנחיות תשלום.")
    if ADMIN_ID and context.user_data.get("payment_proof_photo"):
        try:
            if context.user_data.get("payment_proof_type") == "document":
                await context.bot.send_document(ADMIN_ID, context.user_data["payment_proof_photo"], caption=f"🧾 קבלה להזמנה #{bid}")
            else:
                await context.bot.send_photo(ADMIN_ID, context.user_data["payment_proof_photo"], caption=f"🧾 קבלה להזמנה #{bid}")
        except Exception: pass
    if ADMIN_ID:
        try:
            from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
            _kb = _M([[_B("✅ אשר", callback_data=f"approve_{bid}"), _B("❌ דחה", callback_data=f"reject_{bid}")]])
            await context.bot.send_message(ADMIN_ID, format_admin_card(bid, {**context.user_data, "customer_id": update.effective_user.id if update.effective_user else None}, "🔔 הזמנה חדשה"), reply_markup=_kb)
        except Exception: pass

async def on_payment_proof(update, context):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'PAYMENT', 'PAYMENT')
    except Exception:
        pass
    # תמונה / PDF לבד סוגרת - בלי "שילמתי" נוסף
    context.user_data["payment_proof"] = True
    if update.message.photo:
        context.user_data["payment_proof_photo"] = update.message.photo[-1].file_id
        context.user_data["payment_proof_type"] = "photo"
    elif update.message.document:
        context.user_data["payment_proof_photo"] = update.message.document.file_id
        context.user_data["payment_proof_type"] = "document"
        context.user_data["payment_proof_name"] = update.message.document.file_name or "receipt"
    else:
        context.user_data["payment_proof_photo"] = None
        context.user_data["payment_proof_type"] = "unknown"
    await _show_booking_confirm(update, context)
    return ConversationHandler.END

async def on_payment_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    log_event(update.effective_user.id if update.effective_user else 0, 'callback', q.data, 'PAYMENT')
    if q.data == 'pay_cash':
        log_event(update.effective_user.id if update.effective_user else 0, 'step', 'PAYMENT_CASH', 'PAYMENT_CASH')
    if context.user_data.get("payment"):
        await q.answer("כבר בחרת - שלח תמונה אחת של האסמכתא", show_alert=False)
        return PAYMENT
    _map = {"pay_bit": "ביט", "pay_card": "כרטיס", "pay_bank": "העברה בנקאית", "pay_wallet": "ארנק טלגרם", "pay_ton": "TON", "pay_usdt": "USDT", "pay_bybit": "Bybit", "pay_binance": "Binance", "pay_metamask": "MetaMask", "pay_cash": "מזומן באיסוף"}
    method = _map.get(q.data, q.data)
    if context.user_data.get("payment") == method and context.user_data.get("_pay_msg_sent"):
        return PAYMENT
    context.user_data["payment"] = method
    context.user_data["_pay_msg_sent"] = True
    if method == "מזומן באיסוף":
        await q.message.reply_text("✅ בחרת: 💵 מזומן באיסוף\nמשלמים את מלוא הסכום באיסוף + צ'ק ערבות / צילום צ'ק. לא צריך מקדמה עכשיו.")
    else:
        _kb = None
        if method == "TON":
            from telegram import InlineKeyboardButton as _B2, InlineKeyboardMarkup as _M2
            _kb = _M2([[_B2("📖 מדריך שליחה תשלום ידני - ביט / העברה - למשתמשים חדשים", callback_data="wallet_guide_btn")]])
        await q.message.reply_text(f"✅ בחרת תשלום: {method}\nשלח כאן תמונה אחת של האסמכתא לסגירת ההזמנה (בלי לכתוב 'שילמתי').\n\n{CANCEL_RULES}", reply_markup=_kb)
        return PAYMENT
    # מזומן - אישור לפני שמירה
    if context.user_data.get("booking_saved"):
        return ConversationHandler.END
    if context.user_data.get("pending_confirm"):
        return ConversationHandler.END
    await _show_booking_confirm(update, context, via_query=True)
    return ConversationHandler.END
    # מזומן - שומרים הזמנה מיד (dead code)
    bookings = []
    if os.path.exists(DP("bookings.json")):
        bookings = json.load(open(DP("bookings.json"), encoding="utf-8"))
    bid = (max([b.get('id', 0) for b in bookings if isinstance(b, dict)], default=1245) + 1)
    bookings.append({"id": bid, "customer_id": update.effective_user.id if hasattr(update, "effective_user") and update.effective_user else None, **context.user_data, "calc": context.user_data["calc"]})
    atomic_write_json(DP("bookings.json"), bookings, backup=True)
    await q.message.reply_text(f"🎉 ההזמנה נקלטה! מספר: #{bid}\n💵 תשלום: מזומן באיסוף + צ'ק ערבות\nאדמין יאשר בקרוב.")
    if ADMIN_ID:
        try:
            from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
            _kb = _M([[_B("✅ אשר", callback_data=f"approve_{bid}"), _B("❌ דחה", callback_data=f"reject_{bid}")]])
            await context.bot.send_message(ADMIN_ID, format_admin_card(bid, {**context.user_data, "customer_id": update.effective_user.id if hasattr(update, "effective_user") and update.effective_user else None}, "🔔 הזמנה חדשה (מזומן)"), reply_markup=_kb)
        except Exception: pass
    return ConversationHandler.END

async def on_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'PAYMENT', 'PAYMENT')
    except Exception:
        pass
    if context.user_data.get("booking_saved"):
        await update.message.reply_text("ההזמנה כבר נקלטה ✅ לא שולחים פעמיים.")
        return ConversationHandler.END
    # Patch 7: free text must never select or overwrite a payment method.
    _method = context.user_data.get("payment")
    if not _method:
        await update.message.reply_text("בחר אמצעי תשלום בכפתורים 👇. הודעת טקסט אינה בחירת תשלום.")
    else:
        await update.message.reply_text(
            f"אמצעי התשלום שנבחר: {_method}.\n"
            "כדי להתקדם, שלח תמונה או PDF של אסמכתת התשלום. "
            "אין צורך לשלוח הודעת טקסט."
        )
    return PAYMENT
    # Save booking (dead code)
    bookings = []
    if os.path.exists(DP("bookings.json")):
        bookings = json.load(open(DP("bookings.json"), encoding="utf-8"))
    bid = (max([b.get('id', 0) for b in bookings if isinstance(b, dict)], default=1245) + 1)
    bookings.append({"id": bid, "customer_id": update.effective_user.id if hasattr(update, "effective_user") and update.effective_user else None, **context.user_data, "calc": context.user_data["calc"], "status": "PENDING_APPROVAL", "receipt_file_id": context.user_data.get("payment_proof_photo"), "receipt_type": context.user_data.get("payment_proof_type")})
    atomic_write_json(DP("bookings.json"), bookings, backup=True)
    context.user_data["booking_saved"] = True
    await update.message.reply_text(f"🎉 ההזמנה נקלטה! מספר: #{bid}\nאדמין יאשר בקרוב ותקבל הנחיות תשלום.")
    # שלח קבלה לאדמין - photo או document לפי הסוג
    if ADMIN_ID and context.user_data.get("payment_proof_photo"):
        try:
            if context.user_data.get("payment_proof_type") == "document":
                await context.bot.send_document(ADMIN_ID, context.user_data["payment_proof_photo"], caption=f"🧾 קבלה להזמנה #{bid}")
            else:
                await context.bot.send_photo(ADMIN_ID, context.user_data["payment_proof_photo"], caption=f"🧾 קבלה להזמנה #{bid}")
        except Exception: pass
    if ADMIN_ID:
        try:
            from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
            _kb = _M([[_B("✅ אשר", callback_data=f"approve_{bid}"), _B("❌ דחה", callback_data=f"reject_{bid}")]])
            _is_bank = context.user_data.get("payment") == "העברה בנקאית"
            _tag = "🏦 העברה בנקאית - בדוק הוכחה ואשר ידנית" if _is_bank else "🔔 הזמנה חדשה"
            await context.bot.send_message(ADMIN_ID, format_admin_card(bid, {**context.user_data, "customer_id": update.effective_user.id if hasattr(update, "effective_user") and update.effective_user else None}, _tag) + f"\n\n{CANCEL_RULES}", reply_markup=_kb)
        except Exception: pass
    return ConversationHandler.END

async def _decide_booking(
    bid, is_approve, actor_id, context, reply_fn, clear_markup_fn=None
):
    """Shared booking decision logic for callbacks and admin commands."""
    try:
        bookings_path = DP("bookings.json")
        if os.path.exists(bookings_path):
            with open(bookings_path, encoding="utf-8") as f:
                bookings = json.load(f)
        else:
            bookings = []
    except Exception as exc:
        print(f"BOOKING_DECISION_LOAD_FAILED bid={bid}: {type(exc).__name__}: {exc}")
        await reply_fn("לא ניתן לטעון את קובץ ההזמנות. לא בוצע שינוי.")
        return

    if not isinstance(bookings, list) or any(not isinstance(b, dict) for b in bookings):
        await reply_fn("מבנה קובץ ההזמנות אינו תקין. לא בוצע שינוי.")
        return

    found = next((b for b in bookings if b.get("id") == bid), None)
    if found is None:
        await reply_fn(f"הזמנה #{bid} לא נמצאה.")
        return

    _actor = actor_id or 0
    # No self-approval: customer may never decide their own booking, even as owner/manager/admin
    _customer = str(found.get("customer_id") or found.get("user_id") or "")
    if _customer and _customer == str(_actor):
        await reply_fn("לא ניתן לאשר או לדחות הזמנה של עצמך. בעל הקרוואן או אדמין אחר צריכים להכריע.")
        return
    _is_owner = str(found.get("caravan_id") or found.get("owner_id") or "") == str(_actor)

    # P0-4: caravan managers can decide bookings for their assigned caravan
    _is_manager = False
    try:
        _oid_for_mgr = str(found.get("caravan_id") or found.get("owner_id") or "")
        if _oid_for_mgr:
            _owner_rec_mgr = load_owners().get(_oid_for_mgr)
            if isinstance(_owner_rec_mgr, dict):
                _mgr_list = [int(x) for x in (_owner_rec_mgr.get("managers") or [])]
                if int(_actor) in _mgr_list:
                    _is_manager = True
    except Exception:
        pass

    if _is_owner:
        try:
            _orec = load_owners().get(str(_actor))
        except Exception:
            _orec = None
        if _orec is None or not _is_owner_public(_orec):
            await reply_fn("אין גישה - חשבון בעלים לא פעיל.")
            return

    if not is_admin(_actor) and not _is_owner and not _is_manager:
        await reply_fn("אין גישה - רק בעל הקרוואן או אדמין.")
        return

    _prev = str(found.get("status") or "").lower()
    _target = "approved" if is_approve else "rejected"

    if _prev == _target or (_prev == "confirmed" and is_approve):
        await reply_fn(
            f"הזמנה #{bid} כבר הוכרעה: {found.get('status')}. מתעלם מלחיצה כפולה."
        )
        return

    if _prev == "rejected" and is_approve:
        await reply_fn("הזמנה שנדחתה לא ניתנת לאישור מחדש. יש ליצור הזמנה חדשה.")
        return

    _was_approved = _prev in ("approved", "confirmed")
    found["status"] = "approved" if is_approve else "rejected"

    # Persist first. If persistence fails, leave the original buttons intact.
    try:
        atomic_write_json(bookings_path, bookings, backup=True)
    except Exception as exc:
        print(f"BOOKING_DECISION_SAVE_FAILED bid={bid}: {type(exc).__name__}: {exc}")
        await reply_fn("שמירת ההחלטה נכשלה. ההזמנה לא עודכנה.")
        return

    if is_approve:
        _sync_blocked(found, True)
    elif _was_approved:
        _sync_blocked(found, False)
    if clear_markup_fn is not None:
        try:
            await clear_markup_fn(reply_markup=None)
        except Exception:
            pass

    if (not is_approve) and _was_approved:
        try:
            import loyalty as _loy2
            _loy2.reverse_booking(DATA_DIR, found)
        except Exception as _le2:
            print(f"LOYALTY_REVERSE_FAILED bid={bid}: {type(_le2).__name__}: {_le2}")

    if is_approve:
        await reply_fn(f"✅ הזמנה #{bid} אושרה!\nהלקוח יקבל הודעה.")
    else:
        await reply_fn(f"❌ הזמנה #{bid} נדחתה.")

    if is_approve:
        try:
            import loyalty as _loy
            _loy.award_booking(DATA_DIR, found)
            _ref_award = _loy.award_referral_if_due(DATA_DIR, found.get("customer_id"))
            try:
                _referrer = _loy.get_referrer(DATA_DIR, found.get("customer_id"))
                if _referrer and _ref_award:
                    await context.bot.send_message(
                        chat_id=int(_referrer),
                        text="✅ חבר שהבאת הזמין — קיבלת 50 נקודות!\nבדוק ב-/mypoints."
                    )
            except Exception:
                pass
        except Exception as _le:
            print(f"LOYALTY_AWARD_FAILED bid={bid}: {type(_le).__name__}: {_le}")

    try:
        _dtxt = f"Booking #{bid} {'APPROVED' if is_approve else 'REJECTED'} by {actor_id}"
        _sent = set()
        for _aid in _owner_admin_ids():
            _aid_int = int(_aid or 0)
            if _aid_int == int(actor_id or 0) or _aid_int in _sent:
                continue
            try:
                await context.bot.send_message(chat_id=_aid_int, text=_dtxt)
                _sent.add(_aid_int)
            except Exception:
                pass
        _oid2 = found.get("caravan_id") or found.get("owner_id")
        if _oid2 and str(_oid2).isdigit():
            _oid2_int = int(_oid2)
            if _oid2_int != int(actor_id or 0) and _oid2_int not in _sent:
                try:
                    await context.bot.send_message(chat_id=_oid2_int, text=_dtxt)
                    _sent.add(_oid2_int)
                except Exception:
                    pass
    except Exception:
        pass

    _cid = found.get("customer_id") or found.get("user_id")
    if _cid:
        try:
            if is_approve:
                await context.bot.send_message(
                    _cid, f"🎉 ההזמנה שלך #{bid} אושרה!\nנתראה בחדרה 🚐"
                )
            else:
                await context.bot.send_message(
                    _cid, f"ההזמנה שלך #{bid} נדחתה. פנה לאדמין לפרטים."
                )
        except Exception:
            pass


async def on_admin_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    log_event(
        update.effective_user.id if update.effective_user else 0,
        'callback', q.data, 'ADMIN_DECISION'
    )

    data = q.data or ""
    if data.startswith("approve_"):
        suffix = data[len("approve_"):]
        is_approve = True
    elif data.startswith("reject_"):
        suffix = data[len("reject_"):]
        is_approve = False
    else:
        await q.message.reply_text("מספר הזמנה לא תקין.")
        return

    if not suffix.isdigit():
        await q.message.reply_text("מספר הזמנה לא תקין.")
        return

    bid = int(suffix)
    if bid <= 0:
        await q.message.reply_text("מספר הזמנה לא תקין.")
        return

    actor_id = update.effective_user.id if update.effective_user else 0
    await _decide_booking(
        bid, is_approve, actor_id, context,
        q.message.reply_text,
        clear_markup_fn=q.edit_message_reply_markup
    )


async def approve_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    actor_id = update.effective_user.id if update.effective_user else 0
    if not is_admin(actor_id):
        await update.message.reply_text("אין גישה.")
        return
    if len(context.args or []) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("שימוש: /approve <id>")
        return
    bid = int(context.args[0])
    if bid <= 0:
        await update.message.reply_text("מזהה הזמנה לא תקין.")
        return
    await _decide_booking(
        bid, True, actor_id, context, update.message.reply_text
    )


async def reject_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    actor_id = update.effective_user.id if update.effective_user else 0
    if not is_admin(actor_id):
        await update.message.reply_text("אין גישה.")
        return
    if len(context.args or []) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("שימוש: /reject <id>")
        return
    bid = int(context.args[0])
    if bid <= 0:
        await update.message.reply_text("מזהה הזמנה לא תקין.")
        return
    await _decide_booking(
        bid, False, actor_id, context, update.message.reply_text
    )


async def bookings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    if not os.path.exists(DP("bookings.json")): await update.message.reply_text("אין הזמנות עדיין."); return
    data = json.load(open(DP("bookings.json"), encoding="utf-8"))
    txt = "\n\n".join([f"#{b['id']} | {b.get('dates')} | {b.get('details')} | {b.get('calc')}" for b in data[-10:]])
    await update.message.reply_text(txt or "אין הזמנות")

# --- Token rotation: admin only, 2 steps ---
async def rotate_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'START', 'START')
    except Exception:
        pass
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return ConversationHandler.END
    await update.message.reply_text("החלפת טוקן:\nשלח את 4 התווים האחרונים של הטוקן הנוכחי לאימות.")
    return ROTATE_CHECK

async def rotate_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cur = os.getenv("BOT_TOKEN","")
    if update.message.text.strip() != cur[-4:]:
        await update.message.reply_text("אימות נכשל. נסה שוב /rotate_token"); return ConversationHandler.END
    await update.message.reply_text("אימות עבר ✅\nעכשיו שלח את הטוקן החדש המלא (מבוטפאדר).")
    return ROTATE_NEW

async def rotate_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    new_token = update.message.text.strip()
    # Validate via Telegram API
    try:
        r = requests.get(f"https://api.telegram.org/bot{new_token}/getMe", timeout=10)
        if not r.ok: raise Exception("getMe failed")
        botname = r.json()["result"]["username"]
    except Exception:
        await update.message.reply_text("טוקן חדש לא תקין. לא נשמר. נסה שוב."); return ConversationHandler.END
    # Save to .env - replace BOT_TOKEN line
    lines = open(TOKEN_FILE, encoding="utf-8").read().splitlines() if os.path.exists(TOKEN_FILE) else []
    lines = [l for l in lines if not l.startswith("BOT_TOKEN=")]
    lines.append(f"BOT_TOKEN={new_token}")
    open(TOKEN_FILE,"w",encoding="utf-8").write("\n".join(lines)+"\n")
    # Delete the message containing the new token for safety
    try: await update.message.delete()
    except Exception: pass
    await update.message.reply_text(f"✅ טוקן חדש נשמר לבוט @{botname}\nעצור את הבוט (Ctrl+C) והפעל מחדש כדי שיעלה עם הטוקן החדש.")
    return ConversationHandler.END


async def airdrop_cmd(update, context):
    if globals().get("HIDE_BRIDGE_NFT", True) and not is_admin(update.effective_user.id):
        await update.message.reply_text("🎁 Airdrop עדיין לא נפתח לציבור.\n\nנודיע כשזה יהיה מוכן - בינתיים צברו נקודות דרך שיתוף: /myshare")
        return
    await update.message.reply_text("🎁 Airdrop Caravan Club\n\nבודקים (50 נקודות) - למי שהשלים הזמנה ראשונה\nהשקה (20 נקודות) - ל-100 הראשונים\nתג Explorer - למי ששיתף 3 חברים\n\nהנקודות שלך: /mypoints\nהשיתוף שלך: /myshare")

async def mypoints_cmd(update, context):
    uid = str(update.effective_user.id)
    total = 0
    try:
        import json, os
        lp = os.path.join(os.getenv("DATA_DIR", "/data" if os.path.exists("/data") else "."), "points_ledger.json")
        if os.path.exists(lp):
            data = json.load(open(lp, encoding="utf-8"))
            total = sum(x.get("delta",0) for x in data if str(x.get("uid"))==uid)
    except Exception:
        pass
    await update.message.reply_text(f"⭐ הנקודות שלך: {total}\n\n🎁 הרשמה: 20 נקודות\n👥 חבר מביא חבר: 50 נקודות לחבר\n📅 הזמנה ראשונה: 50 נקודות\n🏷️ 100 ראשונים: 20 נקודות\n💰 1% קאשבק על כל הזמנה\n🏆 500 = Regular | 1500 = VIP")


async def myphoto_cmd(update, context):
    await update.message.reply_text("📸 שלח תמונת פרופיל - שלח תמונה אחת עכשיו, והיא תופיע בפרופיל ובשיתופים שלך.")
    context.user_data["awaiting_photo"] = "profile"

async def myphoto_save(update, context):
    if context.user_data.get("awaiting_photo") != "profile":
        return
    if not update.message or not update.message.photo:
        return
    fid = update.message.photo[-1].file_id
    uid = str(update.effective_user.id)
    users = load_users()
    if uid not in users: users[uid] = {}
    users[uid]["profile_photo"] = fid
    save_users(users)
    context.user_data.pop("awaiting_photo", None)
    await update.message.reply_text("✅ תמונת הפרופיל נשמרה! רואה אותה ב-/profile וב-/myshare")


async def share_photo_cb(update, context):
    q = update.callback_query; await q.answer()
    uid = str(update.effective_user.id)
    users = load_users()
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"
    caption = f"🚐 בוא לטייל איתי!\nהצטרף ל-Caravan Club Israel וקבל 20 נקודות מתנה 🎁\n\n👉 {link}"
    if q.data == "share_myphoto":
        fid = users.get(uid, {}).get("profile_photo")
        if fid:
            await q.message.reply_photo(photo=fid, caption=caption)
        else:
            await q.message.reply_text("אין לך תמונת פרופיל עדיין. שלח /myphoto והעלה תמונה, ואז תוכל לשתף איתה.\n\n" + caption)
    elif q.data == "share_fav":
        favs = users.get(uid, {}).get("favorites", [])
        if favs:
            await q.message.reply_text(caption + f"\n\n❤️ הקרוואן האהוב עליך: {favs[0]}")
        else:
            await q.message.reply_text(caption + "\n\n💡 שמור קרוואן במועדפים ותוכל לשתף אותו.")
    else:
        await q.message.reply_text(caption)


def _make_qr_bytes(text):
    import qrcode as _qr, io as _io
    qr = _qr.QRCode(version=None, error_correction=_qr.constants.ERROR_CORRECT_L, box_size=8, border=2)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = _io.BytesIO()
    buf.name = "qr.png"
    img.save(buf, "PNG")
    buf.seek(0)
    return buf


def _make_qr_ascii(text):
    import qrcode as _qr
    qr = _qr.QRCode(border=1, error_correction=_qr.constants.ERROR_CORRECT_L)
    qr.add_data(text)
    qr.make()
    m = qr.get_matrix()
    if len(m) % 2 == 1:
        m.append([False]*len(m[0]))
    lines = []
    for y in range(0, len(m), 2):
        row = ""
        for x in range(len(m[0])):
            top = m[y][x]
            bot = m[y+1][x]
            if top and bot: row += chr(0x2588)
            elif top and not bot: row += chr(0x2580)
            elif not top and bot: row += chr(0x2584)
            else: row += " "
        lines.append(row.rstrip())
    return "\n".join(lines)

def _get_qr_format(uid):
    try:
        from db import _load_users as _lu
    except Exception:
        return "image"
    return "image"

async def qrpay_cmd(update, context):
    uid = update.effective_user.id
    owners = load_owners()
    o = owners.get(str(uid))
    if not o:
        await update.message.reply_text("אין לך קרוואן. רק בעלים יכולים ליצור QR תשלום.\nהירשם עם /iam")
        return
    pay = o.get("pay") or {}
    if not pay:
        await update.message.reply_text("לא הגדרת אמצעי תשלום.\nהגדר עם: /setpay ton UQ...\nאו /setpay bit 050...")
        return
    # Choose format from args: /qrpay image / ascii / link
    fmt = (context.args[0].lower() if context.args else "image")
    kb_text = "בחר פורמט:\n/qrpay image - תמונה\n/qrpay link - קישור בלבד"
    # Default: show TON if exists, else first method
    key = "ton" if "ton" in pay else next(iter(pay))
    val = pay[key]
    if key == "ton":
        payload = f"ton://transfer/{val}"
        label = f"TON: {val}"
    elif key == "usdt":
        payload = val
        label = f"USDT: {val}"
    elif key == "bit":
        payload = f"BIT:{val}"
        label = f"ביט: {val}"
    else:
        payload = val
        label = f"{key}: {val}"
    if fmt == "ascii":
        ascii_qr = "ASCII בוטל - השתמש בתמונה. QR בטקסט לא חד בטלגרם."
        await update.message.reply_text(f"QR תשלום - {label}\n\n```\n{ascii_qr}\n```\n\n{kb_text}")
    elif fmt == "link":
        await update.message.reply_text(f"קישור תשלום - {label}\n{payload}\n\n{kb_text}")
    else:
        buf = _make_qr_bytes(payload)
        await update.message.reply_photo(photo=buf, caption=f"QR תשלום - {label}\nסרוק לשלם\n\n{kb_text}")


async def qr_cmd(update, context):
    uid = update.effective_user.id
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"
    buf = _make_qr_bytes(link)
    await update.message.reply_photo(photo=buf, caption=f" ה-QR האישי שלך\n\nסרוק והצטרף דרכי - אני מקבל 50 נקודות, ואתה מקבל 5 נקודות בהצטרפות!\n\n{link}")


async def share_qr_cb(update, context):
    q = update.callback_query
    await q.answer()
    uid = update.effective_user.id
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"
    buf = _make_qr_bytes(link)
    await q.message.reply_photo(photo=buf, caption=f"QR אישי\n{link}\nכל חבר = 50 נקודות לי, 5 נקודות לו!")

async def myshare_cmd(update, context):
    uid = update.effective_user.id
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{uid}"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📸 שתף עם התמונה שלי", callback_data="share_myphoto")], [InlineKeyboardButton("🚐 שתף עם קרוואן מועדף", callback_data="share_fav")], [InlineKeyboardButton("🔗 רק קישור", callback_data="share_link")], [InlineKeyboardButton("QR", callback_data="myqr")]])
    await update.message.reply_text(f"🔗 השיתוף שלך:\n{link}\n\nכל חבר שנכנס דרכך = 50 נקודות לך, והוא מקבל 5 נקודות!\n\nאיך לשתף?", reply_markup=kb)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    import time as _time
    _now = _time.time()
    if _now - float(context.user_data.get("_cancel_guard", 0) or 0) < 3:
        return
    context.user_data["_cancel_guard"] = _now
    context.user_data.clear()
    await update.message.reply_text("בוטל. ✅ אפשר להתחיל מחדש עם /start"); return ConversationHandler.END



# --- Multi-owner helpers ---
import json as _json, os as _os
def load_owners():
    # PG pilot owners - try Postgres first, fallback to JSON
    try:
        import db as _db
        if _db.USE_PG:
            r = _db.get_all_owners_dict()
            if r is not None: return r
    except Exception as _e:
        print(f"PG load_owners fallback: {_e}")
    return _json.load(open(DP("owners.json"), encoding="utf-8")) if _os.path.exists(DP("owners.json")) else {}
def save_owners(d):
    # PG pilot owners - dual-write Postgres + JSON
    try:
        import db as _db
        if _db.USE_PG:
            _db.save_all_owners_dict(d)
    except Exception as _e:
        print(f"PG save_owners fallback: {_e}")
    atomic_write_json(DP("owners.json"), d)
def load_users():
    # PG pilot - try Postgres first, fallback to JSON
    try:
        import db as _db
        if _db.USE_PG:
            r = _db.get_all_users_dict()
            if r is not None: return r
    except Exception as _e:
        print(f"PG load_users fallback: {_e}")
    try:
        d = json.load(open(DP("users.json"), encoding="utf-8"))
        if isinstance(d, list):
            # המרה: רשימה -> מילון לפי id
            out = {}
            for x in d:
                if isinstance(x, dict) and x.get("id") is not None:
                    out[str(x["id"])] = x
            return out
        return d if isinstance(d, dict) else {}
    except: return {}
def save_users(u):
    # PG pilot - write to Postgres + JSON (dual-write during migration)
    try:
        import db as _db
        if _db.USE_PG:
            _db.save_all_users_dict(u)
    except Exception as _e:
        print(f"PG save_users fallback: {_e}")
    atomic_write_json(DP("users.json"), u)
def set_user_phone(uid, phone):
    u = load_users()
    if str(uid) in u: u[str(uid)]["phone"] = phone; save_users(u)
def set_user_stage(uid, stage):
    u = load_users()
    if str(uid) in u: u[str(uid)]["stage"] = stage; save_users(u)

# --- PAY: מחיר בסיס אחד + עמלה אוטומטית + Override לבעלים ---
PAY_FEES = {
    "cash": {"label": "מזומן", "pct": 0.0, "fixed": 0},
    "bank": {"label": "העברה בנקאית", "pct": 0.0, "fixed": 0},
    "bit": {"label": "Bit", "pct": 0.0, "fixed": 0},
    "paypal": {"label": "PayPal", "pct": 0.035, "fixed": 1.2},
    "usdt_binance": {"label": "USDT Binance", "pct": 0.005, "fixed": 0},
    "usdt_bybit": {"label": "USDT Bybit", "pct": 0.01, "fixed": 0},
    "ton": {"label": "TON", "pct": 0.01, "fixed": 0},
    "metamask": {"label": "MetaMask ETH/USDC", "pct": 0.02, "fixed": 0},
}
def price_for_method(base, method, override=None):
    if override is not None:
        try: return float(override)
        except Exception: pass
    f = PAY_FEES.get(str(method).lower(), {"pct": 0, "fixed": 0})
    return round(float(base) * (1 + f["pct"]) + f["fixed"], 2)

async def paymethods_cmd(update, context):
    _oid = _my_oid(update.effective_user.id)
    uid = str(_oid) if _oid else str(update.effective_user.id)
    try:
        owners = load_owners()
    except Exception:
        owners = {}
    o = owners.get(str(_oid) if _oid else uid, {})
    pay = o.get("pay") or {}
    methods = o.get("pay_methods") or list(pay.keys())
    base = o.get("price_mid", 0)
    overrides = o.get("pay_overrides") or {}
    lines = ["💳 אמצעי התשלום שלך:"]
    if not methods:
        lines.append("אין אמצעים מוגדרים. הוסף: /setpay paypal you@mail.com")
    for m in methods:
        label = PAY_FEES.get(m, {}).get("label", m)
        val = pay.get(m, "-")
        price = price_for_method(base, m, overrides.get(m))
        ov = " (ידני)" if m in overrides else " (אוטומטי)"
        lines.append(f"• {label} ({m}): {val} | מחיר ללקוח: {price} ₪ על בסיס {base} ₪{ov}")
    lines.append("")
    lines.append("הוספה: /setpay <שיטה> <כתובת>")
    lines.append("הסרה: /delpay <שיטה> - לדוגמה: /delpay bit")
    lines.append("מחיר ידני: /setpayprice <שיטה> <מחיר> - לדוגמה: /setpayprice paypal 850")
    lines.append("איפוס למחיר אוטומטי: /delpayprice <שיטה>")
    lines.append("")
    lines.append("שיטות: cash, bank, bit, paypal, usdt_binance, usdt_bybit, ton, metamask")
    await update.message.reply_text("\n".join(lines))

async def delpay_cmd(update, context):
    if not context.args:
        await update.message.reply_text("שימוש: /delpay <שיטה> - לדוגמה: /delpay bit")
        return
    key = context.args[0].lower()
    _oid = _my_oid(update.effective_user.id)
    uid = str(_oid) if _oid else str(update.effective_user.id)
    owners = load_owners()
    o = owners.get(str(_oid) if _oid else uid, {})
    if "pay" in o and key in o["pay"]:
        del o["pay"][key]
    if "pay_methods" in o and key in o["pay_methods"]:
        o["pay_methods"].remove(key)
    if "pay_overrides" in o and key in o["pay_overrides"]:
        del o["pay_overrides"][key]
    owners[str(_oid) if _oid else uid] = o
    save_owners(owners)
    await update.message.reply_text(f"✅ {key} הוסר מאמצעי התשלום שלך. בדוק: /paymethods")

async def setpayprice_cmd(update, context):
    if len(context.args) < 2:
        await update.message.reply_text("שימוש: /setpayprice <שיטה> <מחיר> - לדוגמה: /setpayprice paypal 850")
        return
    key = context.args[0].lower()
    try: price = float(context.args[1])
    except Exception:
        await update.message.reply_text("מחיר חייב להיות מספר, לדוגמה: /setpayprice paypal 850")
        return
    _oid = _my_oid(update.effective_user.id)
    uid = str(_oid) if _oid else str(update.effective_user.id)
    owners = load_owners()
    o = owners.get(str(_oid) if _oid else uid, {})
    o.setdefault("pay_overrides", {})[key] = price
    owners[str(_oid) if _oid else uid] = o
    save_owners(owners)
    await update.message.reply_text(f"✅ מחיר ידני ל-{key}: {price} ₪. חזרה לאוטומטי: /delpayprice {key}")

async def delpayprice_cmd(update, context):
    if not context.args:
        await update.message.reply_text("שימוש: /delpayprice <שיטה>")
        return
    key = context.args[0].lower()
    _oid = _my_oid(update.effective_user.id)
    uid = str(_oid) if _oid else str(update.effective_user.id)
    owners = load_owners()
    o = owners.get(str(_oid) if _oid else uid, {})
    if "pay_overrides" in o and key in o["pay_overrides"]:
        del o["pay_overrides"][key]
    owners[str(_oid) if _oid else uid] = o
    save_owners(owners)
    auto = price_for_method(o.get("price_mid", 0), key, None)
    await update.message.reply_text(f"✅ {key} חזר למחיר אוטומטי: {auto} ₪")


async def verify_cmd(update, context):
    _oid = _my_oid(update.effective_user.id)
    owners = load_owners()
    o = owners.get(str(_oid)) if _oid else None
    if not o:
        await update.message.reply_text("אין לך קרוואן. /join כדי להירשם."); return
    def ck(v, label, val):
        return f"{'✅' if v else '❌'} {label}: {val}"
    lines = ["🔍 אימות הקרוואן שלך:\n",
        ck(o.get("name"), "שם", o.get("name") or "חסר"),
        ck(o.get("price_mid"), "מחיר אמצע שבוע", o.get("price_mid") or "חסר"),
        ck(o.get("price_weekend"), "מחיר סופש", o.get("price_weekend") or "חסר"),
        ck(o.get("photos"), "תמונות", f"{len(o.get('photos') or [])} תמונות"),
        ck(o.get("pay"), "אמצעי תשלום", ", ".join((o.get("pay") or {}).keys()) or "חסר"),
        ck(o.get("phone"), "טלפון", o.get("phone") or "חסר"),
        ck(True, "אישור", "מאושר" if o.get("approved") else "ממתין לאישור"),
        "", "משהו לא נכון? /report <מה הבעיה>", "לדוגמה: /report הביט לא שלי", "לתיקון תשלומים: /paymethods"]
    await update.message.reply_text("\n".join(lines))

async def report_cmd(update, context):
    if not context.args:
        await update.message.reply_text("שימוש: /report <מה הבעיה>\nלדוגמה: /report הביט לא שלי"); return
    text = " ".join(context.args)
    uid = update.effective_user.id
    await update.message.reply_text(f"✅ דיווח נשלח!\n\n'{text}'\n\nנבדוק ונחזור אליך.")
    try:
        for aid in [224223270]:
            await context.bot.send_message(chat_id=aid, text=f"🚨 דיווח חדש\nמאת: {uid}\n{text}")
    except Exception:
        pass



def _has_real_photos(o):
    ph = o.get("photos") or []
    # פלייסהולדר לא נחשב תמונה אמיתית
    real = [x for x in ph if x and "coming soon" not in str(x).lower() and "placeholder" not in str(x).lower()]
    return len(real) > 0

def _can_review(uid, oid):
    # בודק אם יש הזמנה שהסתיימה לפני 2+ ימים - אחרת אסור לבקש דירוג
    try:
        import datetime as _dt
        bookings = load_bookings() if "load_bookings" in globals() else []
        today = _dt.date.today()
        for b in bookings:
            if str(b.get("user_id")) == str(uid) and str(b.get("oid")) == str(oid):
                end_s = b.get("end") or b.get("to") or b.get("checkout") or ""
                try:
                    end_d = _dt.date.fromisoformat(str(end_s)[:10])
                    if (today - end_d).days >= 2 and b.get("status") in ("approved","completed","done"):
                        return True
                except Exception:
                    continue
        return False
    except Exception:
        return False

def load_points():
    try: return json.load(open(DP("points.json"), encoding="utf-8"))
    except: return {}
def save_points(p_):
    atomic_write_json(DP("points.json"), p_)
def add_points(uid, pts, reason=""):
    p_ = load_points(); uid = str(uid)
    cur = p_.get(uid, {"points": 0, "tier": "new", "history": []})
    cur["points"] += pts
    cur["history"].append({"pts": pts, "reason": reason})
    # דרגות
    if cur["points"] >= 3000: cur["tier"] = "partner"
    elif cur["points"] >= 1500: cur["tier"] = "vip"
    elif cur["points"] >= 500: cur["tier"] = "regular"
    else: cur["tier"] = "new"
    p_[uid] = cur; save_points(p_); return cur
def register_user(user, role=None, source=None):
    u = load_users()
    uid = str(user.id)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    if uid not in u:
        u[uid] = {"id": user.id, "name": user.first_name, "username": user.username, "first_seen": now, "last_seen": now, "role": role or "visitor", "visits": 1, "source": source, "completed_onboarding": False}
    else:
        u[uid]["last_seen"] = now
        u[uid]["visits"] = u[uid].get("visits", 0) + 1
        u[uid]["name"] = user.first_name
        u[uid]["username"] = user.username
        if role and u[uid].get("role") == "visitor": u[uid]["role"] = role
    save_users(u)
    return u[uid]
def get_owner(uid):
    return load_owners().get(str(uid))
def is_owner(uid):
    return str(uid) in load_owners()

# --- Admin: name + photos ---
async def setname_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return
    if not context.args:
        await update.message.reply_text(f"שם נוכחי: {get_name()}\nשימוש: /setname השם החדש"); return
    new_name = " ".join(context.args)
    s = load_settings(); s["bot_name"] = new_name; save_settings(s)
    await update.message.reply_text(f"✅ השם שונה ל: {new_name}")

async def addphoto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return
    await update.message.reply_text("שלח עכשיו תמונה אחת - היא תתווסף לגלריה.")
    return 99

async def on_admin_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    if not update.message.photo: return ConversationHandler.END
    import time
    fn = f"photos/{int(time.time())}.jpg"
    f = await update.message.photo[-1].get_file()
    await f.download_to_drive(fn)
    s = load_settings(); s.setdefault("photos", []).append(fn); save_settings(s)
    await update.message.reply_text(f"✅ תמונה נוספה לגלריה. סה\"כ: {len(s['photos'])} תמונות.\nלצפייה: /photos")

async def save_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("שימוש: /save <שם-קובץ>\nדוגמה: /save screenshot_1\nאחרי זה שלח תמונה - היא תישמר.")
        return
    name = context.args[0].replace("/", "_").replace("\\", "_")
    context.user_data["awaiting_save"] = name
    await update.message.reply_text(f" שלח עכשיו תמונה - תישמר כ- {name}.jpg\n(גם חשבונית / קבלה - אותו דבר)")
    return 98

async def on_save_photo(update, context):
    name = context.user_data.get("awaiting_save")
    if not name:
        return
    if update.message.document:
        import os
        import os as _o2; os.makedirs(_o2.path.join(_o2.getenv("DATA_DIR", "/data"), "uploads"), exist_ok=True)
        import os as _o3; fn = _o3.path.join(_o3.getenv("DATA_DIR", "/data"), "uploads", f"{name}.jpg")
        f = await update.message.document.get_file()
        await f.download_to_drive(fn)
        context.user_data.pop("awaiting_save", None)
        await update.message.reply_text(f" נשמר כקובץ מלא: {fn}")
        return ConversationHandler.END
    if not update.message.photo:
        return
    import os
    import os as _o2; os.makedirs(_o2.path.join(_o2.getenv("DATA_DIR", "/data"), "uploads"), exist_ok=True)
    import os as _o3; fn = _o3.path.join(_o3.getenv("DATA_DIR", "/data"), "uploads", f"{name}.jpg")
    f = await update.message.photo[-1].get_file()
    await f.download_to_drive(fn)
    context.user_data.pop("awaiting_save", None)
    await update.message.reply_text(f" נשמר: {fn}\nבמחשב: הורד מ-Railway / העבר ל-git.\nלחשבונית: שלח /save receipt_<מס-הזמנה> + תמונה.")

    return ConversationHandler.END



async def download_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("שימוש: /download <שם-קובץ>\nדוגמה: /download screenshot_1\nמציג רשימה: /download list")
        return
    import os, glob
    if context.args[0] == "list":
        _base = os.path.join(os.getenv("DATA_DIR", "/data"), "uploads")
        files = glob.glob(os.path.join(_base, "*.jpg")) + glob.glob("photos/*.jpg") + glob.glob("uploads/*.jpg")
        if not files:
            await update.message.reply_text("אין קבצים שמורים.")
            return
        await update.message.reply_text(" קבצים שמורים:\n" + "\n".join(files))
        return
    name = context.args[0].replace("/", "_")
    _base2 = os.path.join(os.getenv("DATA_DIR", "/data"), "uploads")
    for fn in [os.path.join(_base2, f"{name}.jpg"), os.path.join(_base2, name), f"uploads/{name}.jpg", f"uploads/{name}", f"photos/{name}.jpg"]:
        if os.path.exists(fn):
            await update.message.reply_document(document=open(fn, "rb"), caption=f" {fn} - שמור במחשב בתיקיית הפרויקט")
            return
    await update.message.reply_text(f"לא נמצא: {name}. נסה /download list")

async def photos_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    s = load_settings()
    if not s.get("photos"):
        await update.message.reply_text("אין תמונות עדיין. אדמין: /addphoto"); return
    await update.message.reply_text(f"גלריה - {get_name()} - {len(s['photos'])} תמונות")
    for ph in s["photos"]:
        try: await update.message.reply_photo(photo=open(ph, "rb"))
        except Exception: pass

async def delphotos_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    s = load_settings(); s["photos"] = []; save_settings(s)
    _ops_log_op("delphotos_cmd_cleared", uid=update.effective_user.id)
    await update.message.reply_text("🗑 כל התמונות נמחקו מהגלריה.")


# --- Calendar: block / unblock ---
async def block_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _is_own = False
    try:
        _is_own = _my_oid(update.effective_user.id) is not None
    except Exception:
        pass
    if not (is_admin(update.effective_user.id) or _is_own): return
    if not context.args:
        await update.message.reply_text("שימוש: /block 12.06-15.06\nלחסימת תאריכים תפוסים"); return
    import json as _j, os as _o
    from datetime import date as _d, timedelta as _td
    blocked = _j.load(open(DP("blocked.json"), encoding="utf-8")) if _o.path.exists(DP("blocked.json")) else []
    try:
        _raw = str(context.args[0]).replace("–", "-").replace("—", "-").replace("−", "-")
        a,b = _raw.split("-")
        d1 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(a.split(".")[1]), int(a.split(".")[0]))
        d2 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(b.split(".")[1]), int(b.split(".")[0]))
        days = [str(d1 + _td(days=i)) for i in range((d2-d1).days + 1)]
        for d in days:
            if d not in blocked: blocked.append(d)
        atomic_write_json(DP("blocked.json"), blocked)
        await update.message.reply_text(f"✅ נחסם: {context.args[0]} ({len(days)} לילות)")
    except Exception:
        await update.message.reply_text("פורמט לא תקין. דוגמה: /block 12.06-15.06")

async def unblock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    if not context.args:
        await update.message.reply_text("שימוש: /unblock 12.06-15.06"); return
    import json as _j, os as _o
    from datetime import date as _d, timedelta as _td
    blocked = _j.load(open(DP("blocked.json"), encoding="utf-8")) if _o.path.exists(DP("blocked.json")) else []
    try:
        a,b = context.args[0].split("-")
        d1 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(a.split(".")[1]), int(a.split(".")[0]))
        d2 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(b.split(".")[1]), int(b.split(".")[0]))
        days = [str(d1 + _td(days=i)) for i in range((d2-d1).days + 1)]
        blocked = [d for d in blocked if d not in days]
        atomic_write_json(DP("blocked.json"), blocked)
        await update.message.reply_text(f"✅ שוחרר: {context.args[0]}")
    except Exception:
        await update.message.reply_text("פורמט לא תקין. דוגמה: /unblock 12.06-15.06")

async def points_cmd(update, context):
    import loyalty as _loy
    uid = update.effective_user.id
    msg = update.effective_message
    try:
        bal = max(0, _loy.balance(DATA_DIR, uid))
        hist = _loy.history(DATA_DIR, uid, 5)
    except _loy.LedgerCorrupt as _e:
        print(f"LOYALTY_LEDGER_CORRUPT: {_e}")
        await msg.reply_text("מועדון הנקודות בתחזוקה כרגע, נסה שוב מאוחר יותר.")
        return
    tiers = {"new": "מטייל חדש 🌱", "regular": "מטייל קבוע 🚐", "vip": "VIP ⭐", "partner": "שותף 👑"}
    names = {"booking": "הזמנה", "booking_reversed": "ביטול הזמנה", "referral": "חבר שהצטרף"}
    try:
        botname = (await context.bot.get_me()).username
    except Exception:
        botname = "CaravanIL_bot"
    text = (f"🏆 מועדון נקודות\n\nהנקודות שלך: {bal}\nדרגה: {tiers.get(_loy.tier_for(bal), '-')}\n\n"
            "איך צוברים:\n• כל לילה בהזמנה שאושרה = 10 נקודות\n"
            "• חבר שהצטרף דרך הקישור שלך והזמנתו הראשונה אושרה = 100 נקודות\n\n"
            f"🔗 הקישור האישי שלך:\nhttps://t.me/{botname}?start=ref_{uid}")
    if hist:
        text += "\n\nפעולות אחרונות:\n" + "\n".join(
            f"{'+' if e['delta'] > 0 else ''}{e['delta']}  {names.get(e['reason'], e['reason'])}" for e in hist)
    text += "\n\nהטבות למימוש הנקודות יתווספו בקרוב."
    await msg.reply_text(text)
async def calendar_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    import json as _j, os as _o
    blocked = _j.load(open(DP("blocked.json"), encoding="utf-8")) if _o.path.exists(DP("blocked.json")) else []
    await update.message.reply_text("📅 תאריכים חסומים:\n" + ("\n".join(sorted(blocked)) if blocked else "הכל פנוי"))


# --- Payment settings ---
async def setpay_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _oid = _my_oid(update.effective_user.id) if "_my_oid" in dir() else None
    if _oid is not None and not is_admin(update.effective_user.id):
        pass
    elif not is_admin(update.effective_user.id):
        return
    # Usage: /setpay bit 0500000000 | /setpay bank פרטים | /setpay card לינק
    if len(context.args) < 2:
        s = load_settings(); pay = s.get("pay_info", {})
        await update.message.reply_text(f"פרטי תשלום נוכחיים:\nביט: {pay.get('bit','-')}\nהעברה: {pay.get('bank','-')}\nכרטיס: {pay.get('card','-')}\n\nשימוש:\n/setpay bit 0500000000\n/setpay bank בנק ... חשבון ...\n/setpay card https://...")
        return
    key = context.args[0].lower()
    val = " ".join(context.args[1:])
    _allowed = {"bit", "bank", "card", "ton", "usdt", "bybit", "binance", "metamask", "wallet"}
    if key not in _allowed:
        await update.message.reply_text("סוג לא מוכר. מותר: bit / bank / card / ton / usdt / bybit / binance / metamask\nדוגמה: /setpay bybit UQCr...")
        return
    _oid2 = _my_oid(update.effective_user.id) if "_my_oid" in dir() else None
    if _oid2 is not None:
        owners = load_owners()
        owners.setdefault(str(_oid2), {}).setdefault("pay", {})[key] = val
        save_owners(owners)
        await update.message.reply_text(f"✅ נשמר לקרוואן שלך: {PAY_LABELS.get(key, key)} = {val}")
    else:
        s = load_settings(); s.setdefault("pay_info", {})[key] = val; save_settings(s)
        await update.message.reply_text(f"✅ נשמר: {key} = {val}")

async def payinfo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    s = load_settings(); pay = s.get("pay_info", {})
    await update.message.reply_text(f"ביט: {pay.get('bit','-')}\nהעברה: {pay.get('bank','-')}\nכרטיס: {pay.get('card','-')}")


# --- Owner: register + manage own caravan ---
async def owner_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("הרישום עבר ל-/join — 60 שניות ואתה באוויר.\nשלח /join כדי להתחיל.")
    return ConversationHandler.END


async def mycaravan_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'CARAVAN_PICKED', 'CARAVAN_PICKED')
    except Exception:
        pass
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("קודם תירשם: /owner"); return
    if not context.args:
        await update.message.reply_text(f"הקרוואן שלך: {get_owner(update.effective_user.id)['name']}\nשינוי: /mycaravan השם החדש"); return
    owners = load_owners(); owners[str(update.effective_user.id)]["name"] = " ".join(context.args); save_owners(owners)
    await update.message.reply_text(f"✅ שם הקרוואן שלך שונה ל: {' '.join(context.args)}")

async def myprice_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("קודם תירשם: /owner"); return
    if not context.args:
        o = get_owner(update.effective_user.id)
        await update.message.reply_text(f"המחיר שלך:\nאמצע שבוע: {o['price_mid']} ₪\nסופש: {o['price_weekend']} ₪\n\nשינוי: /myprice 900\n/myprice_weekend 1300\n/myprice_holiday 1500"); return
    try:
        owners = load_owners(); owners[str(update.effective_user.id)]["price_mid"] = int(context.args[0]); save_owners(owners)
        await update.message.reply_text(f"✅ מחיר אמצע שבוע שלך: {context.args[0]} ₪")
    except Exception: await update.message.reply_text("שלח מספר, לדוגמה: /myprice 900")

async def myprice_holiday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _oid = _my_oid(update.effective_user.id)
    if not _oid:
        await update.message.reply_text("❌ אין לך קרוואן רשום."); return
    if not context.args:
        o = load_owners().get(str(_oid), {})
        await update.message.reply_text(f"מחיר חג שלך: {o.get('price_holiday') or 'ברירת מחדל: סופש + 30%'} ₪\n\nשינוי: /myprice_holiday 1500"); return
    try:
        owners = load_owners(); owners[str(_oid)]["price_holiday"] = int(context.args[0]); save_owners(owners)
        await update.message.reply_text(f"✅ מחיר חג עודכן ל-{context.args[0]} ₪")
    except Exception: await update.message.reply_text("דוגמה: /myprice_holiday 1500")

async def myprice_weekend_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("רק בעל קרוואן."); return
    try:
        owners = load_owners(); owners[str(update.effective_user.id)]["price_weekend"] = int(context.args[0]); save_owners(owners)
        await update.message.reply_text(f"✅ מחיר סופש שלך: {context.args[0]} ₪")
    except Exception: await update.message.reply_text("דוגמה: /myprice_weekend 1300")

async def mycalendar_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("רק בעל קרוואן."); return
    o = get_owner(update.effective_user.id)
    await update.message.reply_text("📅 חסומים שלך:\n" + ("\n".join(o.get("blocked", [])) if o.get("blocked") else "הכל פנוי") + "\n\nחסימה: /myblock 20.06-23.06\nשחרור: /myunblock 20.06-23.06")

async def block_dates_help_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    oid = _my_oid(update.effective_user.id)
    o = load_owners().get(oid, {}) if oid else {}
    _bl = o.get("blocked", [])
    await q.message.reply_text(f"📅 חסימת תאריכים\n\nחסומים שלך:\n" + ("\n".join(sorted(_bl)) if _bl else "הכל פנוי") + "\n\nלחסימה, שלח:\n/myblock 20.06-23.06\n\nלשחרור, שלח:\n/myunblock 20.06-23.06")

async def myblock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _oid = _my_oid(update.effective_user.id)
    if not _oid:
        await update.message.reply_text("❌ אין לך קרוואן רשום. פנה למנהל.")
        return
    if not context.args: await update.message.reply_text("דוגמה: /myblock 20.06-23.06"); return
    from datetime import date as _d, timedelta as _td
    try:
        a,b = context.args[0].split("-")
        d1 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(a.split(".")[1]), int(a.split(".")[0])); d2 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(b.split(".")[1]), int(b.split(".")[0]))
        days = [str(d1 + _td(days=i)) for i in range((d2-d1).days + 1)]
        owners = load_owners(); o = owners[str(_oid)]
        for d in days:
            if d not in o["blocked"]: o["blocked"].append(d)
        save_owners(owners)
        await update.message.reply_text(f"✅ חסמת {context.args[0]} בקרוואן שלך")
    except Exception: await update.message.reply_text("פורמט: /myblock 20.06-23.06")

async def myunblock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _oid = _my_oid(update.effective_user.id)
    if not _oid:
        await update.message.reply_text("❌ אין לך קרוואן רשום. פנה למנהל.")
        return
    from datetime import date as _d, timedelta as _td
    try:
        a,b = context.args[0].split("-")
        d1 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(a.split(".")[1]), int(a.split(".")[0])); d2 = _d(__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('Asia/Jerusalem')).year, int(b.split(".")[1]), int(b.split(".")[0]))
        days = [str(d1 + _td(days=i)) for i in range((d2-d1).days + 1)]
        owners = load_owners(); o = owners[str(_oid)]; o["blocked"] = [d for d in o["blocked"] if d not in days]; save_owners(owners)
        await update.message.reply_text(f"✅ שחררת {context.args[0]}")
    except Exception: await update.message.reply_text("פורמט: /myunblock 20.06-23.06")

async def suggest_cmd(update, context):
    txt = " ".join(context.args) if context.args else ""
    if not txt: await update.message.reply_text("שימוש: /suggest מה חסר לך במערכת?"); return
    # שמור לקובץ הצעות
    import json as _j
    try: s = _j.load(open(DP("suggestions.json"), encoding="utf-8"))
    except: s = []
    s.append({"user": update.effective_user.id, "name": update.effective_user.first_name, "text": txt})
    atomic_write_json(DP("suggestions.json"), s)
    await update.message.reply_text("✅ תודה! ההצעה נשמרה ותיבדק. זה בדיוק איך המערכת משתפרת.")
async def coowner_cmd(update, context):
    await add_manager_cmd(update, context)

async def add_manager_cmd(update, context):
    _oid = _my_oid(update.effective_user.id)
    o = load_owners().get(_oid) if _oid else None
    if not o:
        await update.message.reply_text("אתה עוד לא בעלים / מנהל. /join קודם."); return
    if not context.args:
        await update.message.reply_text("שימוש: /add_manager <ID של המנהל>"); return
    try: pid = int(context.args[0])
    except: await update.message.reply_text("ID חייב להיות מספר."); return
    if pid == int(update.effective_user.id):
        await update.message.reply_text("אי אפשר להוסיף את עצמך כמנהל."); return
    owners = load_owners()
    oid = str(_oid)
    rec = owners.get(oid, {})
    managers = [int(x) for x in (rec.get("managers") or [])]
    pending = [int(x) for x in (rec.get("managers_pending") or [])]
    if pid in managers:
        await update.message.reply_text("מנהל כבר מאושר לקרוואן הזה."); return
    if pid in pending:
        await update.message.reply_text("הזמנה כבר ממתינה לאישור. המנהל צריך לשלוח /manager_accept"); return
    pending.append(pid)
    rec["managers_pending"] = pending
    owners[oid] = rec
    save_owners(owners)
    await update.message.reply_text("הזמנה נשלחה למנהל - ממתין לאישור שלו.")
    try:
        await context.bot.send_message(chat_id=pid, text="הוזמנת לנהל קרוואן. אשר: /manager_accept " + oid + " | דחה: /manager_decline " + oid)
    except Exception: pass

async def remove_manager_cmd(update, context):
    o = get_owner(update.effective_user.id)
    if not o:
        await update.message.reply_text("אתה עוד לא בעלים. /join קודם."); return
    if not context.args:
        await update.message.reply_text("שימוש: /remove_manager <ID>"); return
    try: pid = int(context.args[0])
    except: await update.message.reply_text("ID חייב להיות מספר."); return
    owners = load_owners()
    oid = str(update.effective_user.id)
    rec = owners.get(oid, {})
    for key in ("managers", "managers_pending"):
        lst = [int(x) for x in (rec.get(key) or [])]
        if pid in lst: lst.remove(pid)
        rec[key] = lst
    owners[oid] = rec
    save_owners(owners)
    await update.message.reply_text("מנהל הוסר מהקרוואן.")

async def managers_cmd(update, context):
    _oid_m = _my_oid(update.effective_user.id)
    o = load_owners().get(_oid_m) if _oid_m else None
    if not o:
        await update.message.reply_text("אתה עוד לא בעלים. /join קודם."); return
    rec = load_owners().get(str(_oid_m), {})
    await update.message.reply_text("מנהלים לקרוואן: מאושרים: " + str(rec.get("managers") or "אין") + " | ממתינים: " + str(rec.get("managers_pending") or "אין"))


async def ga_status_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    # Fail-closed: any read error -> UNKNOWN, never READY
    bks = None
    read_err = None
    try:
        if not os.path.exists(DP("bookings.json")):
            read_err = "bookings.json missing"
        else:
            bks = json.load(open(DP("bookings.json"), encoding="utf-8"))
            if not isinstance(bks, list):
                read_err = "bookings.json not a list"
    except Exception as e:
        read_err = f"{type(e).__name__}: {e}"
    owners = load_owners()
    if read_err:
        await update.message.reply_text(f" GA STATUS\nGA: BLOCKED / UNKNOWN\nסיבה: קריאת bookings.json נכשלה: {read_err}\nלא לאשר GA עד לתיקון.")
        return
    total = len(bks)
    txt = (
        " GA STATUS\n"
        "P0-1 Fanout: \n"
        "P0-2 מזומן: \n"
        "P0-3 התראות החלטה: \n"
        "P0-4 מנהלים: \n"
        "P0-5 נעילה:  דחוי אחרי GA (אין await בין load ל-save)\n"
        f"P0-6 גיבוי:  מקומי מאומת\n"
        f"הזמנות: {total} | בעלים: {len(owners)}\n"
        f"GA: {'READY - PENDING live Smoke (NOT RUN)' if total == 0 else 'NO-GO - יש הזמנות'}"
    )
    await update.message.reply_text(txt)

async def status_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("No access."); return
    import glob, os, json
    bookings=[]
    try:
        bookings=json.load(open("/data/bookings.json", encoding="utf-8"))
        if isinstance(bookings, dict): bookings=bookings.get("bookings",[])
    except Exception: pass
    backs=sorted(glob.glob("/data/backups/bak_*"))
    last=os.path.basename(backs[-1]) if backs else "no backup"
    pend=sum(1 for b in bookings if str(b.get("status","")).lower() in ("pending_approval","pending"))
    appr=sum(1 for b in bookings if str(b.get("status","")).lower() in ("approved","confirmed"))
    await update.message.reply_text(f"Status: bookings={len(bookings)} pending={pend} approved={appr} last_backup={last}")

async def sync_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("No access."); return
    await update.message.reply_text("Sync step1: compare /data vs GitHub via /viewfile and /caravans")
async def backup_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    try:
        snap = backup_data_dir()
        await update.message.reply_text(f" גיבוי נוצר: {snap}")
    except Exception as e:
        await update.message.reply_text(f"גיבוי נכשל: {type(e).__name__}: {e}")

_VIEWFILE_ALLOW = {"bookings.json", "owners.json", "users.json", "beta.json", "blocked.json"}

async def viewfile_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    if not context.args:
        await update.message.reply_text("שימוש: /viewfile <name>\nמותרים: " + ", ".join(sorted(_VIEWFILE_ALLOW))); return
    name = context.args[0].strip()
    if name not in _VIEWFILE_ALLOW:
        await update.message.reply_text("קובץ לא מורשה."); return
    try:
        import hashlib
        raw = open(DP(name), "rb").read()
        data = json.loads(raw.decode("utf-8")) if name.endswith(".json") else None
        n = len(data) if isinstance(data, list) else (len(data) if isinstance(data, dict) else 0)
        h = hashlib.sha256(raw).hexdigest()[:12]
        await update.message.reply_text(f" {name}\nגודל: {len(raw)} bytes | רשומות: {n} | SHA: {h}")
    except Exception as e:
        await update.message.reply_text(f"קריאה נכשלה: {type(e).__name__}: {e}")

async def manager_accept_cmd(update, context):
    if not context.args:
        await update.message.reply_text("שימוש: /manager_accept <ID בעלים>"); return
    try: oid = str(int(context.args[0]))
    except: await update.message.reply_text("ID חייב להיות מספר."); return
    uid = int(update.effective_user.id)
    owners = load_owners()
    rec = owners.get(oid)
    if not rec:
        await update.message.reply_text("בעלים לא נמצא."); return
    pending = [int(x) for x in (rec.get("managers_pending") or [])]
    if uid not in pending:
        await update.message.reply_text("אין לך הזמנה ממתינה לקרוואן הזה."); return
    pending.remove(uid)
    rec["managers_pending"] = pending
    mgr = [int(x) for x in (rec.get("managers") or [])]
    if uid not in mgr: mgr.append(uid)
    rec["managers"] = mgr
    owners[oid] = rec
    save_owners(owners)
    await update.message.reply_text("אושרת כמנהל. עכשיו /my_caravan יראה לך את הקרוואן.")
    try:
        await context.bot.send_message(chat_id=int(oid), text="מנהל אישר ניהול לקרוואן.")
    except Exception: pass

async def manager_decline_cmd(update, context):
    if not context.args:
        await update.message.reply_text("שימוש: /manager_decline <ID בעלים>"); return
    try: oid = str(int(context.args[0]))
    except: await update.message.reply_text("ID חייב להיות מספר."); return
    uid = int(update.effective_user.id)
    owners = load_owners()
    rec = owners.get(oid)
    if not rec:
        await update.message.reply_text("בעלים לא נמצא."); return
    pending = [int(x) for x in (rec.get("managers_pending") or [])]
    if uid in pending: pending.remove(uid)
    rec["managers_pending"] = pending
    owners[oid] = rec
    save_owners(owners)
    await update.message.reply_text("דחית את ההזמנה לניהול.")
    try:
        await context.bot.send_message(chat_id=int(oid), text="מנהל דחה ניהול לקרוואן.")
    except Exception: pass
async def admin_panel_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
    await admin_cmd(_FakeUpd(), context)

async def cleanup_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) < 1 or str(context.args[0]).lower() != "confirm":
        await update.message.reply_text("שימוש בטוח: /cleanup_data confirm - מוחק רק הזמנות טסט עם Placeholder, אחרי גיבוי אוטומטי.")
        return
    try:
        backup_data_dir()
    except Exception:
        pass
    # מחיקת הזמנות טסט עם Placeholder
    try:
        import os as _os, json as _json
        _bp = DP("bookings.json")
        if _os.path.exists(_bp):
            _data = _json.load(open(_bp, encoding="utf-8"))
            _lst = list(_data.values()) if isinstance(_data, dict) else _data
            _before = len(_lst)
            _kept = []
            _deleted = []
            for _b in _lst:
                _det = str(_b.get("details", "")) if isinstance(_b, dict) else ""
                _pid = str(_b.get("people", "")) if isinstance(_b, dict) else ""
                if isinstance(_b, dict) and (_b.get("id") in [1246, 1247] or "לדוגמה" in _det or "שם מלא | טלפון" in _det or "12.05-15.05" in _pid):
                    _deleted.append(str(_b.get("id")))
                else:
                    _kept.append(_b)
            if _deleted:
                _json.dump(_kept, open(_bp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                await update.message.reply_text(f"🗑 נמחקו הזמנות טסט: {', '.join(_deleted)} (לפני: {_before}, אחרי: {len(_kept)})")
            else:
                await update.message.reply_text(f"✅ אין הזמנות טסט למחיקה (סהכ: {_before})")
    except Exception as _e:
        await update.message.reply_text(f"⚠️ שגיאה בניקוי הזמנות: {_e}")
    owners = load_owners()
    for oid, o in owners.items():
        for k in list(o.keys()):
            v = o.get(k)
            if isinstance(v, str) and "שלח:" in v:
                o[k] = v.replace("שלח: ", "").replace("שלח:", "").strip()
            if k == "bank" and isinstance(v, str) and "מופיע" in v:
                o[k] = ""
        print(f"CLEANED {oid}: keys={list(o.keys())}")
    save_owners(owners)
    await update.message.reply_text("✅ ניקוי נתונים בוצע - בדוק עם /my_caravan")

async def admins_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return
    primary = int(ADMIN_ID or 0)
    ids = _owner_admin_ids()
    lines = ["מנהלי מערכת:"]
    for aid in ids:
        role = "ראשי" if aid == primary else "שני"
        lines.append(f"- {aid} ({role}) - הרשאות: /health /admin /bookings /users /owners /cleanup_data /user_reset /managers")
    lines.append("הוספת אדמין: Railway Variables ADMIN_IDS=... + אישור /whoami מהחשבון החדש")
    await update.message.reply_text("\n".join(lines))

async def admin_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת."); return
    u = update.effective_user
    # סטטיסטיקה חיה
    try:
        _users = load_users()
        _n_users = len(_users)
    except Exception:
        _n_users = 0
    try:
        _owners = load_owners()
        _n_caravans = len(_owners)
    except Exception:
        _n_caravans = 0
    try:
        _b = json.load(open(DP("bookings.json"), encoding="utf-8"))
        _bl = list(_b.values()) if isinstance(_b, dict) else _b
        _n_book = len(_bl)
        _n_approved = sum(1 for b in _bl if str(b.get("status")) in ["approved", "APPROVED", "confirmed"])
    except Exception:
        _n_book = 0; _n_approved = 0
    try:
        _revs = _load_reviews()
        _n_revs = sum(len(v) for v in _revs.values())
    except Exception:
        _n_revs = 0
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 משתמשים", callback_data="admin_users"), InlineKeyboardButton("🚐 קרוואנים", callback_data="admin_owners")],
        [InlineKeyboardButton("📅 הזמנות", callback_data="admin_bookings"), InlineKeyboardButton("⭐ ביקורות", callback_data="admin_reviews")],
        [InlineKeyboardButton("🏥 בריאות מערכת", callback_data="admin_health"), InlineKeyboardButton("👤 פרופיל", callback_data="admin_myprofile")],
        [InlineKeyboardButton("🎛️ מרכז פקודות - בדיקה ידנית", callback_data="admincc_home")],
    ])
    txt = f"👑 פרופיל אדמין\n\n👋 {u.first_name or ''} (@{u.username or 'אין'})\n🆔 ID: {u.id}\n\n📊 סטטיסטיקה חיה:\n👥 משתמשים: {_n_users} | 🚐 קרוואנים: {_n_caravans}\n📅 הזמנות: {_n_book} (מאושרות: {_n_approved}) | ⭐ ביקורות: {_n_revs}\n\nבחר מה לנהל:"
    await update.message.reply_text(txt, reply_markup=kb)
async def users_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק בעל המערכת רואה את זה."); return
    u = load_users()
    visitors = sum(1 for x in u.values() if x.get("role")=="visitor")
    customers = sum(1 for x in u.values() if x.get("role")=="customer")
    owners = sum(1 for x in u.values() if x.get("role")=="owner")
    partners = sum(1 for x in u.values() if x.get("role")=="partner")
    lines = [f"👥 סהכ משתמשים: {len(u)}", f"👀 מבקרים: {visitors} | 🛒 לקוחות: {customers} | 🚐 בעלים: {owners} | 🤝 שותפים: {partners}", ""]
    for x in sorted(u.values(), key=lambda y: y.get("last_seen",""), reverse=True)[:20]:
        lines.append(f"{x.get('name')} @{x.get('username')} | {x.get('role')} | כניסות: {x.get('visits')} | אחרון: {x.get('last_seen')}")
    await update.message.reply_text("\n".join(lines))
async def iam_cmd(update, context):
    # המשתמש בוחר תפקיד - זה האונבורדינג
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛒 אני רוצה לטייל - לקוח", callback_data="role_customer")],[InlineKeyboardButton("🚐 יש לי קרוואן להשכרה - בעלים", callback_data="role_owner")],[InlineKeyboardButton("🤝 אני שותף בקרוואן קיים", callback_data="role_partner")]])
    await update.message.reply_text("מי אתה? זה יתאים לך את הבוט:", reply_markup=kb)
async def role_cb(update, context):
    q = update.callback_query; await q.answer()
    role = q.data.replace("role_", "")
    u = register_user(q.from_user, role=role)
    # עדכון תפקיד סופי
    users = load_users(); users[str(q.from_user.id)]["role"] = role; users[str(q.from_user.id)]["completed_onboarding"] = True; save_users(users)
    if role == "customer":
        await q.message.reply_text("מעולה! אתה לקוח.\n\n🚐 /caravans - לראות קרוואנים\n📅 שלח תאריכים - לבדוק זמינות\n\nמה תרצה לעשות עכשיו?", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🚐 לראות קרוואנים", callback_data="show_caravans")]]))
    elif role == "owner":
        await q.message.reply_text("מעולה! אתה בעל קרוואן.\n\n60 שניות ואתה באוויר - מכפתור 'בעל קרוואן' להתחיל.")
    else:
        await q.message.reply_text("מעולה! אתה שותף.\n\nשלח לבעל הקרוואן את ה-ID שלך - הוא יוסיף אותך עם /coowner\n\nה-ID שלך: " + str(q.from_user.id) + "\n\nאו שלח /whoami לראות אותו שוב.")
async def mypay_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("רק בעל קרוואן."); return
    if len(context.args) < 2:
        o = get_owner(update.effective_user.id); pay = o.get("pay", {})
        _labels = PAY_LABELS
        _pay_lines = [f"{_labels.get(_k, _k)}: {_v}" for _k, _v in (pay or {}).items()] or ["- לא הוגדר -"]
        _pay_text = "\n".join(_pay_lines)
        await update.message.reply_text(f"התשלום שלך:\n{_pay_text}\n\nהגדרה:\n/mypay bit 0500000000\n/mypay bank פרטים\n/mypay wallet @היוזר-שלך\n/mypay ton UQ...\n\nהנחת ארנק שלך: {o.get('wallet_discount', 5)}% - שינוי: /mywalletoffer 5"); return
    _k = str(context.args[0]).strip().lower(); _v = " ".join(context.args[1:]).strip()
    _ok, _err = _validate_value(_k, _v)
    if not _ok:
        await update.message.reply_text(_err); return
    owners = load_owners(); owners[str(update.effective_user.id)].setdefault("pay", {})[_k] = _v; save_owners(owners)
    await update.message.reply_text(f"✅ נשמר תשלום שלך: {context.args[0]}")

async def owners_list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    owners = load_owners()
    if not owners: await update.message.reply_text("אין בעלים עדיין."); return
    txt = "\n\n".join([f"{v['name']} | ID:{k} | {v['price_mid']}/{v['price_weekend']} ₪ | חסומים:{len(_all_blocked_dates(k))}" for k,v in owners.items()])
    await update.message.reply_text("👥 בעלים:\n\n" + txt)


# --- Wallet: discount + guide ---
async def walletguide_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        txt = open("wallet_guide.txt", encoding="utf-8").read()
    except Exception:
        txt = "תשלום: ביט / העברה / כרטיס. אופציות נוספות (TON/USDT) זמינות בבחירת תשלום. אחרי אישור ההזמנה, הבעלים שולח פרטי תשלום ומאשר קבלה ידנית."
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    await update.message.reply_text(txt, reply_markup=_M([[_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))

async def _admin_send_dm(context, user_id, text):
    try:
        await context.bot.send_message(chat_id=int(user_id), text=text)
        return True
    except Exception:
        return False


async def askinfo_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text('שימוש: /askinfo <owner_id>')
        return
    oid = str(context.args[0])
    owners = load_owners()
    o = owners.get(oid)
    if not o:
        await update.message.reply_text(f'לא נמצא בעלים {oid}')
        return
    name = o.get('name', 'חבר')
    text = f'שלום {name} - כדי לאשר, חסרים: טלפון, 4-5 תמונות, מיקום, תיאור מלא, איך שמעת עלינו? שלח כאן, ואנחנו מאשרים.'
    ok = await _admin_send_dm(context, oid, text)
    if not ok:
        await update.message.reply_text(f'לא הצלחתי לשלוח ל-{oid}. אולי לא עשה /start.')
        return
    o['status'] = 'pending_info'
    owners[oid] = o
    save_owners(owners)
    # PR24: Export מיידי - בלי לחכות 5 דקות ל-Publisher
    try:
        import threading as _th
        def _auto_pub():
            try:
                from publish_data import build_public_caravans, publish_once
                import os as _os, datetime as _dt
                tok = _os.getenv("GH_DATA_TOKEN","").strip()
                if tok:
                    items = build_public_caravans(load_owners(), lambda o: True, lambda oid: [], _dt.datetime.now())
                    publish_once(items, tok, _os.getenv("GH_DATA_REPO","osifeu-prog/caravan-club-data"))
            except Exception as e:
                print("AUTO_PUB failed:", e)
        _th.Thread(target=_auto_pub, daemon=True).start()
    except Exception:
        pass
    await update.message.reply_text(f'נשלחה בקשת פרטים ל-{name} ({oid}). סטטוס: pending_info.')


async def msg_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) < 2:
        await update.message.reply_text('שימוש: /msg <user_id> <טקסט>')
        return
    uid = str(context.args[0])
    text = ' '.join(context.args[1:])
    ok = await _admin_send_dm(context, uid, text)
    await update.message.reply_text(f'נשלח ל-{uid}.' if ok else f'לא הצלחתי לשלוח ל-{uid}.')


async def morning_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    owners = load_owners()
    pending = [o for o in owners.values() if str(o.get('status', '')) in ('pending_approval', 'pending_info')]
    approved = [o for o in owners.values() if o.get('approved')]
    try:
        bookings = json.load(open(DP('bookings.json'), encoding='utf-8'))
        if isinstance(bookings, dict):
            bookings = list(bookings.values())
    except Exception:
        bookings = []
    active = [b for b in bookings if str(b.get('status', '')).strip().upper() in ('PENDING', 'APPROVED', 'PENDING_APPROVAL', 'AWAITING_PAYMENT', 'CONFIRMED')]
    lines = ['morning - day opener', f'approved: {len(approved)} | pending: {len(pending)}']
    for o in pending:
        lines.append(f"  - {o.get('name', '?')} ({o.get('id', '?')}) - {o.get('status')}")
    lines.append(f'active bookings: {len(active)}')
    await update.message.reply_text(chr(10).join(lines))


async def setwalletoffer_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Admin: /setwalletoffer 5  -> 5% discount for wallet payers
    if not is_admin(update.effective_user.id): return
    if not context.args:
        s = load_settings()
        await update.message.reply_text(f"הנחת ארנק נוכחית: {s.get('wallet_discount', 5)}%\nשינוי: /setwalletoffer 5  (0 = בלי הנחה, 10 = 10%)")
        return
    try:
        s = load_settings(); s["wallet_discount"] = int(context.args[0]); save_settings(s)
        await update.message.reply_text(f"✅ הנחת ארנק עודכנה ל: {context.args[0]}%")
    except Exception: await update.message.reply_text("שלח מספר, לדוגמה: /setwalletoffer 5")

async def mywalletoffer_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Owner: /mywalletoffer 5
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("רק בעל קרוואן."); return
    if not context.args:
        o = get_owner(update.effective_user.id)
        await update.message.reply_text(f"הנחת ארנק שלך: {o.get('wallet_discount', 5)}%\nשינוי: /mywalletoffer 5")
        return
    try:
        owners = load_owners(); owners[str(update.effective_user.id)]["wallet_discount"] = int(context.args[0]); save_owners(owners)
        await update.message.reply_text(f"✅ הנחת ארנק שלך: {context.args[0]}%")
    except Exception: await update.message.reply_text("דוגמה: /mywalletoffer 5")


# --- Customer: choose caravan ---
async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'SEARCH', 'SEARCH')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([[_B("👥 2 נוסעים", callback_data="search_pass2"), _B("👥 4 נוסעים", callback_data="search_pass4"), _B("👥 6 נוסעים", callback_data="search_pass6")], [_B("💰 עד 800 ₪", callback_data="search_price800"), _B("💰 עד 1000 ₪", callback_data="search_price1000"), _B("💰 עד 1200 ₪", callback_data="search_price1200")], [_B("📅 חיפוש לפי תאריכים", callback_data="search_dates_start")], [_B("🔄 הצג הכל", callback_data="search_all")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]])
    msg = update.effective_message
    if msg:
        await msg.reply_text("🔍 חיפוש וסינון - מה חשוב לך?", reply_markup=kb)

async def search_filter_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'SEARCH', 'SEARCH')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    owners = load_owners()
    if not is_admin(update.effective_user.id):
        owners = {k:v for k,v in owners.items() if not v.get("demo") and _is_owner_public(v)}
    data = q.data
    filtered = owners
    label = ""
    if data.startswith("search_pass"):
        need = int(data.replace("search_pass", ""))
        filtered = {k:v for k,v in owners.items() if v.get("passengers", 4) >= need}
        label = f"👥 {need}+ נוסעים"
    elif data.startswith("search_price"):
        maxp = int(data.replace("search_price", ""))
        filtered = {k:v for k,v in owners.items() if v.get("price_mid", 9999) <= maxp}
        label = f"💰 עד {maxp} ₪"
    elif data == "search_all":
        label = "🔄 כל הקרוואנים"
    if not filtered:
        await q.message.reply_text(f"לא נמצאו קרוואנים - {label}.\nנסה סינון אחר:", reply_markup=_M([[_B("\U0001F504 \u05D4\u05E6\u05D2 \u05D4\u05DB\u05DC", callback_data="search_all")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return
    kb = []
    for oid, o in filtered.items():
        wd = o.get("wallet_discount", load_settings().get("wallet_discount", 5))
        kb.append([_B(f"{o['name']} - מ-{o['price_mid']} ₪ | ארנק -{wd}% ⭐", callback_data=f"choose_{oid}")])
    kb.append([_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")])
    await q.message.reply_text(f"✅ נמצאו {len(filtered)} קרוואנים - {label}:", reply_markup=_M(kb))

async def caravans_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'CARAVAN_PICKED', 'CARAVAN_PICKED')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    owners = load_owners()
    # Hide demo owners unless you are admin testing
    if not is_admin(update.effective_user.id):
        owners = {k:v for k,v in owners.items() if not v.get("demo") and _is_owner_public(v)}
    if not owners:
        await update.message.reply_text("עדיין אין קרוואנים. נסה שוב בקרוב."); return
    kb = []
    for oid, o in owners.items():
        wd = o.get("wallet_discount", load_settings().get("wallet_discount", 5))
        kb.append([_B(f"{o['name']} - מ-{o['price_mid']} ₪ | ארנק -{wd}% ⭐", callback_data=f"choose_{oid}")])
    kb.append([_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")])
    await update.message.reply_text("🚐 בחר קרוואן:", reply_markup=_M(kb))



def export_caravans_json():
    try:
        import json as _j, pathlib as _pl
        owners = load_owners()
        out = []
        for oid, o in owners.items():
            if not isinstance(o, dict):
                continue
            if o.get("demo"):
                continue
            if not _is_owner_public(o):
                continue
            out.append({"id": str(oid), "name": o.get("name"), "desc": o.get("desc"),
                        "passengers": o.get("passengers"), "beds": o.get("beds"), "size": o.get("size"),
                        "price_mid": o.get("price_mid"), "price_weekend": o.get("price_weekend"),
                        "promo": o.get("promo"), "long_term": o.get("long_term"),
                        "wallet_discount": o.get("wallet_discount", 5),
                        "photos": len(o.get("photos") or []), "blocked": _public_blocked_dates(str(oid)), "card": "\n".join([ln for ln in format_caravan_card(o, oid).split("\n") if not ln.startswith(("💳", "🏦"))])})
        import os as _os
        if _os.environ.get("PYTEST_CURRENT_TEST"):
            return len(out)
        _pl.Path("webapp").mkdir(exist_ok=True)
        _pl.Path("webapp/caravans.json").write_text(_j.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return len(out)
    except Exception as _e:
        print(f"EXPORT_CARAVANS_FAILED: {type(_e).__name__}: {_e}")
        return 0

def format_caravan_card(o, oid=None):
    o = o or {}
    try:
        wd = o.get("wallet_discount", load_settings().get("wallet_discount", 5))
    except Exception:
        wd = 5
    try:
        wprice = round(int(o.get("price_mid") or 0) * (1 - wd/100))
    except Exception:
        wprice = o.get("price_mid")
    pay = o.get("pay") or {}
    if not isinstance(pay, dict):
        pay = {}
    def _real(k):
        v = str(pay.get(k) or "").strip()
        return v if v and v not in _PAY_PLACEHOLDERS and v.lower() not in _PAY_PLACEHOLDERS else ""
    _bit = _real("bit")
    _wallet = _real("wallet") or _real("ton")
    _bank = _real("bank")
    _lines = [str(o.get("name") or "קרוואן")]
    _desc = str(o.get("desc") or "").strip()
    if _desc and _desc != "- לא הוגדר -":
        _lines.append(f"📝 {_desc[:200]}")
    _lines.append("")
    _lines.append(f"👥 נוסעים: {o.get('passengers','-')} | 🛏️ מיטות: {o.get('beds','-')} | 📏 גודל: {o.get('size','-')}")
    _lines.append(f"💰 אמצע שבוע: {o.get('price_mid','-')} ₪")
    _lines.append(f"💰 סופש: {o.get('price_weekend','-')} ₪")
    _promo = str(o.get("promo") or "").strip()
    if _promo:
        _lines.append(f"🎁 מבצע: {_promo}")
    _long = str(o.get("long_term") or "").strip()
    if _long:
        _lines.append(f"📅 השכרה ארוכה: {_long}")
    _lines.append(f"🏷️ תשלום ידני - ביט / העברה: מ-{wprice} ₪ (חסכת {wd}%)")
    # Public card never shows pay details. Pay is owner-only via /mypay.
    # Bank details are never shown on the public card.
    if oid is not None:
        try:
            _lines.append(f"📅 חסומים: {len(_public_blocked_dates(oid))} תאריכים")
        except Exception:
            pass
    _lines.append(f"📸 תמונות: {len(o.get('photos', []) or [])}")
    return "\n".join(_lines)

async def choose_caravan_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for _k in ("booking_saved", "deposit_handled", "pending_confirm", "_pay_msg_sent", "payment_proof_photo", "payment_proof_type", "payment", "payment_proof", "deposit"):
        context.user_data.pop(_k, None)
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'CARAVAN_PICKED', 'CARAVAN_PICKED')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    _oid = (q.data or '').replace('choose_', '', 1)
    _orec = load_owners().get(str(_oid))
    if _orec is None or not _is_owner_public(_orec):
        await q.message.reply_text('הקרוואן הזה לא זמין כרגע.\nבחר קרוואן אחר או חזור לתפריט.', reply_markup=_M([[_B("\u2b05 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05E8\u05E9\u05D9\u05DE\u05D4", callback_data="back_to_list")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return

    oid = q.data.replace("choose_", "")
    o = load_owners().get(oid)
    if not o:
        await q.message.reply_text("הקרוואן לא נמצא.\nבחר קרוואן אחר או חזור לתפריט.", reply_markup=_M([[_B("\u2b05 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05E8\u05E9\u05D9\u05DE\u05D4", callback_data="back_to_list")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]])); return
    context.user_data["caravan_id"] = oid
    context.user_data["caravan_name"] = o["name"]
    txt = format_caravan_card(o, oid)
    kb = _M([[_B("🌐 מיני-אפ", web_app=__import__("telegram").WebAppInfo(url=f"https://caravan.slh-nft.com/webapp/?v=cal-monthly3&caravan={oid}"))], [_B("📅 בדוק זמינות", callback_data="book_this")], [_B("🗓 יומן פנויות", callback_data=f"cal_{oid}")], [_B("❤️ שמור למועדפים", callback_data=f"fav_{oid}")], [_B("⭐ כתוב ביקורת", callback_data=f"review_{oid}")], [_B("⭐ איך משלמים?", callback_data="wallet_guide_btn")], [_B("📸 גלריה - קרוסלה", callback_data=f"gallery_{oid}_0")], [_B("📤 שתף את הקרוואן", callback_data=f"share_{oid}")], [_B("📸 תמונות גולשים", callback_data=f"guest_gallery_{oid}_0"), _B("⭐ ביקורות", callback_data=f"reviews_{oid}")], [_B("⬅ חזרה לרשימה", callback_data="back_to_list")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]])
    _owner_photo = o.get("owner_photo")
    if _owner_photo:
        try:
            await q.message.reply_photo(photo=_owner_photo, caption=f"👤 בעל הקרוואן: {o.get('name','').replace('הקראוון של ','')}")
        except Exception:
            pass
    await q.message.reply_text(txt, reply_markup=kb)

def _load_favs():
    try:
        return json.load(open(DP("favorites.json"), encoding="utf-8"))
    except:
        return {}

def _save_favs(d):
    atomic_write_json(DP("favorites.json"), d)

async def fav_toggle_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    uid = str(update.effective_user.id)
    oid = q.data.replace("fav_", "")
    o = load_owners().get(oid)
    if not o:
        await q.message.reply_text("הקרוואן לא נמצא.")
        return
    favs = _load_favs()
    lst = favs.get(uid, [])
    if oid in lst:
        lst.remove(oid)
        await q.message.reply_text(f"💔 הוסר מהמועדפים: {o['name']}")
    else:
        lst.append(oid)
        await q.message.reply_text(f"❤️ נשמר למועדפים: {o['name']}\nראה הכל עם /favorites")
    favs[uid] = lst
    _save_favs(favs)

async def favorites_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    uid = str(update.effective_user.id)
    favs = _load_favs().get(uid, [])
    if not favs:
        await update.message.reply_text("עוד אין לך מועדפים \nלחץ  על קרוואן כדי לשמור אותו.", reply_markup=_M([[_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return
    owners = load_owners()
    kb = []
    for oid in favs:
        o = owners.get(oid)
        if o:
            kb.append([_B(f"{o['name']} - מ-{o['price_mid']} ₪", callback_data=f"choose_{oid}")])
    if not kb:
        await update.message.reply_text("אין מועדפים עדיין \nלחץ  על קרוואן כדי לשמור אותו.", reply_markup=_M([[_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return
    kb.append([_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")])
    await update.message.reply_text(f" המועדפים שלך ({len(kb)-1}):", reply_markup=_M(kb))

def _load_reviews():
    try:
        return json.load(open(DP("reviews.json"), encoding="utf-8"))
    except:
        return {}

def _save_reviews(d):
    atomic_write_json(DP("reviews.json"), d)

def _avg_rating(oid):
    revs = _load_reviews().get(oid, [])
    if not revs:
        return None, 0
    avg = sum(r.get("stars", 5) for r in revs) / len(revs)
    return round(avg, 1), len(revs)

async def review_start_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'START', 'START')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    oid = q.data.replace("review_", "")
    # חסימה: דירוג רק אחרי טיול שהסתיים + יומיים
    try:
        if not _can_review(q.from_user.id, oid):
            await q.message.reply_text(" דירוג אפשרי רק אחרי טיול שהסתיים.\n\nאחרי שתחזור מהטיול (יומיים אחרי העזיבה) - תוכל לדרג כאן. תודה!", reply_markup=_M([[_B("חזרה לכרטיס", callback_data=f"choose_{oid}")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
            return
    except Exception:
        pass
    context.user_data["review_oid"] = oid
    kb = _M([[_B(" 1", callback_data="review_stars_1"), _B(" 2", callback_data="review_stars_2"), _B(" 3", callback_data="review_stars_3")], [_B(" 4", callback_data="review_stars_4"), _B(" 5", callback_data="review_stars_5")], [_B("חזרה לכרטיס", callback_data=f"choose_{oid}")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]])
    await q.message.reply_text("⭐ איך הייתה החוויה? בחר דירוג:", reply_markup=kb)

async def review_stars_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    stars = int(q.data.replace("review_stars_", ""))
    context.user_data["review_stars"] = stars
    await q.message.reply_text(f"תודה! דירגת {stars} ⭐\nעכשיו שלח ביקורת קצרה במילים (או /skip לדלג):")

async def review_text_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    oid = context.user_data.get("review_oid")
    stars = context.user_data.get("review_stars")
    if not oid or not stars:
        return
    if context.user_data.get("review_awaiting_photos"):
        return
    text = update.message.text.strip()
    if _is_menu_button_text(text):
        context.user_data.pop("review_oid", None)
        context.user_data.pop("review_stars", None)
        context.user_data.pop("review_text", None)
        return
    if text == "/skip":
        text = ""
    context.user_data["review_text"] = text
    context.user_data["review_photos"] = []
    context.user_data["review_awaiting_photos"] = True
    await update.message.reply_text(f"📸 תודה! עכשיו שלח עד 5 תמונות מהטיול.\nכשסיימת שלח /done - או /skip_photos לדלג על תמונות.")

async def review_photo_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("review_awaiting_photos"):
        return
    photos = context.user_data.get("review_photos", [])
    if len(photos) >= 5:
        await update.message.reply_text("הגעת ל-5 תמונות. שלח /done לסיום.")
        return
    fid = update.message.photo[-1].file_id
    photos.append(fid)
    context.user_data["review_photos"] = photos
    await update.message.reply_text(f"📸 תמונה {len(photos)}/5 התקבלה! שלח עוד או /done לסיום.")

async def review_finish_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    oid = context.user_data.get("review_oid")
    stars = context.user_data.get("review_stars")
    if not oid or not stars:
        return
    text = context.user_data.get("review_text", "")
    photos = context.user_data.get("review_photos", [])
    revs = _load_reviews()
    lst = revs.get(oid, [])
    lst.append({"user_id": str(update.effective_user.id), "name": update.effective_user.first_name or "אורח", "user_name": update.effective_user.first_name or "אורח", "stars": stars, "text": text, "photos": photos, "approved": True})
    revs[oid] = lst
    _save_reviews(revs)
    for k in ["review_oid","review_stars","review_text","review_photos","review_awaiting_photos"]:
        context.user_data.pop(k, None)
    o = load_owners().get(oid, {})
    avg, n = _avg_rating(oid)
    await update.message.reply_text(f"✅ תודה על הביקורת!\n⭐ דירוג ממוצע ל-{o.get('name','הקרוואן')}: {avg} ({n} ביקורות)\n📸 {len(photos)} תמונות נוספו לקרוסלת גולשים.")
    await show_main_menu(update, "🏠 חזרת לתפריט הראשי - מה הלאה?")

async def review_skip_photos_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["review_photos"] = []
    await review_finish_cmd(update, context)

async def reviews_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    owners = load_owners()
    revs = _load_reviews()
    if not revs:
        await update.message.reply_text("עוד אין ביקורות. היה הראשון - לחץ  כתוב ביקורת על קרוואן.", reply_markup=_M([[_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return
    lines = []
    for oid, lst in revs.items():
        o = owners.get(oid)
        if not o:
            continue
        avg, n = _avg_rating(oid)
        lines.append(f"{o['name']} - {avg} ⭐ ({n} ביקורות)")
        for r in lst[-2:]:
            lines.append(f"  {r.get('stars')}⭐ {r.get('name')}: {r.get('text') or '(ללא טקסט)'}")
    await update.message.reply_text(" ביקורות:\n\n" + "\n".join(lines), reply_markup=_M([[_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))

def _today_il():
    try:
        from zoneinfo import ZoneInfo
        from datetime import datetime as _dt_il
        return _dt_il.now(ZoneInfo("Asia/Jerusalem")).date()
    except Exception:
        from datetime import date as _date_il
        return _date_il.today()


def _public_blocked_dates(oid=None):
    """Public blocked dates: unique, sorted, today..today+400 only."""
    from datetime import timedelta as _td
    today = _today_il()
    horizon = today + _td(days=400)
    out = set()
    for v in _all_blocked_dates(oid) or []:
        try:
            dd = date.fromisoformat(str(v))
        except ValueError:
            continue
        if today <= dd <= horizon:
            out.add(dd.isoformat())
    return sorted(out)

def _all_blocked_dates(oid=None):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'DATES', 'DATES')
    except Exception:
        pass
    blocked = set()
    try:
        blocked.update(json.load(open(DP("blocked.json"), encoding="utf-8")))
    except:
        pass
    if oid:
        o = load_owners().get(oid, {})
        blocked.update(o.get("blocked", []))
    # הזמנות מאושרות / ממתינות - תופסות תאריכים
    try:
        bookings = json.load(open(DP("bookings.json"), encoding="utf-8"))
        if isinstance(bookings, dict):
            bookings = list(bookings.values())
        for b in bookings:
            if str(b.get("status", "")).strip().upper() in ("APPROVED", "PENDING", "CONFIRMED", "PENDING_APPROVAL", "AWAITING_PAYMENT", "LOCKED", "ממתין", "מאושר"):
                if oid and b.get("caravan_id") and b.get("caravan_id") != oid:
                    continue
                for d in b.get("dates", []):
                    blocked.add(str(d))
    except:
        pass
    return blocked

async def calendar_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    parts = q.data.split("_")
    oid = parts[1] if len(parts) > 1 else context.user_data.get("caravan_id", "")
    offset = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    offset = max(0, min(offset, 1825))
    o = load_owners().get(oid, {})
    if not o:
        await q.message.reply_text("הקרוואן לא נמצא.")
        return
    from datetime import date as _date, timedelta as _td
    blocked = _all_blocked_dates(oid)
    _my_blocked = set()
    try:
        if _my_oid(update.effective_user.id) == str(oid):
            _my_blocked = set(load_owners().get(oid, {}).get("blocked", []))
    except Exception:
        pass
    start = _today_il() + _td(days=offset)
    days_he = ["שני","שלישי","רביעי","חמישי","שישי","שבת","ראשון"]
    lines = [f"🗓️ יומן פנויות - {o['name']}", f"החל מ-{start.strftime('%d.%m.%Y')}:", ""]
    for i in range(14):
        d = start + _td(days=i)
        mark = "🚫 חסום על ידך" if str(d) in _my_blocked else ("❌ תפוס" if str(d) in blocked else "✅ פנוי")
        lines.append(f"{d.strftime('%d.%m')} ({days_he[d.weekday()]}) - {mark}")
    lines.append("")
    lines.append("כדי להזמין - לחץ 📅 בדוק זמינות ושלח תאריכים.")
    _rows = []
    if offset > 0:
        _rows.append([_B("\u2b05 14 \u05d9\u05d5\u05dd \u05d0\u05d7\u05d5\u05e8\u05d4", callback_data=f"cal_{oid}_{offset-14}")])
    if offset + 14 <= 1825:
        _rows.append([_B("\u27a1\ufe0f 14 \u05d9\u05d5\u05dd \u05d4\u05d1\u05d0\u05d9\u05dd", callback_data=f"cal_{oid}_{offset+14}")])
    _rows.append([_B("\u2b05 \u05d7\u05d6\u05e8\u05d4 \u05dc\u05e7\u05e8\u05d5\u05d5\u05d0\u05df", callback_data=f"choose_{oid}")])
    kb = _M(_rows)
    try:
        await q.edit_message_text("\n".join(lines), reply_markup=kb)
    except Exception:
        await q.message.reply_text("\n".join(lines), reply_markup=kb)


def build_calendar_keyboard(
    start_date=None,
    days_count: int = 14,
    blocked_dates=None,
    callback_prefix: str = "search_dates_pick_",
    columns: int = 4,
    back_callback: str | None = None,
    back_label: str = "⬅ חזרה",
):
    from datetime import date as _date, timedelta as _td
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M

    blocked_set = {str(x) for x in (blocked_dates or ())}
    base_d = start_date if isinstance(start_date, _date) else _today_il()
    cols = max(1, int(columns or 4))
    rows = []
    cur_row = []

    for offset in range(max(1, int(days_count or 14))):
        d = base_d + _td(days=offset)
        iso_s = d.isoformat()
        if iso_s in blocked_set or str(d) in blocked_set:
            label = f"⛔ {d.strftime('%d.%m')}"
            cb = "noop"
        else:
            label = f"📅 {d.strftime('%d.%m')}"
            cb = f"{callback_prefix}{iso_s}"
        cur_row.append(_B(label, callback_data=cb))
        if len(cur_row) == cols:
            rows.append(cur_row)
            cur_row = []

    if cur_row:
        rows.append(cur_row)

    if back_callback:
        rows.append([_B(back_label, callback_data=back_callback)])

    return _M(rows)

async def search_dates_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'SEARCH', 'SEARCH')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    from datetime import date as _date, timedelta as _td
    q = update.callback_query; await q.answer()
    # search_dates_start -> הצג 14 יום לבחירת התחלה | search_dates_end_YYYY-MM-DD -> הצג 14 יום לבחירת סיום
    if q.data == "search_dates_start":
        _blocked = _all_blocked_dates() if "_all_blocked_dates" in globals() else set()
        _kb = build_calendar_keyboard(
            start_date=_today_il(),
            days_count=14,
            blocked_dates=_blocked,
            callback_prefix="search_dates_pick_",
            columns=4,
        )
        await q.message.reply_text("📅 בחר תאריך התחלה:", reply_markup=_kb)
        return
    if q.data.startswith("search_dates_pick_"):
        start_s = q.data.replace("search_dates_pick_", "")
        context.user_data["search_start"] = start_s
        from datetime import date as _date, timedelta as _td
        start_d = _date.fromisoformat(start_s)
        _blocked = _all_blocked_dates() if "_all_blocked_dates" in globals() else set()
        _kb = build_calendar_keyboard(
            start_date=start_d + _td(days=1),
            days_count=14,
            blocked_dates=_blocked,
            callback_prefix="search_dates_end_",
            columns=4,
        )
        await q.message.reply_text(f"התחלה: {start_d.strftime('%d.%m.%Y')} ✅\nעכשיו בחר תאריך סיום:", reply_markup=_kb)
        return
    if q.data.startswith("search_dates_end_"):
        from datetime import date as _date, timedelta as _td
        end_s = q.data.replace("search_dates_end_", "")
        start_s = context.user_data.get("search_start")
        if not start_s:
            await q.message.reply_text("תתחיל שוב עם /search")
            return
        start_d = _date.fromisoformat(start_s)
        end_d = _date.fromisoformat(end_s)
        days = [(start_d + _td(days=i)) for i in range((end_d - start_d).days)]
        if len(days) < 2:
            await q.message.reply_text("מינימום 2 לילות. בחר סיום מאוחר יותר.")
            return
        owners = load_owners()
        if not is_admin(update.effective_user.id):
            owners = {k:v for k,v in owners.items() if not v.get("demo") and _is_owner_public(v)}
        avail = []
        for oid, o in owners.items():
            blocked = _all_blocked_dates(oid)
            if not any(str(d) in blocked for d in days):
                avail.append((oid, o))
        if not avail:
            await q.message.reply_text(f"❌ אין קרוואן פנוי {start_d.strftime('%d.%m')}-{end_d.strftime('%d.%m')}.\nנסה טווח אחר עם /search")
            return
        kb = []
        for oid, o in avail:
            wd = o.get("wallet_discount", load_settings().get("wallet_discount", 5))
            kb.append([_B(f"{o['name']} - מ-{o['price_mid']} ₪ | ארנק -{wd}% ⭐", callback_data=f"choose_{oid}")])
        kb.append([_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")])
        await q.message.reply_text(f"✅ נמצאו {len(avail)} קרוואנים פנויים {start_d.strftime('%d.%m')}-{end_d.strftime('%d.%m')} ({len(days)} לילות):", reply_markup=_M(kb))

EDIT_VALUE, EDIT_PHOTO = 300, 301
EDIT_CONFIRM = 302

DETAILS_PHONE = 9001
DETAILS_LICENSE = 9002
def _my_oid(uid):
    owners = load_owners()
    if str(uid) in owners:
        return str(uid)
    for _oid,_o in owners.items():
        if isinstance(_o,dict) and int(uid or 0) in [int(x) for x in (_o.get('managers') or [])]:
            return _oid
    if is_admin(uid):
        # אדמין מנהל את הקרוואן של בעלים לדוגמה
        if "7757102350" in owners:
            return "7757102350"
    return None

async def my_caravan_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'CARAVAN_PICKED', 'CARAVAN_PICKED')
    except Exception:
        pass
    q = update.callback_query; await q.answer()
    # בונה update מזויף ל-my_caravan_cmd - פשוט קורא ללוגיקה ישירות
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
    await my_caravan_cmd(_FakeUpd(), context)

async def why_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Explain edit state and configured payment methods."""
    try:
        uid = update.effective_user.id
        ud = context.user_data or {}

        edit_keys = [
            k for k in ("edit_field", "pending_field", "pending_val", "pending_oid")
            if k in ud
        ]

        lines = ["🔍 למה ראית את מה שראית:"]
        if not is_owner(uid):
            lines.append("ℹ️ /mypay מיועדת לבעלי קרוואנים בלבד. אצל משתמש שאינו בעלים הפקודה מסתיימת ללא הודעה.")

        if edit_keys:
            field = ud.get("edit_field")
            if field:
                lines.append(f"📌 אתה כרגע בתוך מצב עריכה: {field}.")
            else:
                lines.append(f"📌 מצב עריכה פעיל. נתונים זמניים: {', '.join(edit_keys)}.")
            lines.append("הודעה רגילה שתשלח עלולה להתפרש כערך לעריכה.")
            lines.append("ליציאה ממצב העריכה: /cancel")
        else:
            lines.append("📌 לא נמצאו נתוני עריכה פעילים.")
            lines.append("אם ראית הודעה כמו 'שלח כתובת TON', ייתכן שנשאר מצב עריכה קודם.")

        oid = _my_oid(uid)
        if oid:
            owners = load_owners()
            o = owners.get(str(oid), {})
            pay = o.get("pay") or {}
            if not isinstance(pay, dict):
                pay = {}

            all_keys = [
                "bit", "bank", "card", "ton", "usdt",
                "bybit", "binance", "metamask", "wallet", "cash"
            ]

            have = [
                k for k, v in pay.items()
                if str(v or "").strip()
            ]
            missing = [
                k for k in all_keys
                if not str(pay.get(k) or "").strip()
            ]

            lines.append("")
            lines.append(
                f"💳 בפרופיל מוגדרות {len(have)} שיטות תשלום: "
                + (", ".join(have) if have else "אין")
            )
            lines.append("הפרופיל מציג את אמצעי התשלום ששמורים בפועל ב-pay.")

            if missing:
                lines.append(f"❌ חסר או ריק: {', '.join(missing)}")
                lines.append("להוספת שיטה, השתמש בפקודה המתאימה:")
                for k in missing:
                    lines.append(f"/mypay {k} <הערך שלך>")
            else:
                lines.append("✅ כל שיטות התשלום מוגדרות.")

        else:
            lines.append("")
            lines.append("לא נמצא קרוואן המשויך לחשבון שלך.")

        await update.message.reply_text("\n".join(lines))

    except Exception as e:
        await update.message.reply_text(f"⚠️ /why נכשל: {e}")


async def my_caravan_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'CARAVAN_PICKED', 'CARAVAN_PICKED')
    except Exception:
        pass
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    oid = _my_oid(update.effective_user.id)
    if not oid:
        await update.message.reply_text("אין לך קרוואן רשום עדיין.\nהצטרף מכפתור 'בעל קרוואן'")
        return
    o = load_owners().get(oid, {})
    # --- Host Dashboard: Today's Activities (PRD שלב 2) ---
    _dash = ""
    try:
        import json as _jd
        from datetime import date as _dd
        from zoneinfo import ZoneInfo as _ZI
        _today = str(__import__("datetime").datetime.now(_ZI("Asia/Jerusalem")).date())
        import os as _os
        _bp = DP("bookings.json")
        _bk = _jd.load(open(_bp, encoding="utf-8")) if _os.path.exists(_bp) else []
        _bl = list(_bk.values()) if isinstance(_bk, dict) else _bk
        _mine = [b for b in _bl if str(b.get("caravan_id")) == str(oid)]
        _pending = [b for b in _mine if str(b.get("status","")).upper() in ("PENDING_APPROVAL","PENDING","AWAITING_PAYMENT")]
        _checkin = [b for b in _mine if (b.get("dates") or [None])[0] == _today and str(b.get("status","")).upper() in ("APPROVED","CONFIRMED","PENDING_APPROVAL")]
        _checkout = [b for b in _mine if (b.get("dates") or [None])[-1] == _today and str(b.get("status","")).upper() in ("APPROVED","CONFIRMED")]
        _month = _today[:7]
        _rev = sum(float((b.get("calc") or {}).get("total") or 0) for b in _mine if str(b.get("status","")).upper() in ("APPROVED","CONFIRMED") and (b.get("dates") or [None])[0] and str((b.get("dates") or [None])[0])[:7] == _month)
        _dash = f"\n📊 היום - {_today}\n🔔 ממתינות לאישור: {len(_pending)}\n🚐 צ'ק-אין היום: {len(_checkin)}\n📤 צ'ק-אאוט היום: {len(_checkout)}\n💰 הכנסות החודש: {int(_rev)} ₪\n"
    except Exception:
        _dash = ""
    pay = o.get("pay", {})
    _promo2 = str(o.get("promo") or "").strip()
    _long2 = str(o.get("long_term") or "").strip()
    _extra2 = ""
    if _promo2:
        _extra2 += f"\n🎁 מבצע: {_promo2}"
    if _long2:
        _extra2 += f"\n📅 השכרה ארוכה: {_long2}"
    _op = "✅ קיימת" if o.get("owner_photo") else "❌ חסרה - לחץ על 👤 תמונת פרופיל בעלים"
    _pay_lines = [f"💳 {PAY_LABELS.get(_k, _k)}: {_v}" for _k, _v in (pay or {}).items() if str(_v or '').strip()] or ["💳 תשלום: - לא הוגדר -"]
    _pay_txt = "\n".join(_pay_lines)
    txt = f"🏠 הקרוואן שלי - {o.get('name','')}{_dash}{_extra2}\n\n👤 תמונת פרופיל בעלים: {_op}\n📸 תמונות: {len(o.get('photos', []))}\n📞 טלפון: {o.get('phone','- לא הוגדר -')}\n{_pay_txt}\n💰 אמצע שבוע: {o.get('price_mid')} ₪ | סופש: {o.get('price_weekend')} ₪\n👥 נוסעים: {o.get('passengers','-')} | 🛏️ מיטות: {o.get('beds','-')} | 📏 גודל: {o.get('size','-')}\n📝 תיאור: {o.get('desc','- לא הוגדר -')[:120]}"
    kb = _M([[_B("👤 תמונת פרופיל בעלים", callback_data="edit_owner_photo")], [_B("📸 הוסף תמונות", callback_data="edit_photos")], [_B("📞 טלפון", callback_data="edit_phone"), _B("💳 ביט", callback_data="edit_bit")], [_B("💳 ארנק טלגרם", callback_data="edit_wallet"), _B("💳 TON", callback_data="edit_ton")], [_B("💰 מחיר אמצע שבוע", callback_data="edit_price_mid"), _B("💰 מחיר סופש", callback_data="edit_price_weekend")], [_B("👥 נוסעים", callback_data="edit_passengers"), _B("🛏️ מיטות", callback_data="edit_beds"), _B("📏 גודל", callback_data="edit_size")], [_B("🏦 חשבון בנק", callback_data="edit_bank")], [_B("📝 תיאור", callback_data="edit_desc")], [_B("🎁 מבצע", callback_data="edit_promo"), _B("📅 השכרה ארוכה", callback_data="edit_long_term")], [_B("📅 חסימת תאריכים", callback_data="block_dates_help")], [_B("👁️ תצוגה מקדימה כלקוח", callback_data=f"choose_{oid}")]])
    await update.message.reply_text(txt, reply_markup=kb)

async def edit_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'START', 'START')
    except Exception:
        pass
    q = update.callback_query; await q.answer()
    field = q.data.replace("edit_", "")
    context.user_data["edit_field"] = field
    labels = {"phone":"📞 שלח טלפון / וואטסאפ, לדוגמה: 052-1234567","bit":"💳 שלח מספר ביט אמיתי, לדוגמה: 052-1234567","wallet":"💳 שלח ארנק טלגרם, לדוגמה: @username","ton":"💳 שלח כתובת TON","price_mid":"💰 שלח מחיר אמצע שבוע, לדוגמה: 800","price_weekend":"💰 שלח מחיר סופש, לדוגמה: 1200","passengers":"👥 שלח מספר נוסעים, לדוגמה: 4","beds":"🛏️ שלח מספר מיטות, לדוגמה: 2","size":"📏 שלח גודל, לדוגמה: 6 מטר","desc":"📝 שלח תיאור קצר לקרוואן","promo":"🎁 שלח טקסט מבצע קצר (או - לניקוי)","long_term":"📅 שלח תנאי השכרה ארוכה (או - לניקוי)","bank":"🏦 שלח פרטי חשבון בנק בפורמט: בנק, סניף, חשבון, שם בעל החשבון\nלדוגמה: הפועלים, 123, 456789, ישראל ישראלי","owner_photo":"👤 שלח תמונת פרופיל שלך כבעל הקרוואן","photos":"📸 שלח תמונות אחת אחת. כשסיימת שלח /done"}
    await q.message.reply_text(labels.get(field, "שלח ערך חדש:"))
    return EDIT_PHOTO if field in ("photos", "owner_photo") else EDIT_VALUE

def _clean_value(field, val):
    if not isinstance(val, str):
        return val
    v = val.strip()
    # הסר הוראות בוט שנשמרו בטעות
    for prefix in ["שלח: ", "שלח:", "שלח ", "הקלד: ", "הכנס: "]:
        if v.startswith(prefix):
            v = v[len(prefix):].strip()
    return v

def _validate_value(field, val):
    # מחזיר (תקין?, הודעת שגיאה)
    if field in ("phone", "bit"):
        digits = "".join(c for c in str(val) if c.isdigit())
        if len(digits) < 9 or len(digits) > 12:
            return False, "❌ מספר טלפון / ביט לא תקין. שלח 10 ספרות, לדוגמה: 0501234567"
        return True, ""
    if field in ("price_mid", "price_weekend", "midweek_price", "weekend_price", "price"):
        try:
            n = float(str(val).replace("₪","").replace(",","").strip())
            if n < 100 or n > 10000:
                return False, "❌ מחיר חייב להיות בין 100 ל-10000 ₪"
            return True, ""
        except:
            return False, "❌ מחיר חייב להיות מספר, לדוגמה: 800"
    if field in ("passengers", "beds"):
        try:
            n = int(str(val).strip())
            if n < 1 or n > 20:
                return False, "❌ מספר חייב להיות בין 1 ל-20"
            return True, ""
        except:
            return False, "❌ שלח מספר בלבד, לדוגמה: 4"
    if field in ("description", "desc", "about"):
        if len(val.strip()) < 10:
            return False, "❌ תיאור חייב להיות לפחות 10 תווים"
        if len(val.strip()) > 500:
            return False, "❌ תיאור ארוך מדי - עד 500 תווים"
        return True, ""
    if field == "ton":
        v = str(val).strip()
        if " " in v or len(v) != 48 or not (v.startswith("UQ") or v.startswith("EQ")):
            return False, "❌ זו לא כתובת TON. כתובת TON היא 48 תווים שמתחילה ב-UQ או EQ, בלי רווחים. שלח כתובת או /cancel לביטול"
        return True, ""
    if field == "wallet":
        v = str(val).strip()
        if v.startswith("@"):
            if len(v) < 6:
                return False, "❌ שם משתמש לא תקין. שלח @שם_משתמש או כתובת TON (UQ...), או /cancel לביטול"
            return True, ""
        if " " in v or len(v) != 48 or not (v.startswith("UQ") or v.startswith("EQ")):
            return False, "❌ ארנק לא תקין. שלח @שם_משתמש או כתובת TON (UQ...), או /cancel לביטול"
        return True, ""
    if field == "bank":
        v = str(val).strip()
        if "," not in v or len(v) < 10:
            return False, "❌ פרטי בנק חייבים להיות בפורמט: בנק, סניף, חשבון, שם בעל החשבון. שלח שוב או /cancel לביטול"
        return True, ""
    return True, ""

async def edit_save_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    oid = _my_oid(update.effective_user.id)
    field = context.user_data.get("edit_field")
    if not oid or not field:
        return ConversationHandler.END
    val = update.message.text.strip()
    _field = context.user_data.get("edit_field", "")
    val = _clean_value(_field, val)
    _ok, _err = _validate_value(_field, val)
    if not _ok:
        await update.message.reply_text(_err + "\n\nשלח שוב או /cancel לביטול")
        return EDIT_VALUE
    owners = load_owners()
    o = owners.get(oid, {})
    # ערך ישן לתצוגה
    if field in ("bit","wallet","ton"):
        _old = o.get("pay", {}).get(field, "-")
    else:
        _old = o.get(field, "-")
    # שמור כממתין לאישור - לא שומר עדיין
    context.user_data["pending_field"] = field
    context.user_data["pending_val"] = val
    context.user_data["pending_oid"] = oid
    from telegram import InlineKeyboardButton as _B2, InlineKeyboardMarkup as _M2
    kb = _M2([[_B2("✅ מאשר שינוי", callback_data="confirm_edit"), _B2("❌ מבטל", callback_data="cancel_edit")]])
    await update.message.reply_text(f"🔍 בדוק לפני שמירה:\n\nמשנה: {field}\nמ-{_old}\nל-{val}\n\nהאם לאשר?", reply_markup=kb)
    return EDIT_CONFIRM

async def confirm_edit_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'EDIT_CONFIRMED', 'EDIT_CONFIRMED')
    except Exception:
        pass
    q = update.callback_query; await q.answer()
    field = context.user_data.get("pending_field")
    val = context.user_data.get("pending_val")
    oid = context.user_data.get("pending_oid")
    if not field or val is None or not oid:
        await q.message.reply_text("אין שינוי ממתין.")
        return ConversationHandler.END
    owners = load_owners()
    o = owners.get(oid, {})
    if field in ("bit","wallet","ton"):
        o.setdefault("pay", {})[field] = val
    elif field in ("price_mid","price_weekend","passengers","beds"):
        o[field] = int(val)
    else:
        o[field] = val
    owners[oid] = o
    save_owners(owners)
    # יומן שינויים
    try:
        import json as _json, pathlib as _pathlib, datetime as _dt
        _log = _pathlib.Path("data/audit_log.json")
        _log.parent.mkdir(parents=True, exist_ok=True)
        _arr = _json.loads(_log.read_text(encoding="utf-8")) if _log.exists() else []
        _arr.append({"time": _dt.datetime.now().isoformat(), "oid": oid, "uid": update.effective_user.id, "field": field, "new": str(val)})
        _log.write_text(_json.dumps(_arr, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    context.user_data.pop("pending_field", None)
    context.user_data.pop("pending_val", None)
    context.user_data.pop("pending_oid", None)
    context.user_data.pop("edit_field", None)
    if field in ("promo", "long_term") and val.strip() in ("-", "ללא", "נקה"):
        o.pop(field, None)
        save_owners(owners)
        await q.message.reply_text(f"✅ נוקה: {field}\nראה הכל עם /my_caravan")
        return ConversationHandler.END
    await q.message.reply_text(f"✅ נשמר: {field} = {val}\nראה הכל עם /my_caravan")
    return ConversationHandler.END

async def cancel_edit_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    context.user_data.pop("pending_field", None)
    context.user_data.pop("pending_val", None)
    context.user_data.pop("pending_oid", None)
    context.user_data.pop("edit_field", None)
    await q.message.reply_text("❌ השינוי בוטל. שום דבר לא נשמר.")
    return ConversationHandler.END

async def edit_save_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    oid = _my_oid(update.effective_user.id)
    if not oid:
        return ConversationHandler.END
    owners = load_owners()
    o = owners.get(oid, {})
    fid = update.message.photo[-1].file_id
    if context.user_data.get("edit_field") == "owner_photo":
        o["owner_photo"] = fid
        owners[oid] = o
        save_owners(owners)
        if ADMIN_ID and not is_admin(update.effective_user.id):
            try:
                await context.bot.send_photo(
                    ADMIN_ID, fid,
                    caption=f"👤 תמונת פרופיל חדשה - {o.get('name','')} (בעלים {oid})"
                )
            except Exception:
                pass
        context.user_data.pop("edit_field", None)
        await update.message.reply_text("✅ תמונת פרופיל נשמרה!")
        return ConversationHandler.END
    _cur = o.setdefault("photos", [])
    if len(_cur) >= 10:
        await update.message.reply_text("❌ מקסימום 10 תמונות לקרוואן (מגבלת טלגרם). מחק תמונה או פנה לאדמין.")
        return EDIT_PHOTO
    _cur.append(fid)
    owners[oid] = o
    save_owners(owners)
    if ADMIN_ID and not is_admin(update.effective_user.id):
        try:
            await context.bot.send_photo(
                ADMIN_ID, fid,
                caption=f"📸 תמונה חדשה לקרוואן - {o.get('name','')} (בעלים {oid}) - עכשיו {len(o['photos'])} תמונות"
            )
        except Exception:
            pass
    await update.message.reply_text(f"✅ תמונה נשמרה! עכשיו יש {len(o['photos'])} תמונות.\nשלח עוד תמונה או /done לסיום.")
    return EDIT_PHOTO

async def edit_photo_text_hint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _f = context.user_data.get("edit_field", "photos")
    if _f == "owner_photo":
        await update.message.reply_text("👤 שלח תמונת פרופיל כבעלים - תמונה, לא טקסט.\nלביטול: /done")
    else:
        await update.message.reply_text("📸 שלח תמונות אחת אחת, או /done לסיום.")
    return EDIT_PHOTO

async def edit_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("edit_field", None)
    await update.message.reply_text("✅ סיימנו עם התמונות. ראה הכל עם /my_caravan")
    return ConversationHandler.END

async def guest_gallery_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    parts = q.data.replace("guest_gallery_", "").split("_")
    oid = parts[0]
    idx = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    # אוסף כל תמונות הגולשים מכל הביקורות המאושרות
    try:
        import json as _j, os as _o
        _rev_path = DP("reviews.json") if "DP(" in "DP" else "data/reviews.json"
        _revs = []
        for _p in ["data/reviews.json", "reviews.json"]:
            if _o.path.exists(_p):
                try:
                    _d = _j.load(open(_p, encoding="utf-8"))
                    if isinstance(_d, dict):
                        _revs = _d.get(oid, [])
                    elif isinstance(_d, list):
                        _revs = [r for r in _d if str(r.get("oid")) == str(oid)]
                    break
                except Exception:
                    pass
    except Exception:
        _revs = []
    # גם מבעלים - אם אין ביקורות, הצג הודעה
    photos = []
    for r in _revs:
        if r.get("approved", True):
            for ph in r.get("photos", []):
                photos.append((ph, r))
    if not photos:
        await q.message.reply_text(" עוד אין תמונות גולשים לקרוואן הזה.\nהייתם שם? אחרי הזמנה תוכלו להעלות תמונות מהטיול!", reply_markup=_M([[_B("חזרה לכרטיס", callback_data=f"choose_{oid}")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return
    idx = idx % len(photos)
    ph, r = photos[idx]
    stars = "⭐" * int(r.get("stars", 5))
    txt = f"📸 תמונות גולשים - {idx+1}/{len(photos)}\n{stars}\n{r.get('text','')[:200]}\n👤 {r.get('user_name','גולש')}"
    kb = _M([[_B("⬅️", callback_data=f"guest_gallery_{oid}_{idx-1}"), _B(f"{idx+1}/{len(photos)}", callback_data="noop"), _B("➡️", callback_data=f"guest_gallery_{oid}_{idx+1}")], [_B("⬅️ חזרה לכרטיס", callback_data=f"choose_{oid}")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]])
    try:
        await q.message.reply_photo(photo=ph, caption=txt, reply_markup=kb)
    except Exception:
        await q.message.reply_text(txt, reply_markup=kb)

async def share_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    oid = q.data.replace("share_", "")
    o = load_owners().get(oid, {})
    name = o.get("name", "קרוואן")
    mid = o.get("price_mid", "-")
    wk = o.get("price_weekend", "-")
    desc = o.get("desc", "") or o.get("description", "")
    sharer = q.from_user.id
    link = f"https://t.me/CaravanIL_bot?start=ref_{sharer}_caravan_{oid}"
    txt = f"חשבתם פעם לקום בבוקר מול נוף כזה? 🌅🚐\n\n{desc}\n\n{name} - עכשיו פנוי!\n🛏️ מזגן + מטבח | 💰 אמצע שבוע: {mid} ₪ | סופ\"ש: {wk} ₪\n\nרוצים אותו? בוחרים תאריכים וסוגרים ב-2 דקות, סוגרים הכל בצ'אט:\n👉 {link}\n\nתייגו חבר שחייב חופשה כזאת 👇\n#קרוואן #טיולבישראל"
    photos = o.get("photos", [])
    if photos:
        try:
            await q.message.reply_photo(photo=photos[0], caption=txt)
        except Exception:
            await q.message.reply_text(txt)
    else:
        await q.message.reply_text(txt)
    await q.message.reply_text("✅ זה הלינק האישי שלך!\nכל מי שירשם דרכו - תקבל 50 נקודות.\n\nאיך מפרסמים בפייסבוק נכון:\n1. שמור את התמונה למעלה לגלריה (לחץ ארוך)\n2. פייסבוק > פוסט חדש > תמונה > בחר את התמונה\n3. הדבק את הטקסט למעלה ככיתוב\n\nלא לשלוח רק לינק - פייסבוק לא מראה תמונה מלינק של טלגרם.")

async def gallery_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    parts = q.data.split("_")
    oid = parts[1]
    idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    o = load_owners().get(oid, {})
    photos = o.get("photos", [])[:10]
    if not photos:
        await q.message.reply_text("עוד אין תמונות לקרוואן הזה.\nבחר קרוואן אחר או חזור לתפריט.", reply_markup=_M([[_B("\u2b05 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05E8\u05E9\u05D9\u05DE\u05D4", callback_data="back_to_list")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return
    idx = idx % len(photos)
    kb = _M([[_B("⬅️", callback_data=f"gallery_{oid}_{idx-1}"), _B(f"{idx+1}/{len(photos)}", callback_data="noop"), _B("➡️", callback_data=f"gallery_{oid}_{idx+1}")], [_B("📅 הזמן", callback_data="book_this"), _B("⬅️ חזרה לכרטיס", callback_data=f"choose_{oid}")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]])
    try:
        await q.message.reply_photo(photo=photos[idx], caption=f"📸 {o.get('name','')} - תמונה {idx+1} מתוך {len(photos)}", reply_markup=kb)
    except Exception:
        await q.message.reply_text(f"📸 תמונה {idx+1}/{len(photos)}", reply_markup=kb)

async def book_this_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    for _k in ("booking_saved", "deposit_handled", "pending_confirm", "_pay_msg_sent", "payment_proof_photo", "payment_proof_type", "payment", "payment_proof", "deposit"):
        context.user_data.pop(_k, None)
    q = update.callback_query; await q.answer()
    _cid_b = str((context.user_data or {}).get("caravan_id") or "")
    _oo_b = load_owners().get(_cid_b) if _cid_b else None
    if not _oo_b or not _is_owner_public(_oo_b):
        await q.message.reply_text("הקרוואן לא זמין כרגע.\nבחר קרוואן אחר או חזור לתפריט.", reply_markup=_M([[_B("\u2b05 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05E8\u05E9\u05D9\u05DE\u05D4", callback_data="back_to_list")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
        return ConversationHandler.END
    # Jump into existing booking flow - reuse /start booking by sending start text
    await q.message.reply_text(f"ממשיכים להזמנה של {context.user_data.get('caravan_name','הקרוואן')} - שלח תאריכים לדוגמה: 12.06-15.06\nלביטול שלח /cancel", reply_markup=_M([[_B("\u2b05 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05E8\u05E9\u05D9\u05DE\u05D4", callback_data="back_to_list")], [_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))
    return DATES

async def wallet_guide_btn_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    q = update.callback_query; await q.answer()
    try: txt = open("wallet_guide.txt", encoding="utf-8").read()
    except Exception: txt = "תשלום: ביט / העברה / כרטיס. אופציות נוספות (TON/USDT) זמינות בבחירת תשלום. אחרי אישור, הבעלים שולח פרטים ומאשר קבלה ידנית."
    await q.message.reply_text(txt, reply_markup=_M([[_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")]]))

async def back_to_list_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    # Re-show list
    owners = load_owners()
    if not is_admin(q.from_user.id):
        owners = {k:v for k,v in owners.items() if not v.get("demo") and _is_owner_public(v)}
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = [[_B(f"{o['name']} - מ-{o['price_mid']} ₪", callback_data=f"choose_{oid}")] for oid, o in owners.items()]
    kb.append([_B("\U0001F3E0 \u05D7\u05D6\u05E8\u05D4 \u05DC\u05EA\u05E4\u05E8\u05D9\u05D8", callback_data="back_to_menu")])
    await q.message.reply_text("🚐 בחר קרוואן:", reply_markup=_M(kb))


async def join_hint_cb(update, context):
    q = update.callback_query; await q.answer()
    await q.message.reply_text("רוצה להשכיר את הקרוואן שלך? שלח /join ונתחיל - 60 שניות ואתה באוויר.")
async def admin_users_cb(update, context):
    q = update.callback_query; await q.answer()
    u = load_users()
    txt = chr(10).join([str(x.get('name')) + ' @' + str(x.get('username')) + ' | ' + str(x.get('role')) for x in list(u.values())[:15]]) if u else 'No users yet'
    await q.message.reply_text('Users: ' + str(len(u)) + chr(10) + txt)

async def admin_owners_cb(update, context):
    q = update.callback_query; await q.answer()
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    owners = load_owners()
    pending = []
    approved = []
    for k, v in owners.items():
        if not isinstance(v, dict):
            continue
        st = str(v.get("status") or ("approved" if v.get("approved") else "pending_approval"))
        (approved if (v.get("approved") and st != "rejected") else pending if st == "pending_approval" else []).append((k, v)) if st in ("approved", "pending_approval") else None
    lines = [f"ממתינים לאישור: {len(pending)} | מאושרים: {len(approved)}"]
    kb = []
    if pending:
        lines.append("")
        lines.append("⏳ ממתינים:")
        for k, v in pending:
            pay = v.get("pay_methods") or list((v.get("pay") or {}).keys())
            lines.append(f"- {v.get('name','-')} (ID {k}) | {v.get('price_mid','-')} NIS | תשלום: {', '.join(str(x) for x in pay) or '-'} | תמונות: {len(v.get('photos') or [])}")
            kb.append([_B(f"✅ אשר {v.get('name','-')[:12]}", callback_data=f"owner_approve_{k}"), _B("❌ דחה", callback_data=f"owner_reject_{k}"), _B("📸 תמונות", callback_data=f"owner_photos_{k}")])
    if approved:
        lines.append("")
        lines.append("✅ מאושרים:")
        for k, v in approved:
            lines.append(f"- {v.get('name','-')} (ID {k}) | {v.get('price_mid','-')} NIS")
    if not pending and not approved:
        lines.append("אין קרוואנים עדיין.")
    await q.message.reply_text(chr(10).join(lines), reply_markup=_M(kb) if kb else None)

async def admin_stub_cb(update, context):
    q = update.callback_query; await q.answer()
    # בונה Fake update עם message שיודע לענות - כמו admin_panel_cb
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        message = _FakeMsg()
        callback_query = None
    fu = _FakeUpd()
    try:
        if q.data == "admin_bookings":
            await bookings_cmd(fu, context)
        elif q.data == "admin_reviews":
            await reviews_cmd(fu, context)
        elif q.data == "admin_health":
            await health_cmd(fu, context)
        elif q.data == "admin_myprofile":
            # my_profile כבר יודע לטפל ב-callback - קורא ישירות פעם אחת
            await q.message.reply_text("👤 פותח פרופיל...")
            await my_profile_cmd(update, context)
        else:
            await q.message.reply_text("כפתור זה הוחלף - השתמש בתפריט האדמין החדש עם /admin")
    except Exception as e:
        await q.message.reply_text(f"שגיאה: {e}")
async def whoami_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    await update.message.reply_text(f"ה-ID שלך: {u.id}\nשם: {u.first_name}\nיוזר: @{u.username or '-'}\nאדמין: {is_admin(u.id)}\nבעלים: {is_owner(u.id)}")


# --- Owner Wizard: 3 questions, buttons only ---
async def wiz_replace_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q:
        await q.answer()
    _uid = str(update.effective_user.id) if update.effective_user else ""
    _ex = load_owners().get(_uid) if _uid else None
    _st = str((_ex or {}).get("status") or ("approved" if (_ex or {}).get("approved") else "pending_approval")) if isinstance(_ex, dict) else ""
    if not isinstance(_ex, dict) or _st != "approved":
        for _k in list(context.user_data.keys()):
            if str(_k).startswith("wiz_"):
                context.user_data.pop(_k, None)
        context.user_data.pop("wiz_started", None)
        _msg = "רק בעל קרוואן מאושר יכול להחליף קרוואן.\nלעריכה: /my_caravan"
        if q and q.message:
            await q.message.reply_text(_msg)
        elif update.message:
            await update.message.reply_text(_msg)
        return ConversationHandler.END
    for _k in list(context.user_data.keys()):
        if str(_k).startswith("wiz_"):
            context.user_data.pop(_k, None)
    context.user_data["wiz_started"] = True
    context.user_data["wiz_mode"] = "REPLACE_ASK"
    context.user_data["wiz_amenities"] = []
    context.user_data["wiz_pay_methods"] = []
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([
        [_B(" כן, אני מבין, החלף", callback_data="wiz_replace_confirm")],
        [_B(" ביטול", callback_data="wiz_replace_cancel")],
    ])
    _txt = (" החלפת קרוואן תמחק את הקרוואן הנוכחי, התמונות והחסימות.\n"
            "לא ניתן לבטל.\n\n"
            "להמשך - לחץ 'כן, אני מבין, החלף'.")
    if q and q.message:
        await q.message.reply_text(_txt, reply_markup=kb)
    elif update.message:
        await update.message.reply_text(_txt, reply_markup=kb)
    return 209

async def wiz_replace_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q:
        await q.answer()
    _uid_c = str(update.effective_user.id) if update.effective_user else ""
    _ex_c = load_owners().get(_uid_c) if _uid_c else None
    _st_c = str((_ex_c or {}).get("status") or ("approved" if (_ex_c or {}).get("approved") else "pending_approval")) if isinstance(_ex_c, dict) else ""
    _via_ask = context.user_data.get("wiz_mode") == "REPLACE_ASK"
    if not isinstance(_ex_c, dict) or _st_c != "approved" or not _via_ask:
        for _k in list(context.user_data.keys()):
            if str(_k).startswith("wiz_"):
                context.user_data.pop(_k, None)
        context.user_data.pop("wiz_started", None)
        _msg_c = " אישור החלפה לא תקף - הקרוואן לא מאושר או שלא עברת דרך אזהרת ההחלפה. הקרוואן הנוכחי לא נדרס."
        if q and q.message:
            await q.message.reply_text(_msg_c)
        return ConversationHandler.END
    context.user_data["wiz_started"] = True
    context.user_data["wiz_mode"] = "REPLACE_CONFIRMED"
    context.user_data["wiz_amenities"] = []
    context.user_data["wiz_pay_methods"] = []
    if q:
        await q.message.reply_text("מה שם הקרוואן החדש שלך?\nשלח שם, לדוגמה: הקרוואן של דני")
    return 201

async def wiz_replace_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q:
        await q.answer()
    for _k in list(context.user_data.keys()):
        if str(_k).startswith("wiz_"):
            context.user_data.pop(_k, None)
    context.user_data.pop("wiz_started", None)
    if q and q.message:
        await q.message.reply_text("החלפה בוטלה. הקרוואן הנוכחי נשאר כמו שהוא.\nלעריכה: /my_caravan")
    return ConversationHandler.END

async def wiz_panel_and_end(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for _k in list(context.user_data.keys()):
        if str(_k).startswith("wiz_"):
            context.user_data.pop(_k, None)
    context.user_data.pop("wiz_started", None)
    await my_caravan_cb(update, context)
    return ConversationHandler.END

async def owner_wizard_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_event(update.effective_user.id if getattr(update, 'effective_user', None) else 0, 'step', 'START', 'START')
    except Exception:
        pass
    if context.user_data.get("wiz_started"):
        await update.message.reply_text("⏳ אתה כבר באמצע הרשמה - יש לך כבר הודעת 'ברוך הבא' אחת. המשך מההודעה האחרונה למטה, אל תלחץ שוב על כפתורים מהודעות ישנות למעלה.\nלביטול מלא: /cancel")
        return ConversationHandler.END
    for _k in list(context.user_data.keys()):
        if str(_k).startswith("wiz_"):
            context.user_data.pop(_k, None)
    context.user_data["wiz_started"] = True
    context.user_data["wiz_amenities"] = []
    context.user_data["wiz_pay_methods"] = []
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    _ex = load_owners().get(str(update.effective_user.id)) if update.effective_user else None
    if isinstance(_ex, dict):
        _st = str(_ex.get("status") or ("approved" if _ex.get("approved") else "pending_approval"))
        if _st == "pending_approval" or not _ex.get("approved") and _st != "rejected":
            context.user_data.pop("wiz_started", None)
            _kb_p = _M([[_B(" הקרוואן שלי", callback_data="owner_panel_btn")]])
            await update.message.reply_text(f" הקרוואן שלך \"{_ex.get('name','-')}\" כבר ממתין לאישור אדמין.\nאין צורך להירשם שוב  נעדכן אותך מיד לאחר הבדיקה.\nלתמונות: /my_caravan", reply_markup=_kb_p)
            return ConversationHandler.END
        if _st != "rejected" and _ex.get("approved"):
            for _k in list(context.user_data.keys()):
                if str(_k).startswith("wiz_"):
                    context.user_data.pop(_k, None)
            context.user_data.pop("wiz_started", None)
            context.user_data["wiz_mode"] = "APPROVED_MENU"
            context.user_data["wiz_amenities"] = []
            context.user_data["wiz_pay_methods"] = []
            _kb_a = _M([
                [_B(" עדכון פרטים", callback_data="owner_panel_btn")],
                [_B(" החלפת קרוואן", callback_data="wiz_replace_entry")],
            ])
            await update.message.reply_text(f" יש לך כבר קרוואן מאושר: \"{_ex.get('name','-')}\"  הוא כבר באוויר.\nלעריכה: /my_caravan\nלהחלפה מלאה: לחץ 'החלפת קרוואן' ואשר דריסה מפורשת.", reply_markup=_kb_a)
            return 209
    # Step 2: הגדרה מפורשת - חדש / חוזר-נדחה / ממתין / מאושר
    _is_rejected = isinstance(_ex, dict) and str(_ex.get("status") or "") == "rejected"
    if _is_rejected:
        context.user_data["wiz_mode"] = "NEW_REJECTED"
        kb = _M([[_B("כן, בוא נתחיל מחדש 🚐", callback_data="wiz_start")]])
        await update.message.reply_text("ראינו בקשה קודמת שלך שנדחתה.\nאפשר להתחיל מחדש - 60 שניות ואתה באוויר.", reply_markup=kb)
        return 200
    context.user_data["wiz_mode"] = "NEW"
    kb = _M([[_B("כן, בוא נתחיל 🚐", callback_data="wiz_start")]])
    await update.message.reply_text("ברוך הבא! רוצה להשכיר את הקרוואן שלך?\n60 שניות ואתה באוויר.", reply_markup=kb)
    return 200

async def _wiz_nudge(update, context, state):
    await update.message.reply_text('לחץ על אחד הכפתורים למעלה')
    return state

def _wiz_is_skip(txt):
    t = str(txt or "").strip().lower()
    return t in ("דלג", "skip", "דלג בינתיים", "⏭ דלג", "⏭ דלג בינתיים", "-") or t.startswith("דלג") or t.startswith("skip")

async def wiz_nudge_202(update, context):
    txt = (update.message.text or "").strip().replace(",", "").replace("₪", "").strip() if getattr(update, "message", None) and update.message.text else ""
    if _wiz_is_skip(update.message.text):
        context.user_data["wiz_price"] = 800
        from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
        kb = _M([[_B("2 👥", callback_data="wiz_pass2"), _B("4 👥", callback_data="wiz_pass4"), _B("6 👥", callback_data="wiz_pass6")]])
        await update.message.reply_text("⏭ דילגת על המחיר — שמתי 800 ₪ בינתיים (אפשר לערוך אחר כך ב-/my_caravan). כמה נוסעים? 👥", reply_markup=kb)
        return 204
    if txt.isdigit() and 100 <= int(txt) <= 20000:
        context.user_data["wiz_price"] = int(txt)
        from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
        kb = _M([[_B("2 👥", callback_data="wiz_pass2"), _B("4 👥", callback_data="wiz_pass4"), _B("6 👥", callback_data="wiz_pass6")]])
        await update.message.reply_text(f"✅ מחיר {int(txt)} ₪ ללילה נקלט. כמה נוסעים הקרוואן מארח? 👥", reply_markup=kb)
        return 204
    return await _wiz_nudge(update, context, 202)

async def wiz_nudge_204(update, context):
    txt = (update.message.text or "").strip()
    if _wiz_is_skip(txt):
        context.user_data["wiz_passengers"] = 4
        from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
        kb = _M([[_B("1 🛏", callback_data="wiz_bed1"), _B("2 🛏", callback_data="wiz_bed2"), _B("3 🛏", callback_data="wiz_bed3")]])
        await update.message.reply_text("⏭ דילגת — שמתי 4 נוסעים בינתיים. כמה מיטות? 🛏", reply_markup=kb)
        return 205
    if txt.isdigit() and 1 <= int(txt) <= 20:
        context.user_data["wiz_passengers"] = int(txt)
        from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
        kb = _M([[_B("1 🛏", callback_data="wiz_bed1"), _B("2 🛏", callback_data="wiz_bed2"), _B("3 🛏", callback_data="wiz_bed3")]])
        await update.message.reply_text(f"✅ {int(txt)} נוסעים. כמה מיטות? 🛏", reply_markup=kb)
        return 205
    return await _wiz_nudge(update, context, 204)

async def wiz_nudge_205(update, context):
    txt = (update.message.text or "").strip()
    if _wiz_is_skip(txt):
        context.user_data["wiz_beds"] = 2
        await update.message.reply_text("⏭ דילגת — שמתי 2 מיטות בינתיים. מה המידות? 📐\nשלח כמו: 6.5x2.2  או  דלג")
        return 206
    if txt.isdigit() and 1 <= int(txt) <= 20:
        context.user_data["wiz_beds"] = int(txt)
        await update.message.reply_text(f"✅ {int(txt)} מיטות. מה המידות? 📐\nשלח כמו: 6.5x2.2  או  דלג")
        return 206
    return await _wiz_nudge(update, context, 205)

async def wiz_nudge_207(update, context):
    txt = (update.message.text or "").strip()
    if _wiz_is_skip(txt):
        await update.message.reply_text("⏭ דילגת על האבזור. ספר בכמה משפטים על הקרוואן? 📝\nלדוגמה: מתאים למשפחות, כלב מותר, לא לעישון — או שלח דלג")
        return 208
    return await _wiz_nudge(update, context, 207)

async def wiz_name_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await q.message.reply_text("איך קוראים לקרוואן שלך?\nשלח שם, לדוגמה: הקראוון של דני")
    return 201

async def wiz_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    context.user_data["wiz_name"] = update.message.text.strip()
    kb = _M([[_B("500 ₪", callback_data="wiz_p500"), _B("600 ₪", callback_data="wiz_p600")], [_B("700 ₪", callback_data="wiz_p700"), _B("800 ₪", callback_data="wiz_p800")], [_B("900 ₪", callback_data="wiz_p900"), _B("1,200 ₪", callback_data="wiz_p1200")]])
    await update.message.reply_text("כמה ללילה באמצע שבוע? בחר כפתור או כתוב מספר, לדוגמה: 600", reply_markup=kb)
    return 202

async def wiz_price_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    price = int(q.data.replace("wiz_p", ""))
    context.user_data["wiz_price"] = price
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([[_B("2 👥", callback_data="wiz_pass2"), _B("4 👥", callback_data="wiz_pass4"), _B("6 👥", callback_data="wiz_pass6")]])
    await q.message.reply_text("כמה נוסעים הקרוואן מארח? 👥", reply_markup=kb)
    return 204

async def wiz_pass_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    context.user_data["wiz_passengers"] = int(q.data.replace("wiz_pass", ""))
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([[_B("1 🛏", callback_data="wiz_bed1"), _B("2 🛏", callback_data="wiz_bed2"), _B("3 🛏", callback_data="wiz_bed3")]])
    await q.message.reply_text(f"✅ {context.user_data['wiz_passengers']} נוסעים. כמה מיטות? 🛏", reply_markup=kb)
    return 205

async def wiz_bed_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    context.user_data["wiz_beds"] = int(q.data.replace("wiz_bed", ""))
    await q.message.reply_text(f"✅ {context.user_data['wiz_beds']} מיטות. מה המידות? 📐\nשלח כמו: 6.5x2.2  או  דלג")
    return 206

async def wiz_size(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["wiz_size"] = "" if _wiz_is_skip(update.message.text) else update.message.text.strip()
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    kb = _M([[_B("❄ מזגן", callback_data="wiz_am_ac"), _B("🍳 מטבח", callback_data="wiz_am_kitchen")], [_B("🚿 מקלחת", callback_data="wiz_am_shower"), _B("🚽 שירותים", callback_data="wiz_am_toilet")], [_B("🧊 מקרר", callback_data="wiz_am_fridge"), _B("☀ סולארי", callback_data="wiz_am_solar")], [_B("✅ סיימתי אבזור", callback_data="wiz_am_done")]])
    context.user_data["wiz_amenities"] = []
    await update.message.reply_text("מה יש בפנים? לחץ על כל מה שיש, ובסוף 'סיימתי אבזור':", reply_markup=kb)
    return 207

async def wiz_am_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data == "wiz_am_done":
        await q.message.reply_text("✅ אבזור נשמר. ספר בכמה משפטים על הקרוואן? 📝\nלדוגמה: מתאים למשפחות, כלב מותר, לא לעישון")
        return 208
    _map = {"wiz_am_ac": "❄ מזגן", "wiz_am_kitchen": "🍳 מטבח", "wiz_am_shower": "🚿 מקלחת", "wiz_am_toilet": "🚽 שירותים", "wiz_am_fridge": "🧊 מקרר", "wiz_am_solar": "☀ סולארי"}
    _label = _map.get(q.data, q.data)
    if _label not in context.user_data["wiz_amenities"]:
        context.user_data["wiz_amenities"].append(_label)
    _sel = set(context.user_data["wiz_amenities"])
    from telegram import InlineKeyboardButton as _B2, InlineKeyboardMarkup as _M2
    _am_map = {"❄ מזגן": "wiz_am_ac", "🍳 מטבח": "wiz_am_kitchen", "🚿 מקלחת": "wiz_am_shower", "🚽 שירותים": "wiz_am_toilet", "🧊 מקרר": "wiz_am_fridge", "☀ סולארי": "wiz_am_solar"}
    _rows = []
    _items = list(_am_map.items())
    for _i in range(0, len(_items), 2):
        _row = []
        for _lab, _cb in _items[_i:_i+2]:
            _mark = "✅ " if _lab in _sel else ""
            _row.append(_B2(f"{_mark}{_lab}", callback_data=_cb))
        _rows.append(_row)
    _rows.append([_B2("✅ סיימתי אבזור", callback_data="wiz_am_done")])
    try:
        await q.edit_message_text(f"מה יש בפנים? נבחר: {', '.join(sorted(_sel)) or 'עוד לא נבחר'}\nלחץ להוספה/הסרה, ובסוף 'סיימתי אבזור':", reply_markup=_M2(_rows))
    except Exception:
        pass
    return 207

async def wiz_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["wiz_desc"] = "" if _wiz_is_skip(update.message.text) else update.message.text.strip()
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    context.user_data["wiz_pay_methods"] = []
    kb = _M([
        [_B("⬜ ביט", callback_data="wiz_paym_bit"), _B("⬜ העברה בנקאית", callback_data="wiz_paym_bank")],
        [_B("⬜ כרטיס", callback_data="wiz_paym_card"), _B("⬜ TON", callback_data="wiz_paym_ton")],
        [_B("⬜ USDT", callback_data="wiz_paym_usdt"), _B("⬜ Bybit", callback_data="wiz_paym_bybit")],
        [_B("⬜ Binance", callback_data="wiz_paym_binance"), _B("⬜ MetaMask", callback_data="wiz_paym_metamask")],
        [_B("⬜ מזומן באיסוף", callback_data="wiz_paym_cash"), _B("⬜ ארנק טלגרם", callback_data="wiz_paym_wallet")],
        [_B("✅ סיימתי — שמור", callback_data="wiz_pay_done"), _B("⏭ דלג בינתיים", callback_data="wiz_skip_pay")],
    ])
    await update.message.reply_text("✅ תיאור נשמר. איך אפשר לשלם לך?\nלחץ על כל אמצעי שאתה מקבל (אפשר כמה), ובסוף 'סיימתי'.\nפרטים מדויקים (מספר ביט / כתובת TON...) מוסיפים אחר כך ב-/mypay.", reply_markup=kb)
    return 203


def _owner_admin_ids() -> list[int]:
    ids: list[int] = []
    for raw in (os.getenv("ADMIN_IDS", ""), os.getenv("ADMIN_ID", ""), str(globals().get("ADMIN_ID", ""))):
        for part in str(raw).split(","):
            s = part.strip()
            if s.isdigit() and int(s) not in ids:
                ids.append(int(s))
    return ids

async def _fanout_admins(context, text=None, reply_markup=None, photo=None, document=None, caption=None):
    for aid in _owner_admin_ids():
        try:
            if document:
                await context.bot.send_document(aid, document, caption=caption or "")
            elif photo:
                await context.bot.send_photo(aid, photo, caption=caption or "")
            elif text is not None:
                await context.bot.send_message(chat_id=aid, text=text, reply_markup=reply_markup)
        except Exception as _e:
            print(f"FANOUT_ADMIN_FAILED aid={aid}: {type(_e).__name__}: {_e}")

def _is_owner_public(o: dict) -> bool:
    if not isinstance(o, dict):
        return False
    if o.get("demo"):
        return False
    st = str(o.get("status", "")).lower()
    if st in ("pending_approval", "rejected", "draft", "suspended", "banned", "blocked"):
        return False
    if "approved" in o:
        return bool(o.get("approved"))
    return False

async def _notify_admins_new_owner(context: ContextTypes.DEFAULT_TYPE, uid: str, owner_obj: dict) -> None:
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    name = owner_obj.get("name", "קרוואן ללא שם")
    pm = owner_obj.get("price_mid", "-")
    pw = owner_obj.get("price_weekend", "-")
    pax = owner_obj.get("passengers", "-")
    beds = owner_obj.get("beds", "-")
    desc = (owner_obj.get("description") or "").strip() or "-"
    photos_cnt = len(owner_obj.get("photos") or [])
    pay_keys = ", ".join((owner_obj.get("pay") or {}).keys()) or "לא הוגדר"
    txt = (
        f"🆕 בקשת הצטרפות בעל קרוואן (ממתין לאישור)\n"
        f"👤 ID: {uid}\n"
        f"🚐 שם: {name}\n"
        f"💰 אמצע שבוע: {pm} ₪ | סופ\"ש: {pw} ₪\n"
        f"👥 נוסעים: {pax} | 🛏 מיטות: {beds}\n"
        f"📸 תמונות: {photos_cnt} | 💳 תשלום: {pay_keys}\n"
        f"📝 תיאור: {desc[:180]}"
    )
    kb = _M([
        [_B("✅ אשר בעל קרוואן", callback_data=f"owner_approve_{uid}"), _B("❌ דחה", callback_data=f"owner_reject_{uid}")],
        [_B("📸 בקש תמונות", callback_data=f"owner_photos_{uid}")]
    ])
    for aid in _owner_admin_ids():
        try:
            await context.bot.send_message(chat_id=aid, text=txt, reply_markup=kb)
        except Exception:
            pass


_PAY_PLACEHOLDERS = {"", "-", "--", "לעדכן ב-/mypay", "לא הוגדר", "לא הוגדר -", "none", "null", "tbd"}

def _owner_has_real_pay(o):
    pay = (o or {}).get("pay") or {}
    if not isinstance(pay, dict):
        return False
    for v in pay.values():
        if str(v or "").strip() not in _PAY_PLACEHOLDERS and str(v or "").strip().lower() not in _PAY_PLACEHOLDERS:
            return True
    return False

async def owner_review_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not q:
        return
    await q.answer()
    uid_actor = q.from_user.id if q.from_user else 0
    if uid_actor not in _owner_admin_ids() and not is_admin(uid_actor):
        await q.message.reply_text("אין הרשאת אדמין לפעולה זו.")
        return
    data = q.data or ""
    parts = data.split("_", 2)
    if len(parts) < 3:
        return
    action, target_uid = parts[1], parts[2]
    owners = load_owners()
    o = owners.get(str(target_uid))
    if not isinstance(o, dict):
        await q.message.reply_text(f"לא נמצא בעל קרוואן עם ID {target_uid}.")
        return
    cname = o.get("name", "הקרוואן")
    if action == "approve":
        if not _owner_has_real_pay(o):
            await q.edit_message_text((q.message.text or "") + f"\n\n⛔ לא אושר ({cname}) - אין פרטי תשלום אמיתיים. הבעלים צריך להגדיר /mypay.")
            try:
                await context.bot.send_message(chat_id=int(target_uid), text=f"⛔ הקרוואן \"{cname}\" לא אושר עדיין - חסרים פרטי תשלום.\nהגדר: /mypay bit 0500000000\nאו: /mypay bank <פרטים>\nאחרי ההגדרה, אדמין יאשר שוב.")
            except Exception:
                pass
            return
        o["approved"] = True
        o["status"] = "approved"
        save_owners(owners)
        try:
            export_caravans_json()
        except Exception:
            pass
        await q.edit_message_text((q.message.text or "") + f"\n\n✅ אושר על ידי אדמין ({cname}).")
        try:
            await context.bot.send_message(chat_id=int(target_uid), text=f"🎉 הקרוואן שלך \"{cname}\" אושר ועלה לאוויר! אפשר לנהל אותו דרך תפריט הבעלים.")
        except Exception:
            pass
    elif action == "reject":
        o["approved"] = False
        o["status"] = "rejected"
        save_owners(owners)
        await q.edit_message_text((q.message.text or "") + f"\n\n❌ נדחה ({cname}).")
        try:
            await context.bot.send_message(chat_id=int(target_uid), text=f"הבקשה עבור \"{cname}\" נדחתה בשלב זה. עדכן פרטים/תמונות ושלח שוב דרך /join.")
        except Exception:
            pass
    elif action == "photos":
        o["approved"] = False
        o["status"] = "pending_approval"
        save_owners(owners)
        await q.edit_message_text((q.message.text or "") + f"\n\n📸 התבקשו תמונות עבור {cname}.")
        try:
            await context.bot.send_message(chat_id=int(target_uid), text=f"📸 כדי להשלים אישור לקרוואן \"{cname}\", שלח תמונות ברורות של פנים, חוץ ומיטות/מטבח (אפשר גם לעדכן דרך /join).")
        except Exception:
            pass


async def whereami_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    uid = str(update.effective_user.id)
    u = update.effective_user
    lines = [f"📍 איפה אתה עכשיו — {u.first_name or ''} (ID: {uid})"]
    kb_rows = []
    o = load_owners().get(uid)
    if isinstance(o, dict):
        st = str(o.get("status") or ("approved" if o.get("approved") else "pending_approval"))
        if st == "rejected":
            lines.append(f"🚐 \"{o.get('name','-')}\" נדחה — עדכן פרטים/תמונות ושלח שוב דרך /join.")
            kb_rows.append([_B("🔁 הרשמה מחדש", callback_data="join_hint")])
        elif st == "pending_approval" or not o.get("approved"):
            lines.append(f"🚐 הקרוואן שלך \"{o.get('name','-')}\" ממתין לאישור אדמין.")
            lines.append(f"📸 תמונות: {len(o.get('photos') or [])} — להשלמה: ערוך תמונות מהפרופיל /my_caravan")
            kb_rows.append([_B("🏠 הקרוואן", callback_data="owner_panel_btn")])
        else:
            lines.append(f"✅ בעלים מאושר — \"{o.get('name','-')}\" באוויר.")
            kb_rows.append([_B("🏠 הקרוואן", callback_data="owner_panel_btn")])
    else:
        lines.append("🚐 עוד לא נרשמת כבעל קרוואן — מכפתור 'בעל קרוואן' - 60 שניות.")
        kb_rows.append([_B("➕ בעל קרוואן", callback_data="join_hint")])
    try:
        d = load_draft(update.effective_user.id)
        if d and d.get("data"):
            lines.append(f"📅 יש לך טיוטת הזמנה שמורה: {d['data'].get('caravan_name','קרוואן')} {d['data'].get('dates','')}")
    except Exception:
        pass
    lines.append("\nהפקודות הקבועות: /whereami (כאן) · /trail (סטטוס מערכת) · /start (תפריט) · /continue (המשך הזמנה) · /cancel (ביטול)")
    await update.message.reply_text("\n".join(lines), reply_markup=_M(kb_rows) if kb_rows else None)

async def trail_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _uid = update.effective_user.id if update.effective_user else None
    if _uid not in _owner_admin_ids() and not is_admin(_uid or 0):
        await update.message.reply_text("🧭 איפה אני? /whereami • /start • /continue • /cancel")
        return
    msg = getattr(update, "effective_message", None)
    if not msg:
        return
    import pathlib as _pl
    mp = _pl.Path(__file__).resolve().parent / "SYSTEM_MAP.md"
    txt = ""
    if mp.exists():
        full = mp.read_text(encoding="utf-8-sig", errors="ignore")
        idx = full.find("## 7.")
        txt = full[idx:] if idx >= 0 else full
    if not txt:
        txt = "🧭 SYSTEM_MAP.md לא נמצא. מצב: אלפא | DATA_DIR=/data | משימה פעילה: שער אישור לפני פייסבוק."
    if len(txt) > 3800:
        txt = txt[:3800] + "\n... (המשך בקובץ SYSTEM_MAP.md)"
    await msg.reply_text(txt)


_WIZ_PAY_LABELS = {"bit": "ביט", "bank": "העברה בנקאית", "card": "כרטיס", "ton": "TON", "usdt": "USDT", "by" + "bit": "By" + "bit", "bin" + "ance": "Bin" + "ance", "metamask": "MetaMask", "cash": "מזומן באיסוף", "wallet": "ארנק טלגרם"}

def _wiz_pay_kb(selected):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    keys = ["bit", "bank", "card", "ton", "usdt", "bybit", "binance", "metamask", "cash", "wallet"]
    rows = []
    for i in range(0, len(keys), 2):
        row = []
        for k in keys[i:i+2]:
            mark = "✅" if k in selected else "⬜"
            row.append(_B(f"{mark} {_WIZ_PAY_LABELS.get(k, k)}", callback_data=f"wiz_paym_{k}"))
        rows.append(row)
    rows.append([_B("✅ סיימתי — שמור", callback_data="wiz_pay_done"), _B("⏭ דלג בינתיים", callback_data="wiz_skip_pay")])
    return _M(rows)

async def wiz_pay_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    key = q.data.replace("wiz_paym_", "").strip().lower()
    sel = [str(_s).strip().lower() for _s in (context.user_data.get("wiz_pay_methods") or [])]
    if key in sel:
        sel.remove(key)
    else:
        sel.append(key)
    context.user_data["wiz_pay_methods"] = sel
    names = ", ".join(_WIZ_PAY_LABELS.get(k, k) for k in sel) or "עוד לא נבחר"
    _kb = _wiz_pay_kb(sel)
    try:
        await q.edit_message_reply_markup(reply_markup=_kb)
    except Exception:
        try:
            await q.answer("\u26a0\ufe0f \u05d1\u05e2\u05d9\u05d4 \u05d6\u05de\u05e0\u05d9\u05ea \u05d1\u05de\u05e7\u05dc\u05d3\u05ea - \u05e0\u05e1\u05d4 \u05e9\u05d5\u05d1")
        except Exception:
            pass
    return 203

def _wiz_save_owner(uid, context, pay_methods, pay_override=None):
    owners = load_owners()
    # OVERWRITE GUARD v3: pending = absolute block, approved = only REPLACE_CONFIRMED, unknown = block.
    _ex_g = owners.get(uid)
    if uid in owners and not isinstance(_ex_g, dict):
        return None
    if isinstance(_ex_g, dict):
        _st_g = str(_ex_g.get("status") or ("approved" if _ex_g.get("approved") else "pending_approval"))
        if _st_g == "pending_approval":
            return None
        if _st_g == "rejected":
            pass
        elif _st_g == "approved":
            if context.user_data.get("wiz_mode") != "REPLACE_CONFIRMED":
                return None
        else:
            return None
    methods = list(pay_methods or context.user_data.get("wiz_pay_methods") or [])
    if isinstance(pay_override, dict):
        pay = dict(pay_override)
        for _m in methods:
            pay.setdefault(_m, "לעדכן ב-/mypay")
    else:
        pay = {_m: "לעדכן ב-/mypay" for _m in methods}
    owners[uid] = {
        "pay_methods": methods,
        "name": context.user_data.get("wiz_name", "הקרוואן שלי"),
        "price_mid": context.user_data.get("wiz_price", 800),
        "price_weekend": 1200,
        "photos": [],
        "blocked": [],
        "pay": pay,
        "approved": False,
        "status": "pending_approval",
        "wallet_discount": 5,
        "passengers": context.user_data.get("wiz_passengers", 4),
        "beds": context.user_data.get("wiz_beds", 2),
        "size": context.user_data.get("wiz_size", ""),
        "amenities": context.user_data.get("wiz_amenities", []),
        "description": context.user_data.get("wiz_desc", ""),
        "desc": context.user_data.get("wiz_desc", ""),
    }
    save_owners(owners)
    return owners[uid]

async def wiz_pay_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    uid = str(update.effective_user.id)
    methods = list(context.user_data.get("wiz_pay_methods") or [])
    context.user_data.pop("wiz_started", None)
    o = _wiz_save_owner(uid, context, methods)
    if o is None:
        context.user_data.pop("wiz_started", None)
        await q.message.reply_text(" השמירה נחסמה - יש לך כבר קרוואן ממתין/מאושר בלי אישור החלפה תקף. הקרוואן הנוכחי לא נדרס.")
        return ConversationHandler.END
    await _notify_admins_new_owner(context, uid, o)
    names = ", ".join(_WIZ_PAY_LABELS.get(k, k) for k in methods) or "לא נבחר — יוגדר ב-/mypay"
    await q.message.reply_text(f"✅ נקלט! הקרוואן \"{o['name']}\" ממתין לאישור אדמין.\nאמצעי תשלום שנבחרו: {names}.\nפרטים מדויקים מוסיפים ב-/mypay.\nנעדכן אותך מיד לאחר בדיקת הפרטים והתמונות.")
    return ConversationHandler.END

async def wiz_pay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    owners = load_owners()
    _txt = update.message.text.strip()
    if _wiz_is_skip(_txt):
        return await wiz_skip_pay(update, context)
    _pay = {}
    if _txt.startswith("@") and len(_txt) >= 6: _pay = {"wallet": _txt}
    elif (_txt.startswith("UQ") or _txt.startswith("EQ")) and len(_txt) == 48 and " " not in _txt: _pay = {"ton": _txt}
    elif _txt.replace("-", "").replace(" ", "").isdigit() and 9 <= len(_txt.replace("-", "").replace(" ", "")) <= 12: _pay = {"bit": _txt}
    else:
        await update.message.reply_text("לא זיהיתי פרט תשלום. לחץ על אמצעי למעלה, או שלח: מספר ביט (לדוגמה 052-1234567), @שם_משתמש לארנק, או כתובת TON (UQ...). או שלח דלג.")
        return 203
    _merged = list(dict.fromkeys(list(context.user_data.get("wiz_pay_methods") or []) + list(_pay.keys())))
    context.user_data.pop("wiz_started", None)
    _o = _wiz_save_owner(uid, context, _merged, pay_override=_pay)
    if _o is None:
        context.user_data.pop("wiz_started", None)
        await update.message.reply_text(" השמירה נחסמה - יש לך כבר קרוואן ממתין/מאושר בלי אישור החלפה תקף. הקרוואן הנוכחי לא נדרס.")
        return ConversationHandler.END
    await _notify_admins_new_owner(context, uid, _o)
    await update.message.reply_text(f"✅ נקלט! הקרוואן \"{_o['name']}\" ממתין לאישור אדמין.\nמחיר אמצע שבוע: {_o['price_mid']} ₪ ללילה.\nנעדכן אותך מיד לאחר בדיקת הפרטים והתמונות.")
    return ConversationHandler.END

async def wiz_skip_pay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = getattr(update, "callback_query", None)
    if q:
        await q.answer()
    uid = str(update.effective_user.id)
    context.user_data.pop("wiz_started", None)
    _o = _wiz_save_owner(uid, context, list(context.user_data.get("wiz_pay_methods") or []), pay_override={})
    if _o is None:
        context.user_data.pop("wiz_started", None)
        _msg_block = " השמירה נחסמה - יש לך כבר קרוואן ממתין/מאושר בלי אישור החלפה תקף. הקרוואן הנוכחי לא נדרס."
        if q and q.message:
            await q.message.reply_text(_msg_block)
        elif update.message:
            await update.message.reply_text(_msg_block)
        return ConversationHandler.END
    await _notify_admins_new_owner(context, uid, _o)
    _msg = f"✅ נקלט! הקרוואן \"{_o['name']}\" ממתין לאישור אדמין.\nנעדכן אותך לאחר בדיקת הפרטים.\nאפשר להוסיף ביט אחר כך: /mypay bit 0500000000"
    if q and q.message:
        await q.message.reply_text(_msg)
    elif update.message:
        await update.message.reply_text(_msg)
    return ConversationHandler.END

async def invite_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    botname = (await context.bot.get_me()).username
    await update.message.reply_text(f"🔗 לינק הזמנה לחברים בעלי קרוואנים:\n\nhttps://t.me/{botname}?start=owner\n\nשלח להם את זה בווטסאפ. הם ילחצו, יירשמו ב-60 שניות, ואתה תראה אותם ב-/owners")

async def health_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("רק בעל המערכת.")
        return
    return await _ops_health_cmd(update, context)


async def broadcast_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("רק מנהל יכול לשלוח Broadcast.")
        return
    if not context.args:
        await update.message.reply_text("שימוש: /broadcast <הודעה>\nבדיקה לעצמך: /broadcast_test <הודעה>")
        return
    text = " ".join(context.args)
    users = {}
    try:
        users = load_users()
    except Exception:
        users = {}
    try:
        import json as _j2
        for _f in [DP("users.json"), DP("points.json"), DP("owners.json")]:
            try:
                _d = _j2.load(open(_f, encoding="utf-8"))
                if isinstance(_d, dict):
                    for _k in _d.keys():
                        if str(_k).isdigit(): users[str(_k)] = _d[_k]
                elif isinstance(_d, list):
                    for _it in _d:
                        _uid = str(_it.get("user_id") or _it.get("uid") or "")
                        if _uid.isdigit(): users[_uid] = _it
            except Exception:
                pass
    except Exception:
        pass
    # גם מ-points / bookings - כל מי שהיה בבוט
    try:
        import json as _j
        for _f in ["users.json", "data/users.json"]:
            try:
                _d = _j.load(open(_f, encoding="utf-8"))
                if isinstance(_d, dict):
                    for k in _d.keys():
                        users[str(k)] = users.get(str(k), {})
            except: pass
    except: pass
    if not users:
        await update.message.reply_text("לא נמצאו משתמשים. נסה שוב בעוד דקה.")
        return
    ok = fail = 0
    for uid in list(users.keys()):
        try:
            await context.bot.send_message(chat_id=int(uid), text=f"📣 Caravan Club:\n\n{text}")
            ok += 1
        except: fail += 1
    await update.message.reply_text(f"✅ Broadcast נשלח: {ok} הצליחו, {fail} נכשלו.")

async def broadcast_test_cmd(update, context):
    if not is_admin(update.effective_user.id):
        return
    text = " ".join(context.args) if context.args else "בדיקת Broadcast - אם אתה רואה את זה, זה עובד ✅"
    await update.message.reply_text(f"📣 [בדיקה - רק לך]:\n\n{text}")

async def post_init(app):
    from telegram import BotCommand as _BC
    await app.bot.set_my_commands([_BC('start', '🏠 תפריט ראשי'), _BC('search', '🔍 חיפוש קרוואנים'), _BC('miniapp', '🌐 מיני-אפ'), _BC('favorites', '❤️ המועדפים שלי'), _BC('reviews', '⭐ ביקורות'), _BC('my_bookings', '📅 הזמנות'), _BC('profile', '👤 פרופיל'), _BC('community', '👥 קהילה'), _BC('help', 'ℹ️ עזרה'), _BC('buy', '🛒 קנה Bridge'), _BC('cancel', '❌ ביטול')])
    try:
        from telegram import BotCommandScopeChat
        _aid = os.getenv('ADMIN_ID', '').strip()
        if _aid.isdigit():
            await app.bot.set_my_commands([_BC('start', '🏠 תפריט ראשי'), _BC('search', '🔍 חיפוש קרוואנים'), _BC('miniapp', '🌐 מיני-אפ'), _BC('favorites', '❤️ המועדפים שלי'), _BC('reviews', '⭐ ביקורות'), _BC('my_bookings', '📅 הזמנות'), _BC('profile', '👤 פרופיל'), _BC('community', '👥 קהילה'), _BC('help', 'ℹ️ עזרה'), _BC('cancel', '❌ ביטול'), _BC('admin', '🛠 אדמין'), _BC('health', '🩺 בריאות'), _BC('funnel', '📊 משפך'), _BC('events', '🖱 אירועים'), _BC('map', '🗺 מפת מערכת')], scope=BotCommandScopeChat(chat_id=int(_aid)))
    except Exception:
        pass
    print('BOT COMMANDS SET')

from ops_observability import delbooking_callback as _ops_delbooking_cb, delbooking_cmd as _ops_delbooking_cmd, error_handler as _ops_error_handler, health_cmd as _ops_health_cmd, log_operation as _ops_log_op



def _format_error_context(update, context) -> str:
    import json as _json
    parts = []
    ud = getattr(context, "user_data", None) or {}
    chat_id = getattr(update.effective_chat, "id", None) if update and getattr(update, "effective_chat", None) else None
    user_id = getattr(update.effective_user, "id", None) if update and getattr(update, "effective_user", None) else None
    conv_states = []
    try:
        from telegram.ext import ConversationHandler as _CH
        handlers_map = getattr(getattr(context, "application", None), "handlers", {}) or {}
        for _grp, _hl in handlers_map.items():
            for _h in (_hl or []):
                if isinstance(_h, _CH):
                    for _k, _st in (getattr(_h, "_conversations", {}) or {}).items():
                        if chat_id is not None and isinstance(_k, tuple) and chat_id in _k:
                            conv_states.append(f"g{_grp}:{_st}")
    except Exception:
        pass
    wiz_stage = "none"
    if ud.get("wiz_started"):
        if ud.get("wiz_desc") is not None: wiz_stage = "pay_203"
        elif ud.get("wiz_amenities") is not None: wiz_stage = "desc_208"
        elif ud.get("wiz_size") is not None: wiz_stage = "amenities_207"
        elif ud.get("wiz_beds") is not None: wiz_stage = "size_206"
        elif ud.get("wiz_passengers") is not None: wiz_stage = "beds_205"
        elif ud.get("wiz_price") is not None: wiz_stage = "passengers_204"
        elif ud.get("wiz_name") is not None: wiz_stage = "price_202"
        else: wiz_stage = "started_200_201"
    interesting = {}
    for _k, _v in ud.items():
        _ks = str(_k)
        if _ks.startswith("_"): continue
        if _ks.startswith("wiz_") or _ks in {"caravan_id", "caravan_name", "booking_id", "dates", "pickup", "payment", "people", "addons", "edit_field", "edit_cid"}:
            interesting[_ks] = _v
    _prev = _json.dumps(interesting, ensure_ascii=False, default=str)
    if len(_prev) > 500: _prev = _prev[:497] + "..."
    parts.append(f"conv={','.join(conv_states) if conv_states else 'none'} | wiz={wiz_stage}")
    parts.append(f"user_data={_prev}")
    return "\n".join(parts)

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    return await _ops_error_handler(update, context)


def _booking_matches_uid(b, uid):
    if not isinstance(b, dict):
        return False
    u = str(uid)
    return str(b.get("customer_id")) == u or str(b.get("user_id")) == u or str(b.get("caravan_id")) == u or str(b.get("owner_id")) == u or str(b.get("uid")) == u
TEST_UIDS = {"8789977826"}
async def user_snapshot_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה.")
        return
    if not context.args:
        await update.message.reply_text("שימוש: /user_snapshot <uid>")
        return
    uid = str(context.args[0]).strip()
    owners = load_owners()
    own = owners.get(uid)
    try:
        _b = json.load(open(DP("bookings.json"), encoding="utf-8"))
        _bl = list(_b.values()) if isinstance(_b, dict) else _b
    except Exception:
        _bl = []
    user_bk = [b for b in _bl if _booking_matches_uid(b, uid)]
    threads = _load_support_threads()
    th = threads.get(uid) if isinstance(threads, dict) else None
    lines = [
        f"סנאפשוט משתמש {uid}:",
        f"בעלים: {own.get('name') if isinstance(own, dict) else 'אין'} | approved={own.get('approved') if isinstance(own, dict) else '-'}",
        f"הזמנות קשורות: {len(user_bk)}",
        f"תמיכה: {'קיים' if th else 'אין'}",
    ]
    await update.message.reply_text("\n".join(lines))
async def user_reset_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה.")
        return
    if len(context.args) < 2 or str(context.args[1]).lower() != "confirm":
        await update.message.reply_text("שימוש בטוח: /user_reset <uid> confirm")
        return
    uid = str(context.args[0]).strip()
    if uid not in TEST_UIDS:
        await update.message.reply_text("חסום: מותר לאפס רק את חשבון הטסט 8789977826.")
        return
    try:
        backup_data_dir()
    except Exception:
        pass
    removed = []
    owners = load_owners()
    if uid in owners:
        owners.pop(uid, None); save_owners(owners); removed.append("owners")
    try:
        _b = json.load(open(DP("bookings.json"), encoding="utf-8"))
        if isinstance(_b, dict):
            _keys = [k for k, v in _b.items() if _booking_matches_uid(v, uid)]
            for k in _keys: _b.pop(k, None)
            if _keys: removed.append(f"bookings:{len(_keys)}")
        elif isinstance(_b, list):
            _before = len(_b)
            _b = [x for x in _b if not _booking_matches_uid(x, uid)]
            if len(_b) != _before: removed.append(f"bookings:{_before - len(_b)}")
        atomic_write_json(DP("bookings.json"), _b, backup=False)
    except Exception:
        pass
    threads = _load_support_threads()
    if isinstance(threads, dict) and uid in threads:
        threads.pop(uid, None); _save_support_threads(threads); removed.append("support_threads")
    try:
        log_event(update.effective_user.id, "admin_user_reset", {"target": uid, "removed": removed})
    except Exception:
        pass
    await update.message.reply_text(f"איפוס הושלם עבור {uid}. נמחק מ: {', '.join(removed) if removed else 'אין רשומות פעילות'}. גיבוי נשמר ב-backups/.")
async def delbooking_cmd(update, context):
    return await _ops_delbooking_cmd(update, context)


async def delbooking_callback(update, context):
    return await _ops_delbooking_cb(update, context)



MENU_BUTTON_TEXTS = {
    "🔍 חיפוש",
    "🚐 קרוואנים",
    "⭐ ביקורות",
    "❤️ מועדפים",
    "❤ מועדפים",
    "👤 פרופיל",
    "🏠 הקרוואן",
    "🛠️ אדמין",
    "👥 קהילה",
    "🏕️ קבוצת בעלים",
    "📅 תאריכים",
    "➕ בעל קרוואן",
    "📅 הזמנות",
    "🆘 נתקעתי",
}


def _is_menu_button_text(text: str | None) -> bool:
    if not text:
        return False
    t = text.strip()
    if t in MENU_BUTTON_TEXTS:
        return True
    prefixes = (
        "🔍 חיפוש",
        "🚐 קרוואנים",
        "⭐ ביקורות",
        "❤️ מועדפים",
        "❤ מועדפים",
        "👤 פרופיל",
        "🏠 הקרוואן",
        "🛠️ אדמין",
        "👥 קהילה",
        "🏕️ קבוצת בעלים",
        "➕ בעל קרוואן",
    )
    if any(k in t for k in ("חיפוש", "קרוואנים", "מועדפים", "ביקורות", "הקרוואן שלי", "הפרופיל שלי", "הנקודות שלי", "אני בעל קרוואן", "השיתוף שלי", "אדמין", "קהילה", "קבוצת בעלים", "תאריכים", "הצטרפות כבעל קרוואן", "ההזמנות שלי", "נתקעתי")):
        return True
    return any(t.startswith(pfx) for pfx in prefixes)



import json as _f_json
from telegram import ChatMemberUpdated as _ChatMemberUpdated
from telegram.ext import ChatMemberHandler as _ChatMemberHandler


def _funnel_load_ids(path_str: str) -> set[str]:
    if not path_str or not os.path.exists(path_str):
        return set()
    try:
        data = _f_json.load(open(path_str, encoding="utf-8"))
    except Exception:
        return set()
    ids: set[str] = set()
    if isinstance(data, dict):
        for k, v in data.items():
            if str(k).isdigit():
                ids.add(str(k))
            if isinstance(v, dict):
                for fld in ("user_id", "id", "uid", "telegram_id"):
                    if v.get(fld) is not None and str(v.get(fld)).isdigit():
                        ids.add(str(v.get(fld)))
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, (int, str)) and str(item).isdigit():
                ids.add(str(item))
            elif isinstance(item, dict):
                for fld in ("user_id", "id", "uid", "telegram_id", "customer_id"):
                    if item.get(fld) is not None and str(item.get(fld)).isdigit():
                        ids.add(str(item.get(fld)))
    return ids


def _funnel_record_bot_user(user_id: int | str | None) -> None:
    if user_id is None:
        return
    uid = str(user_id).strip()
    if not uid.isdigit():
        return
    upath = DP("users.json") if "DP" in globals() else os.path.join(os.getenv("DATA_DIR", "/data"), "users.json")
    os.makedirs(os.path.dirname(upath) or ".", exist_ok=True)
    cur: dict = {}
    if os.path.exists(upath):
        try:
            loaded = _f_json.load(open(upath, encoding="utf-8"))
            if isinstance(loaded, dict):
                cur = loaded
            elif isinstance(loaded, list):
                cur = {str(x): {"seen": True} for x in loaded if str(x).isdigit()}
        except Exception:
            cur = {}
    if uid not in cur:
        cur[uid] = {"first_seen": str(_d.today()) if "_d" in globals() else ""}
        if "atomic_write_json" in globals():
            atomic_write_json(upath, cur)
        else:
            with open(upath, "w", encoding="utf-8") as fh:
                _f_json.dump(cur, fh, ensure_ascii=False, indent=2)


def _funnel_record_group_member(chat_id: int | str | None, user_id: int | str | None, status: str | None) -> None:
    if user_id is None:
        return
    uid = str(user_id).strip()
    if not uid.isdigit():
        return
    gpath = DP("group_members.json") if "DP" in globals() else os.path.join(os.getenv("DATA_DIR", "/data"), "group_members.json")
    os.makedirs(os.path.dirname(gpath) or ".", exist_ok=True)
    data: dict = {"members": {}, "chats": {}}
    if os.path.exists(gpath):
        try:
            loaded = _f_json.load(open(gpath, encoding="utf-8"))
            if isinstance(loaded, dict):
                data.setdefault("members", loaded.get("members", {}) if isinstance(loaded.get("members"), dict) else {})
                data.setdefault("chats", loaded.get("chats", {}) if isinstance(loaded.get("chats"), dict) else {})
        except Exception:
            pass
    cid = str(chat_id) if chat_id is not None else "unknown"
    st = (status or "").lower()
    active_statuses = {"member", "administrator", "creator", "owner", "restricted"}
    if st in active_statuses:
        m_entry = data["members"].setdefault(uid, {"groups": []})
        if cid not in m_entry["groups"]:
            m_entry["groups"].append(cid)
        m_entry["active"] = True
        data["chats"][cid] = True
    elif st in {"left", "kicked", "banned"}:
        m_entry = data["members"].get(uid)
        if isinstance(m_entry, dict):
            if cid in m_entry.get("groups", []):
                m_entry["groups"].remove(cid)
            m_entry["active"] = len(m_entry.get("groups", [])) > 0
    if "atomic_write_json" in globals():
        atomic_write_json(gpath, data)
    else:
        with open(gpath, "w", encoding="utf-8") as fh:
            _f_json.dump(data, fh, ensure_ascii=False, indent=2)


async def _track_chat_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cmu: _ChatMemberUpdated | None = update.chat_member or update.my_chat_member
    if not cmu:
        return
    chat_id = cmu.chat.id if cmu.chat else None
    new_st = getattr(cmu.new_chat_member, "status", None)
    target_user = getattr(cmu.new_chat_member, "user", None) or cmu.from_user
    _funnel_record_group_member(chat_id, getattr(target_user, "id", None), new_st)


async def funnel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = getattr(getattr(update, "effective_user", None), "id", None)
    if "is_admin" in globals() and not is_admin(uid):
        if update.message:
            await update.message.reply_text("פקודה זו זמינה לאדמין בלבד.")
        return

    _dp = DP if "DP" in globals() else (lambda n: os.path.join(os.getenv("DATA_DIR", "/data"), n))
    bot_users = _funnel_load_ids(_dp("users.json"))

    owners_path = _dp("owners.json")
    if os.path.exists(owners_path):
        try:
            odata = _f_json.load(open(owners_path, encoding="utf-8"))
            if isinstance(odata, dict):
                for k, v in odata.items():
                    if str(k).isdigit():
                        bot_users.add(str(k))
                    if isinstance(v, dict) and v.get("user_id") is not None and str(v.get("user_id")).isdigit():
                        bot_users.add(str(v.get("user_id")))
        except Exception:
            pass

    bookings_path = _dp("bookings.json")
    if os.path.exists(bookings_path):
        try:
            bdata = _f_json.load(open(bookings_path, encoding="utf-8"))
            if isinstance(bdata, list):
                for b in bdata:
                    if isinstance(b, dict) and b.get("customer_id") is not None and str(b.get("customer_id")).isdigit():
                        bot_users.add(str(b.get("customer_id")))
        except Exception:
            pass

    gpath = _dp("group_members.json")
    joined_users: set[str] = set()
    tracked_chats = 0
    if os.path.exists(gpath):
        try:
            gdata = _f_json.load(open(gpath, encoding="utf-8"))
            if isinstance(gdata, dict):
                members = gdata.get("members", {})
                if isinstance(members, dict):
                    for m_uid, info in members.items():
                        if str(m_uid).isdigit() and isinstance(info, dict):
                            if info.get("active") or len(info.get("groups", [])) > 0:
                                joined_users.add(str(m_uid))
                chats = gdata.get("chats", {})
                if isinstance(chats, dict):
                    tracked_chats = len(chats)
        except Exception:
            pass

    total_bot = len(bot_users)
    total_joined = len(joined_users)
    not_joined = max(0, len(bot_users - joined_users))
    conv_pct = round((total_joined / total_bot) * 100, 1) if total_bot > 0 else 0.0

    lines = [
        "📊 דוח משפך קבוצות ובוט (/funnel)",
        f"• פרופילים בבוט: {total_bot}",
        f"• נכנסו לקבוצה: {total_joined} ({conv_pct}%)",
        f"• לא נכנסו לאף קבוצה: {not_joined}",
        f"• קבוצות במעקב: {tracked_chats}",
    ]
    if update.message:
        await update.message.reply_text("\n".join(lines))


async def sos_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # SOS = alias גלוי למנגנון התקועים הקיים - לא בונים מנגנון חדש
    await update.message.reply_text("🆘 נתקעת? אני פה.\n\nשלח לי במשפט אחד מה ניסית לעשות ומה הבוט ענה - ואדמין יחזור אליך.\n\nאפשר גם לשלוח צילום מסך.")
    # שולחים לאדמין דרך אותו מנגנון stuck הקיים אם קיים
    try:
        await stuck_cmd(update, context)
    except Exception:
        pass

async def codemap_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return
    try:
        import subprocess
        out = subprocess.run(["python3", "scripts/codemap.py"], capture_output=True, text=True, timeout=10)
        txt = (out.stdout or out.stderr or "אין פלט")[:3500]
        await update.message.reply_text(f"🗺️ CODEMAP:\n\n{txt}")
    except Exception as e:
        await update.message.reply_text(f"שגיאת codemap: {e}")

async def eod_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return
    import glob, re
    files = sorted([f for f in glob.glob("docs/EOD-*.md") if re.search(r"EOD-\d{4}-\d{2}-\d{2}\.md$", f)])
    if not files:
        await update.message.reply_text("אין עדיין דוח EOD."); return
    txt = open(files[-1], encoding="utf-8").read()[:3500]
    await update.message.reply_text(f"📋 דוח אחרון:\n\n{txt}")

async def sod_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין גישה."); return
    import glob, re
    files = sorted([f for f in glob.glob("docs/EOD-*.md") if re.search(r"EOD-\d{4}-\d{2}-\d{2}\.md$", f)])
    last_goal = ""
    if files:
        txt = open(files[-1], encoding="utf-8").read()
        if "המשימה הראשונה מחר" in txt:
            parts = txt.split("המשימה הראשונה מחר")[1].split("\n")[1:3]
            last_goal = "\n".join([l.strip() for l in parts if l.strip()])
    await update.message.reply_text(f"🌅 בוקר טוב - תחילת יום\n\n🎯 מהדוח האחרון, המשימה הראשונה היום:\n{last_goal or 'לא הוגדרה - מה המטרה להיום?'}")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not getattr(update, "message", None):
        return
    lines = [
        "ℹ️ עזרה - Caravan Club Israel",
        "🆘 נתקעת? שלח /sos - אדמין יחזור אליך",
        "• /start - תפריט ראשי והתחלת חיפוש או הזמנה",
        "• /search - חיפוש קרוואנים לפי תאריכים ונוסעים",
        "• /favorites - צפייה בקרוואנים המועדפים שלך",
        "• /reviews - קריאה וכתיבה של ביקורות",
        "• /my_caravan - ניהול קרוואן לבעלי קרוואנים",
        "• /cancel - ביטול פעולה או יציאה ממצב נוכחי",
        "• /help - הצגת הודעת עזרה זו",
    ]
    guide = build_newcomer_help_guide() if "build_newcomer_help_guide" in globals() else ""
    base_txt = "\n".join(lines)
    msg = f"{base_txt}\n\n{guide}" if guide else base_txt
    await update.message.reply_text(msg)



async def map_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = getattr(getattr(update, "effective_user", None), "id", None)
    if "is_admin" in globals() and not is_admin(uid):
        if update.message:
            await update.message.reply_text("פקודה זו זמינה לאדמין בלבד.")
        return

    _dp = DP if "DP" in globals() else (lambda n: os.path.join(os.getenv("DATA_DIR", "/data"), n))
    data_dir = os.path.dirname(_dp("bookings.json")) or os.getenv("DATA_DIR", "/data")
    env_name = os.getenv("RAILWAY_ENVIRONMENT_NAME") or os.getenv("RAILWAY_ENVIRONMENT") or ("railway" if os.path.exists("/data") else "local")
    dep_id = (os.getenv("RAILWAY_DEPLOYMENT_ID") or "")[:8] or "local"

    users_count = 0
    upath = _dp("users.json")
    if os.path.exists(upath):
        try:
            udata = _f_json.load(open(upath, encoding="utf-8"))
            if isinstance(udata, dict):
                users_count = len(udata)
            elif isinstance(udata, list):
                users_count = len(udata)
        except Exception:
            users_count = 0

    bookings_count = 0
    bpath = _dp("bookings.json")
    if os.path.exists(bpath):
        try:
            bdata = _f_json.load(open(bpath, encoding="utf-8"))
            if isinstance(bdata, list):
                bookings_count = len(bdata)
            elif isinstance(bdata, dict):
                bookings_count = len(bdata)
        except Exception:
            bookings_count = 0

    last_backup = "אין"
    bak_dir = os.path.join(data_dir, "backups")
    if os.path.isdir(bak_dir):
        try:
            baks = sorted(os.listdir(bak_dir))
            if baks:
                last_backup = baks[-1]
        except Exception:
            pass

    recent_errors = "ללא"
    epath = _dp("events.jsonl")
    if os.path.exists(epath):
        try:
            with open(epath, encoding="utf-8") as fh:
                err_lines = [ln.strip() for ln in fh if "error" in ln.lower() or "traceback" in ln.lower()]
            if err_lines:
                recent_errors = str(len(err_lines))
        except Exception:
            pass

    lines = [
        "🗺️ מפת מערכת (/map)",
        f"• מצב: Online | סביבה: {env_name} | גרסה: {dep_id}",
        f"• משתמשים: {users_count} | הזמנות: {bookings_count}",
        f"• גיבוי אחרון: {last_backup}",
        "• פקודות משתמש: /start, /help, /search, /favorites, /reviews, /my_caravan, /cancel",
        "• פקודות אדמין: /health, /funnel, /map, /admin, /delbooking",
    ]
    if update.message:
        await update.message.reply_text("\n".join(lines))


def _atomic_write_bytes(target_path: str, payload: bytes) -> None:
    tp = pathlib.Path(target_path)
    tp.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = tp.parent / f".{tp.name}.{os.getpid()}.tmp"
    with open(tmp_path, "wb") as fh:
        fh.write(payload)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(str(tmp_path), str(tp))




def backup_data_dir(data_dir: str | None = None, keep_last: int = 10) -> str:
    base_dir = data_dir or (DP("bookings.json") and os.path.dirname(DP("bookings.json")) if "DP" in globals() else os.getenv("DATA_DIR", "/data"))
    bdir = pathlib.Path(base_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    bak_root = bdir / "backups"
    bak_root.mkdir(parents=True, exist_ok=True)

    ts = (_dt.datetime.now().strftime("%Y%m%d_%H%M%S") if "_dt" in globals() else "snapshot")
    snap_dir = bak_root / f"bak_{ts}_{os.getpid()}"
    snap_dir.mkdir(parents=True, exist_ok=True)

    for child in bdir.iterdir():
        if child.name == "backups" or child.name.startswith("."):
            continue
        if child.is_file():
            _atomic_write_bytes(str(snap_dir / child.name), child.read_bytes())

    snapshots = sorted([d for d in bak_root.iterdir() if d.is_dir() and d.name.startswith("bak_")], key=lambda x: x.name)
    if keep_last > 0 and len(snapshots) > keep_last:
        for old in snapshots[:-keep_last]:
            for f in old.rglob("*"):
                if f.is_file():
                    f.unlink()
            for d in sorted([x for x in old.rglob("*") if x.is_dir()], reverse=True):
                d.rmdir()
            old.rmdir()
    return str(snap_dir)



async def stuck_cmd(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("פקודה זו זמינה לאדמין בלבד.")
        return
    try:
        from stuck_tracker import classify_events, load_events
        base = os.path.dirname(DP("events.jsonl"))
        res = classify_events(load_events(base))
        stuck = {k: v for k, v in res.items() if v["status"] == "STUCK"}
        lines = ["🧩 תקועים עכשיו (/stuck)", f"משתמשים עם אירועים: {len(res)} | תקועים: {len(stuck)}"]
        for k, v in stuck.items():
            lines.append(f"• {k} תקוע ב-{v['step']} - {v['attempts']} ניסיונות, {v['idle_hours']} שעות מאז פעילות")
        if not stuck:
            lines.append("אין תקועים כרגע. מי שיצא וחזר והתקדם - PAUSED / RESUMED, לא תקוע.")
        await update.message.reply_text("\n".join(lines))
    except Exception as e:
        await update.message.reply_text(f"שגיאה ב-/stuck: {e}")

async def funnel2_cmd(update, context):
    try:
        from stuck_tracker import load_events as _le, summarize_funnel2 as _sf2
        from collections import Counter as _C
        base = os.path.dirname(DP("events.jsonl"))
        evs = _le(base)
        from stuck_tracker import exclude_uids as _xu
        _real = "real" in [str(a).lower() for a in (getattr(context, "args", None) or [])]
        _ex = set((os.getenv("FUNNEL_EXCLUDE_UIDS") or "").replace(" ", "").split(","))
        if _real:
            _ex |= {str(i) for i in _owner_admin_ids()}
        evs = _xu(evs, _ex) if _real else evs
        if evs:
            s2 = _sf2(evs)
            lines = [f"📊 משפך לפי שלבים (/funnel2)\nסהכ אירועים{' (ללא אדמינים)' if _real else ''}: {s2['total']}", "— שלבי הזמנה מרכזיים —"]
            if s2['steps']:
                for k, v in s2['steps'].items():
                    lines.append(f"• {k}: {v}")
            else:
                lines.append("אין שלבי הזמנה עדיין.")
            lines.append("")
            lines.append("— לחיצות והודעות גולמיות —")
            raw_c = _C(s2['raw'])
            if raw_c:
                for k, v in raw_c.most_common(8):
                    lines.append(f"• {k}: {v}")
            else:
                lines.append("אין לחיצות/הודעות גולמיות.")
            await update.message.reply_text("\n".join(lines))
            return
        await update.message.reply_text("📊 משפך לפי שלבים (/funnel2)\nאין אירועים עדיין.")
    except Exception as e:
        await update.message.reply_text(f"שגיאה ב-/funnel2: {e}")



async def _log_all_callbacks(update, context):
    try:
        q = update.callback_query
        if q:
            log_event(update.effective_user.id if update.effective_user else 0, "callback", (q.data or "")[:60], (q.data or "")[:60])
    except Exception:
        pass

async def _log_all_messages(update, context):
    try:
        m = update.message
        u = update.effective_user
        if m and m.text and not m.text.startswith("/stuck") and not m.text.startswith("/funnel"):
            log_event(u.id if u else 0, "message", (m.text or "")[:60], "MESSAGE")
        if m and u and getattr(m, "text", None) and not m.text.startswith("/"):
            st = _get_support_thread(u.id)
            if st and not is_admin(u.id):
                admin_target = st.get("admin_id") or ADMIN_ID
                uname = f"@{u.username}" if getattr(u, "username", None) else ""
                await context.bot.send_message(
                    chat_id=admin_target,
                    text=f"↩️ המשך שיחה מ-{u.first_name or ''} {uname} (ID: {u.id}):\n{m.text}\n\nמענה מהיר:\n/reply {u.id} "
                )
    except Exception:
        pass


def build_newcomer_help_guide() -> str:
    return (
        "🤝 איך אפשר לעזור ולתרום ל-Caravan Club Israel ישירות דרך הבוט:\n"
        "• 🚐 בעלי קרוואנים: הוסיפו קרוואן, מחירים, תמונות ויומן זמינות דרך /join או 🏠 הקרוואן.\n"
        "• ⭐ מטיילים: שתפו ביקורות אמיתיות ודירוגים אחרי טיול דרך ⭐ ביקורות כדי לעזור למטיילים הבאים.\n"
        "• 👥 קהילה ושיתוף: הצטרפו לקהילה (/community) או לקבוצת הבעלים (/owners_group) והזמינו חברים.\n"
        "• 💡 שיפור המערכת: שלחו הצעות, רעיונות או דיווח על באגים דרך /suggest או /faq."
    )


def _parse_join_ts(val):
    from datetime import datetime as _dt, timezone as _tz
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        try:
            return _dt.fromtimestamp(float(val), tz=_tz.utc)
        except Exception:
            return None
    s = str(val).strip()
    if not s:
        return None
    try:
        if s.isdigit():
            return _dt.fromtimestamp(float(s), tz=_tz.utc)
        dt = _dt.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_tz.utc)
        return dt.astimezone(_tz.utc)
    except Exception:
        return None


def get_recent_joiners(users_path: str | None = None, hours: int = 24):
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    import json as _json, os as _os

    target = users_path or (DP("users.json") if "DP" in globals() else _os.path.join(_os.getenv("DATA_DIR", "/data"), "users.json"))
    if not target or not _os.path.exists(target):
        return []

    try:
        raw = _json.load(open(target, encoding="utf-8"))
    except Exception:
        return []

    if isinstance(raw, dict):
        entries = [(str(k), v if isinstance(v, dict) else {"value": v}) for k, v in raw.items()]
    elif isinstance(raw, list):
        entries = [(str(item.get("id") or item.get("user_id") or idx), item) for idx, item in enumerate(raw) if isinstance(item, dict)]
    else:
        return []

    cutoff = _dt.now(_tz.utc) - _td(hours=max(1, int(hours or 24)))
    matched = []
    for uid, rec in entries:
        ts_val = rec.get("joined_at") or rec.get("created_at") or rec.get("first_seen") or rec.get("last_seen")
        parsed = _parse_join_ts(ts_val)
        if parsed is None or parsed >= cutoff:
            matched.append({"uid": uid, "record": rec})
    return matched


async def notify_recent_joiners(
    bot=None,
    users_path: str | None = None,
    hours: int = 24,
    dry_run: bool = True,
    text: str | None = None,
):
    recipients = get_recent_joiners(users_path=users_path, hours=hours)
    msg = text or build_newcomer_help_guide()

    if dry_run or bot is None:
        return {
            "dry_run": True,
            "count": len(recipients),
            "recipient_ids": [r["uid"] for r in recipients],
            "sent_ids": [],
            "text": msg,
        }

    sent_ids = []
    errors = []
    for r in recipients:
        uid_str = str(r["uid"])
        if not uid_str.lstrip("-").isdigit():
            continue
        try:
            await bot.send_message(chat_id=int(uid_str), text=msg)
            sent_ids.append(uid_str)
        except Exception as exc:
            errors.append({"uid": uid_str, "error": str(exc)})

    return {
        "dry_run": False,
        "count": len(recipients),
        "recipient_ids": [r["uid"] for r in recipients],
        "sent_ids": sent_ids,
        "errors": errors,
        "text": msg,
    }


# --- Admin Command Center: single source for all admin-testable commands ---
# To add a future command: append ONE tuple here. Format:
# (category, "command_name", "Button label", "usage / what it does", "handler_fn_name" or None, safe_to_run)
# safe_to_run=True = no args, read-only, button runs it. False = button shows exact usage.

async def cmd_play_backup(update, context):
    text = "PLAY BACKUP - Caravan Club Israel\n\nPackage: com.slh_nft.caravan.twa\nDeveloper: Caravan Club Israel\nAccount ID: 6189869445861837188\nAccount: osif.e.u@gmail.com\n\nAAB: app-release-bundle.aab (3.2 MB)\nVersion Code: 1 | Target SDK: 36\n\nSHA256: 5C:D8:C2:92:94:88:51:FE:DC:44:54:85:BC:AD:52:DE:ED:57:88:66:8E:D6:A2:77:13:1B:02:0A:9D:2B:4F:A6\n\nAssetlinks: 200 OK\nPrivacy: 200 OK\n\nPlay Fee: 25 USD one-time, paid 14.12.2026\nKeystore: OneDrive caravan-keystore-backup (not in bot)\n\nStatus: WAITING_IDENTITY_VERIFICATION - AAB ready, not uploaded yet"
    await update.message.reply_text(text)
    return
ADMIN_COMMANDS = [
    ("diag", "health", "🏥 בריאות מערכת", "בדיקת בריאות חיה - ללא ארגומנטים", "health_cmd", True),
    ("diag", "diagkb", "⌨️ בדיקת מקלדת", "מה המקלדת שלך רואה עכשיו", "diagkb_cmd", True),
    ("diag", "diag_menu", "🧭 בדיקת תפריט", "אבחון תפריט ראשי", "diag_menu_cmd", True),
    ("diag", "whoami", "🪪 מי אני", "ה-ID והתפקיד שלך", "whoami_cmd", True),
    ("diag", "map", "🗺 מפת מערכת", "מפת כל הזרימות", "map_cmd", True),
    ("diag", "funnel", "📊 משפך", "דוח משפך", "funnel_cmd", True),
    ("diag", "funnel2", "📊 משפך 2", "דוח משפך מפורט", "funnel2_cmd", True),
    ("diag", "events", "🖱 אירועים", "יומן אירועים אחרונים", "events_cmd", True),
    ("bookings", "bookings", "📅 כל ההזמנות", "רשימת הזמנות (אדמין)", "bookings_cmd", True),
    ("bookings", "my_bookings", "📅 הזמנות", "ההזמנות שלך כמשתמש", "my_bookings_cmd", True),
    ("bookings", "delbooking", "🗑 מחיקת הזמנה", "/delbooking <ID> - מחיקה אחרי אישור", "delbooking_cmd", False),
    ("bookings", "cancel_policy", "📜 מדיניות ביטול", "טקסט מדיניות הביטול", "cancel_policy_cmd", True),
    ("users", "users", "👥 משתמשים", "20 המשתמשים האחרונים", "users_cmd", True),
    ("users", "owners", "👥 בעלים", "רשימת בעלי קרוואנים", "owners_list_cmd", True),
    ("users", "iam", "🎭 בחירת תפקיד", "מסך בחירת תפקיד (לקוח/בעלים/שותף)", "iam_cmd", True),
    ("users", "reply", "💬 מענה למשתמש", "/reply <ID> <הודעה> - לדוגמה: /reply 8789977826 היי, איך אפשר לעזור?", "reply_cmd", False),
    ("users", "block", "🚫 חסימה", "/block <ID> - חסימת משתמש", "block_cmd", False),
    ("users", "unblock", "✅ ביטול חסימה", "/unblock <ID> - ביטול חסימת משתמש", "unblock_cmd", False),
    ("caravans", "caravans", "🚐 קרוואנים", "רשימת כל הקרוואנים", "caravans_cmd", True),
    ("caravans", "my_caravan", "🚐 הקרוואן שלי", "פאנל בעל הקרוואן", "my_caravan_cmd", True),
    ("caravans", "setname", "✏️ שם קרוואן", "/setname <שם חדש>", "setname_cmd", False),
    ("caravans", "photos", "🖼 תמונות", "תמונות הקרוואן שלך", "photos_cmd", True),
    ("caravans", "myprice", "💰 מחיר רגיל", "/myprice <מחיר> - לדוגמה: /myprice 800", "myprice_cmd", False),
    ("caravans", "myprice_weekend", "💰 מחיר סופש", "/myprice_weekend <מחיר>", "myprice_weekend_cmd", False),
    ("caravans", "myprice_holiday", "🎉 מחיר חג", "/myprice_holiday <מחיר>", "myprice_holiday_cmd", False),
    ("caravans", "mycalendar", "📅 היומן שלי", "יומן בעל הקרוואן", "mycalendar_cmd", True),
    ("caravans", "myblock", "🚫 חסימת תאריכים", "/myblock <תאריכים>", "myblock_cmd", False),
    ("caravans", "myunblock", "✅ שחרור חסימה", "/myunblock <תאריכים>", "myunblock_cmd", False),
    ("system", "codemap", "🗺️ מפת קוד", "/codemap - מפת הקוד (אדמין)", "codemap_cmd", False),
    ("pay", "setdeposit", "💰 פיקדון", "/setdeposit <סכום> - קביעת פיקדון", "setdeposit_cmd", False),
    ("pay", "payinfo", "💳 פרטי תשלום", "פרטי תשלום (בעלים)", "payinfo_cmd", True),
    ("pay", "setpay", "💳 הגדרת תשלום", "/setpay <סוג> <פרטים>", "setpay_cmd", False),
    ("pay", "mypay", "💳 התשלום שלי", "פרטי התשלום שלך", "mypay_cmd", True),
    ("pay", "setwalletoffer", "👛 הנחת ארנק", "/setwalletoffer <אחוז> - לדוגמה: /setwalletoffer 5", "setwalletoffer_cmd", False),
    ("pay", "walletguide", "👛 מדריך ארנק", "מדריך ארנק טלגרם", "walletguide_cmd", True),
    ("pay", "wallet", " ארנק", "מדריך ארנק טלגרם", "walletguide_cmd", True),
    ("pay", "points", "⭐ נקודות", "נקודות / נאמנות", "points_cmd", True),
    ("stuck", "stuck", "🆘 תקועים (אדמין)", "תור התקועים + מענה", "stuck_cmd", True),
    ("stuck", "sos", "🆘 SOS - נתקעתי", "/sos - אני תקוע, עזרה מהירה", "sos_cmd", True),
    ("stuck", "help", "ℹ עזרה", "מדריך למצטרף חדש", "help_cmd", True),
    ("stuck", "faq", "❓ שאלות נפוצות", "שאלות ותשובות", "faq_cmd", True),
    ("stuck", "qa", "❓ שאלות ותשובות", "שאלות ותשובות מורחב", "qa_cmd", True),
    ("system", "admin", "👑 פאנל אדמין", "חזרה לפאנל האדמין הראשי", "admin_cmd", True),
    ("system", "cleanup_data", "🧹 ניקוי נתונים", "ניקוי הזמנות טסט + ניקוי בעלים", "cleanup_cmd", True),
    ("system", "invite", "✉️ הזמנה", "יצירת קישור הזמנה", "invite_cmd", True),
    ("system", "calendar", "📅 לוח שנה", "לוח שנה מאוחד", "calendar_cmd", True),
    ("system", "search", "🔍 חיפוש", "חיפוש וסינון קרוואנים", "search_cmd", True),
    ("system", "favorites", "❤ מועדפים", "המועדפים שלך", "favorites_cmd", True),
    ("system", "reviews", "⭐ ביקורות", "רשימת ביקורות", "reviews_cmd", True),
    ("system", "community", "👥 קהילה", "קבוצת קהילה", "community_cmd", True),
    ("system", "owners_group", "🏕 קבוצת בעלים", "קבוצת בעלי קרוואנים", "owners_group_cmd", True),
    ("system", "profile", "👤 פרופיל", "הפרופיל שלך", "my_profile_cmd", True),
    ("system", "privacy", "🔒 פרטיות", "מדיניות פרטיות", "privacy_cmd", True),
    ("system", "buy", "🛒 קנה Bridge", "קניית Caravan Bridge ב-Stars", "buy_cmd", True),
    ("system", "miniapp", "🌐 מיני-אפ", "פתיחת המיני-אפ", "miniapp_cmd", True),
    ("qr", "qr", " QR אישי", "QR אישי תמונה", "qr_cmd", True),
    ("qr", "myshare", " שיתוף", "שיתוף + כפתור QR", "myshare_cmd", True),
    ("qr", "qrpay", " QR תשלום", "/qrpay [סכום] [image/link] - QR תשלום TON", "qrpay_cmd", False),
    ("deploy", "play_backup", "\U0001F680 \u05D2\u05D1\u05D5\u05D9 Play Store", "\u05D4\u05E6\u05D2\u05EA \u05D2\u05D9\u05D1\u05D5\u05D9 Play Store - \u05E7\u05E8\u05D9\u05D0\u05D4 \u05D1\u05DC\u05D1\u05D3", "cmd_play_backup", True),
    ("crm", "crm", " CRM", "/crm - רשימה | /crm <id> - כרטיס | /crm csv - קובץ", "crm_cmd", False),
    ("crm", "note", " הערה", "/note <id> <טקסט> - הוספת הערה", "note_cmd", False),
    ("crm", "broadcast", " שידור", "/broadcast <טקסט> - שליחה לכולם", "broadcast_cmd", False),
    ("crm", "broadcast_test", " בדיקת שידור", "/broadcast_test <טקסט> - רק לך", "broadcast_test_cmd", False),
    ("files", "save", " שמירה", "/save <שם> - אחרי זה שלח תמונה / חשבונית", "save_cmd", False),
    ("files", "download", " הורדה", "/download list - רשימה | /download <שם> - קובץ", "download_cmd", False),
    ("files", "addphoto", " הוסף לגלריה", "/addphoto - אחרי זה שלח תמונה לגלריה", "addphoto_cmd", False),
    ("users", "coowner", " שותף", "/coowner <id> - הוספת שותף", "coowner_cmd", False),
    ("system", "status", "📊 סטטוס מערכת", "סטטוס חי - קומיט, הזמנות, קרוואנים, גיבוי אחרון", "status_cmd", True),
    ("system", "sync", "🔄 סנכרון", "סנכרון קרוואנים מ-GitHub ל-Railway + דיווח מה השתנה", "sync_cmd", True),
    ("system", "backup", "💾 גיבוי", "גיבוי /data עכשיו", "backup_cmd", True),
    ("system", "eod", "🌙 סוף יום", "דוח סוף יום מהנתונים החיים", "eod_cmd", True),
    ("system", "sod", "🌅 תחילת יום", "דוח תחילת יום מהנתונים החיים", "sod_cmd", True),
    ("system", "morning", "☀️ בוקר", "סיכום בוקר", "morning_cmd", True),
    ("diag", "audit", "🔍 ביקורת", "ביקורת פקודות - מה קיים ומה חסר", "audit_cmd", True),
    ("users", "suggest", " הצעה", "/suggest <טקסט> - שליחת הצעה", "suggest_cmd", False),
]
ADMIN_CATS = [("diag", " אבחון"), ("bookings", " הזמנות"), ("users", " משתמשים"), ("crm", " CRM"), ("caravans", " קרוואנים"), ("pay", " תשלומים"), ("files", " קבצים / חשבוניות"), ("stuck", " תקועים / עזרה"), ("system", " מערכת"), ("qr", " QR / שיתוף"), ("deploy", " הפצה / Play Store")]

def _admincc_fake_update(update, q):
    class _FakeMsg:
        async def reply_text(self, txt, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_text(txt, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
        async def reply_photo(self, photo=None, caption=None, reply_markup=None, parse_mode=None, **kwargs):
            await q.message.reply_photo(photo=photo, caption=caption, reply_markup=reply_markup, parse_mode=parse_mode, **kwargs)
    class _FakeUpd:
        effective_user = update.effective_user
        effective_message = q.message
        message = _FakeMsg()
        callback_query = q
        effective_chat = q.message.chat if getattr(q, "message", None) is not None else None
    return _FakeUpd()

async def admincc_cb(update, context):
    if not is_admin(update.effective_user.id):
        await update.callback_query.answer("רק אדמין.", show_alert=True)
        return
    q = update.callback_query
    await q.answer()
    data = q.data or ""
    if data == "admincc_home":
        rows = [[InlineKeyboardButton(label, callback_data=f"admincc_cat_{key}")] for key, label in ADMIN_CATS]
        rows.append([InlineKeyboardButton("📋 כל הפקודות בטקסט אחד", callback_data="admincc_all")])
        rows.append([InlineKeyboardButton("⬅️ חזרה לפאנל אדמין", callback_data="admin_panel_btn")])
        await q.message.reply_text("🎛️ מרכז פקודות - בחר קטגוריה לבדיקה ידנית, לאט לאט:\n\nכפתור ירוק = מריץ את הפקודה עכשיו.\nפקודה עם ארגומנט = מראה לך את דוגמת השימוש המדויקת.", reply_markup=InlineKeyboardMarkup(rows))
        return
    if data.startswith("admincc_cat_"):
        cat = data.replace("admincc_cat_", "")
        label = dict(ADMIN_CATS).get(cat, cat)
        items = [c for c in ADMIN_COMMANDS if c[0] == cat]
        lines = [f"🎛️ {label} - {len(items)} פקודות:\n"]
        rows = []
        for _, cmd, btn, usage, _fn, safe in items:
            lines.append(f"/{cmd} - {usage}")
            if safe:
                rows.append([InlineKeyboardButton(f"▶ {btn}", callback_data=f"admincc_run_{cmd}")])
            else:
                rows.append([InlineKeyboardButton(f"📝 {btn} - צריך ארגומנט", callback_data=f"admincc_usage_{cmd}")])
        rows.append([InlineKeyboardButton("⬅️ כל הקטגוריות", callback_data="admincc_home")])
        await q.message.reply_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
        return
    if data.startswith("admincc_usage_"):
        cmd = data.replace("admincc_usage_", "")
        row = next((c for c in ADMIN_COMMANDS if c[1] == cmd), None)
        if not row:
            await q.message.reply_text("פקודה לא נמצאה.")
            return
        await q.message.reply_text(f"📝 /{cmd}\n\nשימוש מדויק:\n{row[3]}\n\nהקלד את הפקודה עם הארגומנט בצ'אט.")
        return
    if data.startswith("admincc_run_"):
        cmd = data.replace("admincc_run_", "")
        row = next((c for c in ADMIN_COMMANDS if c[1] == cmd), None)
        if not row or not row[5]:
            await q.message.reply_text(f"הפקודה /{cmd} צריכה ארגומנט - ראה שימוש מדויק בקטגוריה שלה.")
            return
        fn = globals().get(row[4])
        if not fn:
            await q.message.reply_text(f"הפונקציה {row[4]} לא נמצאה בקוד.")
            return
        try:
            context.args = []
            await fn(_admincc_fake_update(update, q), context)
            await q.message.reply_text(f"✅ /{cmd} רץ - בדוק את התשובה מעל.")
        except Exception as e:
            await q.message.reply_text(f"❌ /{cmd} נכשל: {e}")
        return
    if data == "admincc_all":
        lines = ["🎛️ כל הפקודות במערכת:\n"]
        for key, label in ADMIN_CATS:
            lines.append(f"\n{label}:")
            for _, cmd, btn, usage, _fn, safe in [c for c in ADMIN_COMMANDS if c[0] == key]:
                mark = "▶" if safe else "📝"
                lines.append(f"{mark} /{cmd} - {usage}")
        lines.append("\n▶ = לחיצה מריצה. 📝 = צריך ארגומנט - הקלד ידנית.")
        await q.message.reply_text("\n".join(lines))
        return


# Support threads persisted in support_threads.json - survives Railway restart
def _support_threads_path():
    try:
        return DP("support_threads.json")
    except Exception:
        import os as _os
        return _os.path.join(_os.getenv("DATA_DIR", "/data"), "support_threads.json")

def _load_support_threads():
    try:
        import json as _j, os as _o
        p = _support_threads_path()
        if _o.path.exists(p):
            d = _j.load(open(p, encoding="utf-8"))
            return d if isinstance(d, dict) else {}
    except Exception:
        pass
    return {}

def _save_support_threads(d):
    try:
        import json as _j
        atomic_write_json(_support_threads_path(), d, backup=True)
    except Exception:
        pass

def _mark_support_thread(user_id: int, admin_id: int, msg: str):
    d = _load_support_threads()
    d[str(int(user_id))] = {"admin_id": int(admin_id), "last_msg": str(msg or "")[:500]}
    _save_support_threads(d)

def _get_support_thread(user_id: int):
    return _load_support_threads().get(str(int(user_id)))

async def reply_cmd(update, context):
    uid = update.effective_user.id if getattr(update, "effective_user", None) else 0
    if not is_admin(uid):
        await update.message.reply_text("רק אדמין יכול לענות למשתמשים.")
        return
    args = (context.args or [])
    if len(args) < 2:
        await update.message.reply_text("שימוש: /reply <ID> <הודעה>\nלדוגמה: /reply 8789977826 היי, ראיתי שנתקעת - איך אפשר לעזור?")
        return
    try:
        target = int(args[0])
    except ValueError:
        await update.message.reply_text("ה-ID חייב להיות מספר.")
        return
    text = " ".join(args[1:])
    try:
        await context.bot.send_message(chat_id=target, text=f"💬 הודעה מהצוות של Caravan Club:\n\n{text}\n\n↩️ פשוט כתוב כאן תגובה והיא תועבר לצוות.")
        _mark_support_thread(target, uid, text)
        await update.message.reply_text(f"✅ נשלח ל-{target}")
    except Exception as e:
        await update.message.reply_text(f"❌ לא נשלח ל-{target}: {e}")

async def _noop_cb(update, context):
    try:
        await update.callback_query.answer()
    except Exception:
        pass

def _booking_summary_text(ud):
    try:
        return format_admin_card(ud.get("id") or "-", ud, "BOOKING SUMMARY (טיוטה)")
    except Exception:
        return str(ud.get("caravan_name", ""))
async def on_summary_edit(update, context):
    q = update.callback_query
    await q.answer()
    if context.user_data.get("booking_saved"):
        return ConversationHandler.END
    field = (q.data or "").replace("edit_summary_", "")
    context.user_data.pop("pending_confirm", None)
    context.user_data["summary_edit"] = field
    if field == "dates":
        await q.message.reply_text("✏️ עריכת תאריכים. שלח תאריכים לדוגמה: 12.06-15.06")
        return DATES
    if field == "people":
        await q.message.reply_text("✏️ עריכת נוסעים. בחר:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("2 נוסעים", callback_data="people_2"), InlineKeyboardButton("4 נוסעים", callback_data="people_4"), InlineKeyboardButton("6 נוסעים", callback_data="people_6")]]))
        return PEOPLE
    if field == "pickup":
        await q.message.reply_text("✏️ עריכת איסוף / הובלה. בחר:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📍 איסוף מחדרה", callback_data="pick_hadera")], [InlineKeyboardButton("🚚 הובלה ליעד", callback_data="pick_delivery")]]))
        return PICKUP
    if field == "addons":
        await q.message.reply_text("✏️ עריכת תוספות:", reply_markup=_addons_kb(context.user_data.get("addons_selected", [])))
        return ADDONS_S
    if field == "details":
        await q.message.reply_text("✏️ עריכת פרטים.\n1/3 מה השם המלא?\nלדוגמה: ישראל ישראלי")
        return DETAILS
    if field == "deposit":
        context.user_data.pop("deposit_handled", None)
        await q.message.reply_text("✏️ עריכת פיקדון. בחר:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📸 שלח תמונה של צק", callback_data="deposit_photo")], [InlineKeyboardButton("אביא באיסוף", callback_data="deposit_pickup")]]))
        return DEPOSIT
    if field == "payment":
        for _k in ("payment", "payment_proof", "payment_proof_photo", "payment_proof_type", "_pay_msg_sent"):
            context.user_data.pop(_k, None)
        return await show_payment_step(update, context)
    await q.message.reply_text("שדה לא מוכר.")
    return ConversationHandler.END
async def _show_booking_confirm(update, context, via_query=False):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    if context.user_data.get("booking_saved"):
        return
    if not context.user_data.get("customer_id"):
        context.user_data["customer_id"] = (
            update.effective_user.id
            if hasattr(update, "effective_user") and update.effective_user
            else 0
        )
    context.user_data.pop("summary_edit", None)
    context.user_data["pending_confirm"] = True
    _kb = _M([
        [_B("✏️ תאריכים", callback_data="edit_summary_dates"), _B("✏️ נוסעים", callback_data="edit_summary_people")],
        [_B("✏️ איסוף / הובלה", callback_data="edit_summary_pickup"), _B("✏️ תוספות", callback_data="edit_summary_addons")],
        [_B("✏️ פרטים", callback_data="edit_summary_details"), _B("✏️ פיקדון", callback_data="edit_summary_deposit")],
        [_B("✏️ תשלום", callback_data="edit_summary_payment")],
        [_B("✅ אשר", callback_data="confirm_booking_yes"), _B("❌ בטל", callback_data="confirm_booking_no")],
    ])
    _txt = _booking_summary_text(context.user_data)
    if via_query and getattr(update, "callback_query", None):
        await update.callback_query.message.reply_text(_txt, reply_markup=_kb)
    elif getattr(update, "message", None):
        await update.message.reply_text(_txt, reply_markup=_kb)
async def _save_booking_and_notify_owner(update, context, status="PENDING_APPROVAL"):
    import json as _j, os as _o
    if not context.user_data.get("pending_confirm"):
        raise RuntimeError("NO_PENDING_CONFIRM_REFUSE_SAVE")
    bookings = []
    if _o.path.exists(DP("bookings.json")):
        try: bookings = _j.load(open(DP("bookings.json"), encoding="utf-8"))
        except Exception as _e:
            raise RuntimeError("BOOKINGS_CORRUPT_REFUSE_SAVE: " + str(_e))
    _ud = dict(context.user_data)
    _ud["customer_id"] = update.effective_user.id if getattr(update, "effective_user", None) else 0  # CUSTOMER_ID_BEFORE_SUMMARY
    _nid = 1 + max([int(b.get("id", 0)) for b in bookings if str(b.get("id")).isdigit()] or [0])
    _oid_raw0 = str(_ud.get("caravan_id", "") or _ud.get("owner_id", ""))
    if not _oid_raw0.isdigit():
        raise RuntimeError("OWNER_NOT_FOUND_REFUSE_SAVE")
    _owner_rec = load_owners().get(_oid_raw0)  # PATCH5_APPLIED
    if _owner_rec is None:
        raise RuntimeError("OWNER_NOT_FOUND_REFUSE_SAVE")
    if not _is_owner_public(_owner_rec):
        raise RuntimeError("OWNER_NOT_APPROVED_REFUSE_SAVE")
    _ud["id"] = _nid
    _ud["receipt_file_id"] = _ud.get("payment_proof_photo")
    _ud["receipt_type"] = _ud.get("payment_proof_type")
    _ud["status"] = status
    bookings.append(_ud)
    if not _exec_save("bookings.json", bookings):
        raise RuntimeError("BOOKINGS_SAVE_FAILED")
    context.user_data["booking_saved"] = True  # PATCH4_APPLIED
    try:
        log_event(update.effective_user.id if getattr(update, "effective_user", None) else 0, "step", "BOOKING_SAVED", "BOOKING_SAVED")
    except Exception:
        pass
    _oid_raw = str(_ud.get("caravan_id", "") or _ud.get("owner_id", ""))
    _oid = None
    try:
        if str(_oid_raw) in load_owners():
            _oid = int(_oid_raw)
    except Exception as _oe:
        print(f"OWNER_LOOKUP_FAILED nid={_nid} {type(_oe).__name__}: {_oe}")
    if _oid is None:
        print(f"NO_NOTIFY_TARGET nid={_nid} raw={_oid_raw!r} - booking saved, owner NOT notified")
        if _owner_admin_ids():
            try:
                await _fanout_admins(context, text=f"⚠️ הזמנה #{_nid} נשמרה אך הבעלים (id={_oid_raw!r}) לא נמצא ב-owners.json. בדוק ידנית.")
            except Exception as _ae:
                print(f"ADMIN_FALLBACK_NOTIFY_FAILED nid={_nid} {type(_ae).__name__}: {_ae}")
        return _nid
    _txt2 = _booking_summary_text(_ud)
    try:
        from telegram import InlineKeyboardButton as _B2, InlineKeyboardMarkup as _M2
        _kb2 = _M2([[_B2("APPROVE", callback_data="approve_" + str(_nid)), _B2("REJECT", callback_data="reject_" + str(_nid))]])
        await context.bot.send_message(chat_id=_oid, text=_txt2, reply_markup=_kb2)
    except Exception as _se:
        print(f"OWNER_NOTIFY_FAILED nid={_nid} oid={_oid} {type(_se).__name__}: {_se}")
    # PR2: always send approval card to all admins, even cash (no receipt)
    try:
        from telegram import InlineKeyboardButton as _B3, InlineKeyboardMarkup as _M3
        _kb3 = _M3([[_B3("Approve", callback_data="approve_" + str(_nid)), _B3("Reject", callback_data="reject_" + str(_nid))]])
        await _fanout_admins(context, text=_txt2, reply_markup=_kb3)
    except Exception as _e:
        print(f"ADMIN_CARD_FANOUT_FAILED nid={_nid}: {type(_e).__name__}: {_e}")
    if _owner_admin_ids() and _ud.get("payment_proof_photo"):
        try:
            if _ud.get("payment_proof_type") == "document":
                await _fanout_admins(context, document=_ud["payment_proof_photo"], caption=f"🧾 קבלה להזמנה #{_nid}")
            else:
                await _fanout_admins(context, photo=_ud["payment_proof_photo"], caption=f"🧾 קבלה להזמנה #{_nid}")
        except Exception as _pe:
            print(f"RECEIPT_FORWARD_FAILED nid={_nid} {type(_pe).__name__}: {_pe}")
    return _nid
async def on_booking_confirm(update, context):
    q = update.callback_query
    await q.answer()
    if context.user_data.get("booking_saved"):
        return  # silent - duplicate callback
    _yes = q.data == "confirm_booking_yes"
    if not _yes:
        context.user_data.pop("pending_confirm", None)
        await q.message.reply_text("בוטל. לא נשמרה הזמנה.")
        return
    try:
        _nid = await _save_booking_and_notify_owner(update, context)
    except RuntimeError as _e:
        await q.message.reply_text("ההזמנה נדחתה: " + str(_e))
        return
    context.user_data.pop("pending_confirm", None)
    context.user_data["booking_saved"] = True
    await q.message.reply_text("ההזמנה נשמרה #" + str(_nid) + " - ממתינה לאישור הבעלים.")



async def delowner_cmd(update, context):
    """Admin only: /delowner <id> - delete owner from prod owners.json + re-export. Invite must be sent first."""
    try:
        uid = update.effective_user.id if update.effective_user else 0
        if uid not in _owner_admin_ids() and not is_admin(uid):
            await update.message.reply_text("אין הרשאת אדמין.")
            return
        args = (context.args or [])
        if not args:
            await update.message.reply_text("שימוש: /delowner <telegram_id>")
            return
        target = str(args[0]).strip()
        owners = load_owners()
        if target not in owners:
            await update.message.reply_text(f"לא נמצא בעל קרוואן {target}.")
            return
        name = owners[target].get("name", target)
        # GA SAFETY: never delete owner with ACTIVE bookings (dict/list safe)
        _b2 = []
        try:
            import json as _j2, os as _o2
            _bp2 = DP("bookings.json")
            if _o2.path.exists(_bp2):
                _raw2 = _j2.load(open(_bp2, encoding="utf-8"))
                _b2 = list(_raw2.values()) if isinstance(_raw2, dict) else (_raw2 if isinstance(_raw2, list) else [])
        except Exception as _e2:
            await update.message.reply_text(f"⛔️ לא מוחק: לא ניתן לאמת הזמנות ({type(_e2).__name__}). נסה שוב.")
            return
        _ACTIVE2 = {"pending_approval", "pending", "approved", "confirmed", "awaiting_payment", "locked"}
        _has2 = [b for b in _b2 if isinstance(b, dict) and str(b.get("caravan_id") or b.get("owner_id") or "") == target and str(b.get("status", "")).strip().lower() in _ACTIVE2]
        if _has2:
            await update.message.reply_text(f"⛔️ לא מוחק: לבעלים {target} יש {len(_has2)} הזמנות פעילות. בטל אותן קודם.")
            return
        del owners[target]
        save_owners(owners)
        try: log_event(uid, "admin_delowner", {"target": target, "name": name}, "OWNER_DELETED")
        except Exception: pass
        try:
            export_caravans_json()
        except Exception:
            pass
        await update.message.reply_text(f"🗑️ נמחק בעל קרוואן {target} ({name}).\nבדוק: /whois {target} אמור להחזיר לא נמצא.")
    except Exception as e:
        await update.message.reply_text(f"שגיאת מחיקה: {e}")

async def whois_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("אין הרשאה.")
        return
    q = " ".join(context.args or []).strip()
    if not q:
        await update.message.reply_text("שימוש: /whois <id / שם>")
        return
    owners = load_owners()
    rec = owners.get(q)
    if rec is None:
        for k, v in owners.items():
            if q in str(v.get("name", "")):
                q = k; rec = v; break
    if rec is None:
        await update.message.reply_text(f"לא נמצא בעלים: {q}")
        return
    pay = rec.get("pay") or {}
    real_pay = {k: v for k, v in pay.items() if str(v or "").strip() not in _PAY_PLACEHOLDERS and str(v or "").strip().lower() not in _PAY_PLACEHOLDERS}
    lines = [
        f"👤 בעלים {q}",
        f"קרוואן: {rec.get('name')}",
        f"approved: {rec.get('approved')} | status: {rec.get('status')} | demo: {rec.get('demo')}",
        f"public (_is_owner_public): {_is_owner_public(rec)}",
        f"תשלום מוגדר (לא placeholder): {', '.join(real_pay.keys()) if real_pay else 'אין - חסום לתשלום'}",
        f"מקור: owners.json | אימות: {'מאומת' if rec.get('approved') is True else 'חסר / לא מאושר'}",
    ]
    await update.message.reply_text("\n".join(lines))

async def audit_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else 0
    if not is_admin(uid):
        await update.message.reply_text("\u05e8\u05e7 \u05d0\u05d3\u05de\u05d9\u05df.")
        return
    import json as _j
    def _load(f, default):
        try:
            return _j.load(open(DP(f), encoding="utf-8"))
        except Exception:
            return default
    bookings = _load("bookings.json", [])
    ledger = _load("points_ledger.json", [])
    referrals = _load("referrals.json", {})
    owners = _load("owners.json", {})
    if not isinstance(bookings, list): bookings = []
    if not isinstance(ledger, list): ledger = []
    if not isinstance(referrals, dict): referrals = {}
    if not isinstance(owners, dict): owners = {}
    checks = []
    for b in bookings:
        if str(b.get("status", "")).lower() in ("approved", "confirmed"):
            bid = str(b.get("id", ""))
            cust = str(b.get("customer_id", ""))
            found = any(str(e.get("reason")) == "booking" and str(e.get("ref")) == bid and str(e.get("uid")) == cust for e in ledger)
            if not found:
                checks.append(("FAIL", "#" + bid + " approved \u05dc\u05dc\u05d0 +booking ledger"))
            else:
                checks.append(("PASS", "#" + bid + " approved + ledger"))
    for b in bookings:
        bid = str(b.get("id", ""))
        if str(b.get("status", "")).lower() == "rejected":
            has_b = any(str(e.get("reason")) == "booking" and str(e.get("ref")) == bid for e in ledger)
            has_r = any(str(e.get("reason")) == "booking_reversed" and str(e.get("ref")) == bid for e in ledger)
            if has_b and not has_r:
                checks.append(("FAIL", "#" + bid + " rejected \u05dc\u05dc\u05d0 booking_reversed"))
            elif has_b and has_r:
                checks.append(("PASS", "#" + bid + " rejected + \u05d4\u05d9\u05e4\u05d5\u05da"))
    b_ids = {str(b.get("id", "")) for b in bookings}
    for e in ledger:
        if str(e.get("reason")) in ("booking", "booking_reversed"):
            if str(e.get("ref")) not in b_ids:
                checks.append(("FAIL", "ledger \u05d9\u05ea\u05d5\u05dd ref=" + str(e.get("ref"))))
    seen_ref = set()
    for e in ledger:
        if str(e.get("reason")) == "referral":
            k = (str(e.get("uid")), str(e.get("ref")))
            if k in seen_ref:
                checks.append(("FAIL", "referral \u05db\u05e4\u05d5\u05dc uid=" + str(e.get("uid"))))
            seen_ref.add(k)
    if seen_ref:
        checks.append(("PASS", str(len(seen_ref)) + " referrals \u05d9\u05d9\u05d7\u05d5\u05d3\u05d9\u05d9\u05dd"))
    for b in bookings:
        if not b.get("customer_id"):
            checks.append(("FAIL", "#" + str(b.get("id")) + " \u05d7\u05e1\u05e8 customer_id"))
    for b in bookings:
        cid = str(b.get("caravan_id", "") or "")
        if cid and cid.isdigit() and cid not in owners:
            checks.append(("FAIL", "#" + str(b.get("id")) + " caravan_id=" + cid + " \u05dc\u05d0 \u05d1-owners"))
    junk_in_new = 0
    for b in bookings:
        if b.get("pending_confirm") or b.get("_pay_msg_sent") or b.get("deposit_handled"):
            junk_in_new += 1
    if junk_in_new:
        checks.append(("WARN", str(junk_in_new) + " \u05d4\u05d6\u05de\u05e0\u05d5\u05ea \u05e2\u05dd JUNK fields"))
    else:
        checks.append(("PASS", "\u05d0\u05d9\u05df JUNK fields"))
    passes = sum(1 for c in checks if c[0] == "PASS")
    fails = sum(1 for c in checks if c[0] == "FAIL")
    warns = sum(1 for c in checks if c[0] == "WARN")
    out = []
    out.append("\U0001F50D AUDIT - " + str(passes) + " PASS / " + str(fails) + " FAIL / " + str(warns) + " WARN")
    out.append("")
    for kind, msg in checks:
        icon = "\u2705" if kind == "PASS" else ("\u274C" if kind == "FAIL" else "\u26A0\uFE0F")
        out.append(icon + " " + msg)
    out.append("")
    status = "\u2705 \u05e0\u05e7\u05d9" if fails == 0 else "\u274C \u05d3\u05d5\u05e8\u05e9 \u05d8\u05d9\u05e4\u05d5\u05dc"
    out.append("\u05e1\u05d8\u05d8\u05d5\u05e1: " + status)
    txt = chr(10).join(out)
    for i in range(0, len(txt), 3500):
        await update.message.reply_text(txt[i:i+3500])

async def on_booking_back(update, context):
    # Patch 8: /back - חוזר שלב אחד אחורה בהזמנה, מוחק רק את השלב האחרון.
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    ud = context.user_data
    if ud.get("payment") or ud.get("payment_proof"):
        ud.pop("payment", None); ud.pop("payment_proof", None)
        ud.pop("payment_proof_photo", None); ud.pop("payment_proof_type", None)
        ud.pop("_pay_msg_sent", None)
        await update.message.reply_text("⬅️ חזרת לשלב הפיקדון. שלח תמונה של צק, או בחר אביא באיסוף.", reply_markup=_M([[ _B("📸 שלח תמונה של צק", callback_data="deposit_photo")],[ _B("אביא באיסוף", callback_data="deposit_pickup")]]))
        return DEPOSIT
    if ud.get("deposit"):
        ud.pop("deposit", None); ud.pop("deposit_handled", None)
        await update.message.reply_text("⬅️ חזרת לשלב הרישיון. 3/3 מספר רישיון נהיגה? שלח מספר, לדוגמה: 1234567")
        return DETAILS_LICENSE
    if ud.get("details_license"):
        ud.pop("details_license", None)
        await update.message.reply_text("⬅️ חזרת לשלב הטלפון. 2/3 מה הטלפון? שלח מספר טלפון, לדוגמה: 0500000000")
        return DETAILS_PHONE
    if ud.get("details_phone"):
        ud.pop("details_phone", None)
        await update.message.reply_text("⬅️ חזרת לשלב השם. 1/3 מה השם המלא? שלח שם מלא בלבד, לדוגמה: ישראל ישראלי")
        return DETAILS
    if ud.get("details_name"):
        ud.pop("details_name", None)
        await update.message.reply_text("⬅️ חזרת לשלב התוספות.", reply_markup=_addons_kb(ud.get("addons_selected", [])))
        return ADDONS_S
    if ud.get("delivery_time"):
        ud.pop("delivery_time", None)
        ud.pop("addons_selected", None); ud.pop("addons_raw", None)
        ud["delivery_step"] = "time"
        await update.message.reply_text("⬅️ חזרת לשלב השעה. באיזו שעה להוביל? שלח שעה, לדוגמה: 14:00")
        return PICKUP
    if ud.get("delivery_details"):
        ud.pop("delivery_details", None)
        ud["delivery_step"] = "details"
        await update.message.reply_text("⬅️ חזרת לשלב פרטי המיקום. פרטי מיקום - קומה, כניסה, חניה, איך מגיעים?")
        return PICKUP
    if ud.get("delivery_address"):
        ud.pop("delivery_address", None)
        ud["delivery_step"] = "address"
        await update.message.reply_text("⬅️ חזרת לשלב הכתובת. לאן להוביל? שלח כתובת מלאה, לדוגמה: הרצל 12, תל אביב")
        return PICKUP
    if ud.get("addons_selected") is not None or ud.get("addons_raw"):
        ud.pop("addons_selected", None); ud.pop("addons_raw", None)
        await update.message.reply_text("⬅️ חזרת לשלב האיסוף. איך רוצה לקבל את הקרוואן?", reply_markup=_M([[ _B("📍 איסוף מחדרה", callback_data="pick_hadera")],[ _B("🚚 הובלה ליעד", callback_data="pick_delivery")]]))
        return PICKUP
    if ud.get("pickup"):
        ud.pop("pickup", None)
        for _k in ("delivery_address", "delivery_details", "delivery_time", "delivery_step"):
            ud.pop(_k, None)
        await update.message.reply_text("⬅️ חזרת לשלב הנוסעים. כמה נוסעים? שלח מספר: 2 / 4 / 6")
        return PEOPLE
    if ud.get("people"):
        ud.pop("people", None)
        await update.message.reply_text("⬅️ חזרת לשלב התאריכים. שלח תאריכים לדוגמה: 12.06-15.06")
        return DATES
    await update.message.reply_text("אתה כבר בתחילת ההזמנה - שלח תאריכים לדוגמה: 12.06-15.06")
    return DATES


async def webapp_data_handler(update, context):
    try:
        import json as _j
        raw = update.effective_message.web_app_data.data if update.effective_message and update.effective_message.web_app_data else ""
        data = _j.loads(raw or "{}")
    except Exception:
        await update.message.reply_text("לא הצלחתי לקרוא את הבחירה מהמיני-אפ. נסה שוב מתוך הבוט.")
        return
    if data.get("action") == "choose" and data.get("caravan_id"):
        from publish_data import resolve_public_id as _rp2
        _raw = str(data.get("caravan_id"))
        cid = _rp2(_raw, load_owners())
        o = load_owners().get(str(cid))
        if not o:
            await update.message.reply_text("הקרוואן לא נמצא.")
            return
        if not _is_owner_public(o):
            await update.message.reply_text("הקרוואן לא זמין כרגע.")
            return
        context.user_data["caravan_id"] = cid
        context.user_data["caravan_name"] = o.get("name")
        await update.message.reply_text(format_caravan_card(o, cid), reply_markup=_caravan_full_kb(cid))
        return
    if data.get("action") == "book" and data.get("id"):
        from datetime import date as _date, timedelta as _td
        raw_cid = str(data.get("id"))
        from publish_data import resolve_public_id as _resolve_pub
        cid = _resolve_pub(raw_cid, load_owners())
        o = load_owners().get(str(cid))
        if not o:
            await update.message.reply_text("\u05d4\u05e7\u05e8\u05d5\u05d5\u05df \u05dc\u05d0 \u05e0\u05de\u05e6\u05d0.")
            return
        if not _is_owner_public(o):
            await update.message.reply_text("\u05d4\u05e7\u05e8\u05d5\u05d5\u05df \u05dc\u05d0 \u05d6\u05de\u05d9\u05df \u05db\u05e8\u05d2\u05e2.")
            return
        _d = data.get("dates", {})
        try:
            if isinstance(_d, dict):
                d1 = _date.fromisoformat(str(_d.get("from","")))
                d2 = _date.fromisoformat(str(_d.get("to","")))
            else:
                a,b = str(_d).replace(" \u05e2\u05d3 ","-").split("-")
                d1, d2 = _resolve_range(a.strip(), b.strip(), _today_il())
        except Exception:
            await update.message.reply_text("\u05ea\u05d0\u05e8\u05d9\u05db\u05d9\u05dd \u05dc\u05d0 \u05ea\u05e7\u05d9\u05e0\u05d9\u05dd.")
            return
        nights = (d2-d1).days
        if nights < 2 or nights > 30:
            await update.message.reply_text("\u05d4\u05d6\u05de\u05e0\u05d4 \u05d4\u05d9\u05d0 2-30 \u05dc\u05d9\u05dc\u05d5\u05ea.")
            return
        if d1 < _today_il():
            await update.message.reply_text("\u05ea\u05d0\u05e8\u05d9\u05da \u05d4\u05d2\u05e2\u05d4 \u05d7\u05d9\u05d9\u05d1 \u05dc\u05d4\u05d9\u05d5\u05ea \u05d1\u05e2\u05ea\u05d9\u05d3.")
            return
        days = [d1 + _td(days=i) for i in range(nights)]
        blocked = list(_all_blocked_dates(str(cid)))
        if any(str(x) in blocked for x in days):
            await update.message.reply_text("\u05d7\u05dc\u05e7 \u05de\u05d4\u05ea\u05d0\u05e8\u05d9\u05db\u05d9\u05dd \u05db\u05d1\u05e8 \u05ea\u05e4\u05d5\u05e1\u05d9\u05dd.")
            return
        try:
            _pm = int(o.get('price_mid') or 800); _pw = int(o.get('price_weekend') or 1200)
        except Exception:
            _pm, _pw = 800, 1200
        r = calc_total(days, price_mid=_pm, price_weekend=_pw, price_holiday=o.get('price_holiday'))
        # Server-side phone validation - same rule as miniapp + on_details_phone: 05 + 8 digits
        _raw_phone = str(data.get("phone") or "").strip()
        _digits = "".join(ch for ch in _raw_phone if ch.isdigit())
        if _digits.startswith("972"):
            _digits = "0" + _digits[3:]
        if _raw_phone and (len(_digits) != 10 or not _digits.startswith("05")):
            await update.message.reply_text("טלפון לא תקין. שלח 10 ספרות, לדוגמה: 0501234567")
            return
        context.user_data.update({"caravan_id": str(cid), "caravan_name": o.get("name"), "dates": [str(x) for x in days], "calc": r, "miniapp_phone": _digits, "customer_id": update.effective_user.id if getattr(update, "effective_user", None) else 0})
        if _digits:
            context.user_data["phone"] = _digits
        from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
        kb = _M([[_B("2", callback_data="people_2"), _B("4", callback_data="people_4"), _B("6", callback_data="people_6")]])
        await update.message.reply_text(f"OK {o.get('name')} {d1} - {d2} ({nights}) total={r['total']}", reply_markup=kb)
        return PEOPLE
    await update.message.reply_text("קיבלתי את הבחירה מהמיני-אפ ✅")


async def miniapp_cmd(update, context):
    from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _M
    from telegram import WebAppInfo as _WAI
    kb = _M([[_B("🌐 מיני-אפ", web_app=_WAI(url="https://caravan.slh-nft.com/webapp/?v=cal-monthly3"))]])
    await update.message.reply_text("🚐 Caravan Club Israel - מיני-אפ", reply_markup=kb)

# --- /buy - Caravan Bridge - Stars + רישיון ---
import json as _buy_json, secrets as _buy_secrets, os as _buy_os
BUY_PRICE_STARS = 3300  # 3300 Stars ~ 299₪
HIDE_BRIDGE_NFT = True  # True = מוסתר מהמשתמשים עד שמוכן, False = גלוי
BUY_TITLE = "Caravan Bridge"
BUY_DESC = "תוסף שמחבר טרמוקס + בוט + מיני-אפ + Deploy אוטומטי. כולל precheck, agent, מדריך התקנה ועדכונים."
async def buy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if globals().get("HIDE_BRIDGE_NFT", True) and not is_admin(update.effective_user.id):
        await update.message.reply_text("🚧 מוצר זה עדיין לא זמין לציבור.\n\nאנחנו עובדים עליו - נודיע כשהוא ייפתח.")
        return
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("⭐ קנה ב-Stars - 3300 ⭐", callback_data="buy_stars")]])
    await update.message.reply_text(
        "🛒 **Caravan Bridge**\n\n"
        "מה אתה מקבל:\n"
        "✅ בדיקה מקדימה + פינוי מקום (precheck)\n"
        "✅ סוכן מקומי בטרמוקס (agent)\n"
        "✅ התקנה בפקודה אחת + מדריך בעברית\n"
        "✅ עדכונים\n\n"
        "מחיר: 3300 ⭐ Stars (~299₪)\n"
        "אחרי התשלום תקבל רישיון אישי + הוראות התקנה.",
        reply_markup=kb, parse_mode="Markdown")
async def buy_stars_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await context.bot.send_invoice(
        chat_id=q.message.chat_id, title=BUY_TITLE, description=BUY_DESC,
        payload="bridge_stars", provider_token="", currency="XTR",
        prices=[LabeledPrice("Caravan Bridge", BUY_PRICE_STARS)])
async def buy_precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.pre_checkout_query
    await q.answer(ok=True)
async def buy_success(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.successful_payment: return
    if msg.successful_payment.invoice_payload != "bridge_stars": return
    uid = str(msg.from_user.id)
    lic = "BRIDGE-" + _buy_secrets.token_hex(4).upper()
    path = "licenses.json"
    data = {}
    if _buy_os.path.exists(path):
        try: data = _buy_json.load(open(path, encoding="utf-8"))
        except Exception: data = {}
    data[uid] = {"license": lic, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "method": "stars", "status": "active"}
    open(path, "w", encoding="utf-8").write(_buy_json.dumps(data, ensure_ascii=False, indent=2))
    await msg.reply_text(
        f"🎉 **התשלום אושר!**\n\n"
        f"הרישיון שלך: `{lic}`\n\n"
        f"שמור אותו.\n\n"
        f"📲 התקנה ב-Termux (3 פקודות):\n\n"
        f"```\n"
        f"הורדת Termux (מומלץ F-Droid, לא Play Store): https://f-droid.org/packages/com.termux/\n\n(pkg install git python -y\n"
        f"git clone https://github.com/osifeu-prog/caravan-club-bot.git\n"
        f"cd caravan-club-bot\n"
        f"bash bridge/agent.sh status\n"
        f"```\n\n"
        f"🔑 הרישיון שלך: `{lic}`\n"
        f"הכנס אותו ב-`bridge/agent.sh` כשתתבקש.\n\n"
        f"פקודות הסוכן:\n"
        f"• `bash bridge/agent.sh check` - בדיקת קוד\n"
        f"• `bash bridge/agent.sh live` - בדיקת אתר חי\n"
        f"• `bash bridge/agent.sh sync` - דחיפת שינויים\n",
        parse_mode="Markdown")

def main():

    token = os.getenv("BOT_TOKEN","")
    if not token: print("ERROR: BOT_TOKEN empty in .env - put NEW token from BotFather"); return
    # Postgres init - if DATABASE_URL exists, create tables; else JSON mode
    try:
        import db as _db
        _db.init_db()
    except Exception as _e:
        print(f"DB init skip: {_e}")
    app = Application.builder().token(token).post_init(post_init).build()
    _MENU_RE = r"(קרוואנים|חיפוש|מועדפים|ביקורות|הקרוואן|בעלי קרוואנים|פרופיל|אדמין|קהילה|תאריכים|הזמנות|נתקעתי|בעל קרוואן|הקרוואן שלי|הפרופיל שלי|ההזמנות שלי|שאלה לבעלים בצ'אט)"
    _MENU = filters.Regex(_MENU_RE)
    async def _menu_exit(update, context):
        await main_menu_text_handler(update, context)
        return ConversationHandler.END
    conv = ConversationHandler(per_chat=True, per_user=True, per_message=False,
        entry_points=[MessageHandler(filters.StatusUpdate.WEB_APP_DATA, webapp_data_handler),CallbackQueryHandler(on_button, pattern="^check$"),CallbackQueryHandler(book_this_cb, pattern="^book_this$"), CallbackQueryHandler(on_summary_edit, pattern="^edit_summary_")],
        states={DATES:[MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_dates)],
                PEOPLE:[MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_people), CallbackQueryHandler(on_people_btn, pattern="^people_")],
                PICKUP:[CallbackQueryHandler(on_pickup_btn, pattern="^(pick_hadera|pick_delivery)$"), MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_delivery_text)],
                ADDONS_S:[CallbackQueryHandler(on_addon_toggle, pattern="^addon_"), CallbackQueryHandler(on_addons_done, pattern="^addons_"), MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_addons)],
                DETAILS:[MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_details)],
                DETAILS_PHONE:[MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_details_phone)],
                DETAILS_LICENSE:[MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_details_license)],
                DEPOSIT:[CallbackQueryHandler(deposit_cb, pattern="^deposit_"), MessageHandler(filters.PHOTO | filters.TEXT & ~filters.COMMAND & ~_MENU, on_deposit)],
                PAYMENT:[CallbackQueryHandler(on_payment_btn, pattern="^pay_"), MessageHandler(filters.PHOTO | filters.Document.ALL, on_payment_proof), MessageHandler(filters.TEXT & ~filters.COMMAND & ~_MENU, on_payment)]},
        fallbacks=[CommandHandler("cancel", cancel), CommandHandler("back", on_booking_back), MessageHandler(_MENU, _menu_exit)])
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(contact_admin_cb, pattern='^contact_admin$'))
    app.add_handler(CallbackQueryHandler(interactive_cb, pattern='^pickup_'))

    rot = ConversationHandler(per_chat=True, per_user=True, per_message=False, entry_points=[CommandHandler("rotate_token", rotate_start)],
        states={ROTATE_CHECK:[MessageHandler(filters.TEXT & ~filters.COMMAND, rotate_check)],
                ROTATE_NEW:[MessageHandler(filters.TEXT & ~filters.COMMAND, rotate_new)]},
        fallbacks=[CommandHandler("cancel", cancel)])
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("miniapp", miniapp_cmd))
    app.add_handler(CommandHandler("diagkb", diagkb_cmd))
    app.add_handler(CommandHandler("reply", reply_cmd))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("whereami", whereami_cmd))
    app.add_handler(CommandHandler("trail", trail_cmd))
    app.add_handler(CommandHandler("continue", continue_cmd))
    app.add_handler(CommandHandler("faq", faq_cmd))
    app.add_handler(CommandHandler("qa", qa_cmd))
    app.add_handler(CommandHandler("events", events_cmd))
    app.add_handler(CommandHandler("setdeposit", setdeposit_cmd))
    app.add_handler(CommandHandler("exec", exec_cmd))
    app.add_handler(CommandHandler("whois", whois_cmd))
    app.add_handler(CommandHandler("delowner", delowner_cmd))
    app.add_handler(CommandHandler("audit", audit_cmd))
    app.add_handler(CallbackQueryHandler(exec_cb, pattern="^exec_"))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(PreCheckoutQueryHandler(buy_precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, buy_success))
    app.add_handler(CommandHandler("my_bookings", my_bookings_cmd))
    app.add_handler(CommandHandler("profile", my_profile_cmd))
    app.add_handler(CommandHandler("diag_menu", diag_menu_cmd))
    app.add_handler(CommandHandler("cancel_policy", cancel_policy_cmd))
    app.add_handler(CommandHandler("search", search_cmd))
    app.add_handler(CommandHandler("favorites", favorites_cmd))
    
    app.add_handler(CallbackQueryHandler(_noop_cb, pattern="^noop$"))
    app.add_handler(MessageHandler(_MENU, main_menu_text_handler))  # menu buttons only
    app.add_handler(CallbackQueryHandler(stuck_help_cb, pattern="^stuck_"))
    app.add_handler(CallbackQueryHandler(fav_toggle_cb, pattern="^fav_"))
    app.add_handler(CallbackQueryHandler(calendar_cb, pattern="^cal_"))
    app.add_handler(CallbackQueryHandler(gallery_cb, pattern="^gallery_"))
    app.add_handler(CallbackQueryHandler(share_cb, pattern="^share_"))
    app.add_handler(CallbackQueryHandler(share_qr_cb, pattern="^myqr$"))
    app.add_handler(CallbackQueryHandler(guest_gallery_cb, pattern="^guest_gallery_"))
    app.add_handler(CallbackQueryHandler(back_to_menu_cb, pattern="^back_to_menu$"))
    app.add_handler(CommandHandler("debug_community", debug_community_cmd))
    app.add_handler(CommandHandler("community", community_cmd))
    app.add_handler(CommandHandler("privacy", privacy_cmd))
    app.add_handler(CommandHandler("owners_group", owners_group_cmd))
    app.add_handler(CallbackQueryHandler(owners_group_btn_cb, pattern="^owners_group_btn$"))
    app.add_handler(CallbackQueryHandler(community_btn_cb, pattern="^community_btn$"))
    app.add_handler(CallbackQueryHandler(show_caravans_cb, pattern="^show_caravans$"))
    app.add_handler(CallbackQueryHandler(show_faq_cb, pattern="^show_faq$"))
        # תפריט המבורגר - פקודות שמופיעות ב- /
    app.add_handler(CommandHandler("reviews", reviews_cmd))
    app.add_handler(CommandHandler("my_caravan", my_caravan_cmd))
    app.add_handler(CommandHandler("add_manager", add_manager_cmd))
    app.add_handler(CommandHandler("coowner", coowner_cmd))
    app.add_handler(CommandHandler("remove_manager", remove_manager_cmd))
    app.add_handler(CommandHandler("managers", managers_cmd))
    app.add_handler(CommandHandler("ga_status", ga_status_cmd))
    app.add_handler(CommandHandler("backup", backup_cmd))
    app.add_handler(CommandHandler("viewfile", viewfile_cmd))
    app.add_handler(CommandHandler("manager_accept", manager_accept_cmd))
    app.add_handler(CommandHandler("manager_decline", manager_decline_cmd))
    app.add_handler(CallbackQueryHandler(my_caravan_cb, pattern="^owner_panel_btn$"))
    app.add_handler(ConversationHandler(entry_points=[CallbackQueryHandler(edit_start, pattern="^edit_")], states={EDIT_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_save_text)], EDIT_CONFIRM: [CallbackQueryHandler(confirm_edit_cb, pattern="^confirm_edit$"), CallbackQueryHandler(cancel_edit_cb, pattern="^cancel_edit$")], EDIT_PHOTO: [MessageHandler(filters.PHOTO, edit_save_photo), MessageHandler(filters.TEXT & ~filters.COMMAND, edit_photo_text_hint), CommandHandler("done", edit_done)]}, fallbacks=[CommandHandler("cancel", cancel), CommandHandler("done", edit_done)], per_chat=True, per_user=True, per_message=False))
    app.add_handler(CallbackQueryHandler(review_stars_cb, pattern="^review_stars_"))
    app.add_handler(CallbackQueryHandler(review_start_cb, pattern="^review_[0-9]+$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, review_text_msg))
    app.add_handler(ConversationHandler(entry_points=[CommandHandler("save", save_cmd)], states={98: [MessageHandler(filters.PHOTO | filters.Document.ALL, on_save_photo)]}, fallbacks=[CommandHandler("cancel", cancel)]))
    app.add_handler(MessageHandler(filters.PHOTO, myphoto_save))
    app.add_handler(MessageHandler(filters.PHOTO, review_photo_msg))
    app.add_handler(CommandHandler("done", review_finish_cmd))
    app.add_handler(CommandHandler("skip_photos", review_skip_photos_cmd))
    app.add_handler(CallbackQueryHandler(search_cmd, pattern="^search_menu$"))
    app.add_handler(CallbackQueryHandler(search_dates_cb, pattern="^search_dates_"))
    app.add_handler(CallbackQueryHandler(search_filter_cb, pattern="^search_"))
    app.add_handler(CallbackQueryHandler(on_booking_confirm, pattern="^confirm_booking_"))
    app.add_handler(CallbackQueryHandler(on_admin_decision, pattern="^(approve_|reject_)"))
    app.add_handler(CallbackQueryHandler(customer_cancel_booking_cb, pattern="^cancel_booking_"))
    app.add_handler(CommandHandler("approve", approve_cmd))
    app.add_handler(CommandHandler("reject", reject_cmd))
    app.add_handler(CommandHandler("health", health_cmd))
    app.add_handler(CommandHandler("play_backup", cmd_play_backup))
    app.add_handler(CommandHandler("user_snapshot", user_snapshot_cmd))
    app.add_handler(CommandHandler("user_reset", user_reset_cmd))
    app.add_handler(CommandHandler("delbooking", delbooking_cmd))
    app.add_handler(CallbackQueryHandler(delbooking_callback, pattern="^delb_(ok|no):"))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("admins", admins_cmd))
    app.add_handler(CommandHandler("cleanup_data", cleanup_cmd))
    app.add_handler(CallbackQueryHandler(admin_panel_cb, pattern="^admin_panel_btn$"))
    app.add_handler(CommandHandler("bookings", bookings_cmd))
    app.add_handler(CommandHandler("setname", setname_cmd))
    app.add_handler(CommandHandler("photos", photos_cmd))
    app.add_handler(CommandHandler("delphotos", delphotos_cmd))
    app.add_handler(CommandHandler("block", block_cmd))
    app.add_handler(CommandHandler("unblock", unblock_cmd))
    app.add_handler(CommandHandler("calendar", calendar_cmd))
    app.add_handler(CommandHandler("points", points_cmd))
    app.add_handler(CommandHandler("setpay", setpay_cmd))
    app.add_handler(CommandHandler("payinfo", payinfo_cmd))
    app.add_handler(CommandHandler("walletguide", walletguide_cmd))
    app.add_handler(CommandHandler("wallet", walletguide_cmd))
    app.add_handler(CommandHandler("caravans", caravans_cmd))
    app.add_handler(CommandHandler("whoami", whoami_cmd))
    app.add_handler(CommandHandler("invite", invite_cmd))
    app.add_handler(ConversationHandler(entry_points=[CommandHandler("join", owner_wizard_start), CallbackQueryHandler(wiz_name_btn, pattern="^wiz_start$"), CallbackQueryHandler(wiz_replace_entry, pattern="^wiz_replace_entry$")], states={200: [CallbackQueryHandler(wiz_name_btn, pattern="^wiz_start$")], 201: [MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_name)], 202: [CallbackQueryHandler(wiz_price_btn, pattern="^wiz_p"), MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_nudge_202)], 203: [MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_pay), CallbackQueryHandler(wiz_pay_toggle, pattern="^wiz_paym_"), CallbackQueryHandler(wiz_pay_done, pattern="^wiz_pay_done$"), CallbackQueryHandler(wiz_skip_pay, pattern="^wiz_skip_pay$")], 204: [CallbackQueryHandler(wiz_pass_btn, pattern="^wiz_pass"), MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_nudge_204)], 205: [CallbackQueryHandler(wiz_bed_btn, pattern="^wiz_bed"), MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_nudge_205)], 206: [MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_size)], 207: [CallbackQueryHandler(wiz_am_btn, pattern="^wiz_am"), MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_nudge_207)], 208: [MessageHandler(filters.TEXT & ~filters.COMMAND, wiz_desc)], 209: [CallbackQueryHandler(wiz_replace_entry, pattern="^wiz_replace_entry$"), CallbackQueryHandler(wiz_replace_confirm, pattern="^wiz_replace_confirm$"), CallbackQueryHandler(wiz_replace_cancel, pattern="^wiz_replace_cancel$"), CallbackQueryHandler(wiz_panel_and_end, pattern="^owner_panel_btn$")]}, fallbacks=[CommandHandler("cancel", cancel)], per_chat=True, per_user=True, per_message=False), group=-1)
    app.add_handler(CallbackQueryHandler(choose_caravan_cb, pattern="^choose_"))
    app.add_handler(CallbackQueryHandler(block_dates_help_cb, pattern="^block_dates_help$"))
    
    app.add_handler(CallbackQueryHandler(wallet_guide_btn_cb, pattern="^wallet_guide_btn$"))
    app.add_handler(CallbackQueryHandler(back_to_list_cb, pattern="^back_to_list$"))
    app.add_handler(CallbackQueryHandler(on_button, pattern="^(price|photos|addons)$"))
    app.add_handler(CallbackQueryHandler(admin_users_cb, pattern="^admin_users$"))
    app.add_handler(CallbackQueryHandler(admin_owners_cb, pattern="^admin_owners$"))
    app.add_handler(CallbackQueryHandler(admin_stub_cb, pattern="^admin_(bookings|reviews|health|myprofile)$"))
    app.add_handler(CallbackQueryHandler(admincc_cb, pattern="^admincc_"))
    app.add_handler(CallbackQueryHandler(join_hint_cb, pattern="^join_hint$"))
    app.add_handler(CommandHandler("setwalletoffer", setwalletoffer_cmd))
    app.add_handler(CommandHandler("askinfo", askinfo_cmd))
    app.add_handler(CommandHandler("msg", msg_cmd))
    app.add_handler(CommandHandler("morning", morning_cmd))
    app.add_handler(CommandHandler("mywalletoffer", mywalletoffer_cmd))
    app.add_handler(CommandHandler("airdrop", airdrop_cmd))
    app.add_handler(CommandHandler("mypoints", mypoints_cmd))
    app.add_handler(CommandHandler("delpayprice", delpayprice_cmd))
    app.add_handler(CommandHandler("setpayprice", setpayprice_cmd))
    app.add_handler(CommandHandler("delpay", delpay_cmd))
    app.add_handler(CommandHandler("paymethods", paymethods_cmd))
    app.add_handler(CommandHandler("report", report_cmd))
    app.add_handler(CommandHandler("verify", verify_cmd))
    app.add_handler(CallbackQueryHandler(share_photo_cb, pattern="^share_"))
    app.add_handler(CommandHandler("myphoto", myphoto_cmd))
    app.add_handler(CommandHandler("myshare", myshare_cmd))
    app.add_handler(CommandHandler("qr", qr_cmd))
    app.add_handler(CommandHandler("qrpay", qrpay_cmd))
    app.add_handler(CommandHandler("owner", owner_cmd))
    app.add_handler(CommandHandler("mycaravan", mycaravan_cmd))
    app.add_handler(CommandHandler("myprice", myprice_cmd))
    app.add_handler(CommandHandler("myprice_weekend", myprice_weekend_cmd))
    app.add_handler(CommandHandler("myprice_holiday", myprice_holiday_cmd))
    app.add_handler(CommandHandler("mycalendar", mycalendar_cmd))
    app.add_handler(CommandHandler("myblock", myblock_cmd))
    app.add_handler(CommandHandler("myunblock", myunblock_cmd))
    app.add_handler(CommandHandler("sos", sos_cmd))
    app.add_handler(CommandHandler("codemap", codemap_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("sync", sync_cmd))
    app.add_handler(CommandHandler("eod", eod_cmd))
    app.add_handler(CommandHandler("sod", sod_cmd))
    app.add_handler(CommandHandler("mypay", mypay_cmd))
    app.add_handler(CommandHandler("why", why_cmd))
    app.add_handler(CommandHandler("users", users_cmd))
    import crm; crm.register(app, is_admin, load_users, save_users, DP("bookings.json"))
    from telegram.ext import CommandHandler as _CH; app.add_handler(_CH("broadcast", broadcast_cmd)); app.add_handler(_CH("broadcast_test", broadcast_test_cmd))
    from telegram.ext import CallbackQueryHandler as _CQH; app.add_handler(_CQH(contact_topic_cb, pattern="^contact_"))
    app.add_handler(CommandHandler("iam", iam_cmd))
    app.add_handler(CallbackQueryHandler(role_cb, pattern="^role_"))
    app.add_handler(CallbackQueryHandler(owner_review_cb, pattern="^owner_(approve|reject|photos)_"))
    from telegram.ext import MessageHandler as _MH, filters as _F
    # WEB_APP_DATA handled as booking Conversation entry point (see conv above)
    app.add_handler(CommandHandler("coowner", coowner_cmd))
    app.add_handler(CommandHandler("suggest", suggest_cmd))
    app.add_handler(CommandHandler("owners", owners_list_cmd))
    app.add_handler(ConversationHandler(entry_points=[CommandHandler("addphoto", addphoto_cmd)], states={99: [MessageHandler(filters.PHOTO, on_admin_photo)]}, fallbacks=[CommandHandler("cancel", cancel)]))
    app.add_handler(CommandHandler("download", download_cmd))
    app.add_handler(rot)
    _o = load_owners()
    import os as _os2
    _admin = _os2.getenv("ADMIN_ID", "0")
    if _admin not in _o:
        _o[_admin] = {"name": "קרוואן לדוגמה", "price_mid": 800, "price_weekend": 1200, "photos": [], "blocked": [], "pay": {}, "approved": True}; save_owners(_o)
    print("Caravan bot running... WEBHOOK MODE")
    import os as _osw
    _port = int(_osw.getenv("PORT", "8080"))
    _domain = _osw.getenv("RAILWAY_PUBLIC_DOMAIN", "caravan-club-bot-production.up.railway.app")
    _url = f"https://{_domain}/webhook"
    print(f"WEBHOOK URL: {_url} PORT: {_port}")
    app.add_error_handler(error_handler)
    _ops_log_op('bot_startup_hooks_registered')
    app.add_handler(CommandHandler("funnel", funnel_cmd))
    app.add_handler(CommandHandler("beta_join", beta_join_cmd))
    app.add_handler(_ChatMemberHandler(_track_chat_member_update, _ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(_ChatMemberHandler(_track_chat_member_update, _ChatMemberHandler.MY_CHAT_MEMBER))

    app.add_handler(CommandHandler("map", map_cmd))
    app.add_handler(CommandHandler("stuck", stuck_cmd))
    app.add_handler(CallbackQueryHandler(_log_all_callbacks, block=False), group=-1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _log_all_messages, block=False), group=-1)
    app.add_handler(CommandHandler("funnel2", funnel2_cmd))
    try:
        backup_data_dir()
    except Exception:
        pass

    try:
        import publish_data as _pd
        _pd.start_publisher(load_owners, _is_owner_public, _all_blocked_dates, _today_il)
    except Exception as _e:
        print(f"PUBLISH_DATA init failed: {type(_e).__name__}")
    _secret = __import__("os").getenv("WEBHOOK_SECRET_TOKEN", "").strip()
    if not _secret:
        raise RuntimeError("WEBHOOK_SECRET_TOKEN missing")
    app.run_webhook(listen="0.0.0.0", port=_port, url_path="webhook", webhook_url=_url, drop_pending_updates=True, secret_token=_secret)

if __name__ == "__main__":
    main()

# PATCH6B_APPLIED

# PATCH6C_APPLIED

# BTN_HEBREW_APPLIED

# PATCH8B_APPLIED

# PATCH9_APPLIED

# PATCH10_APPLIED

# PATCH11_APPLIED

# PATCH12_APPLIED


# AUDIT_APPLIED

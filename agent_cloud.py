"""Caravan Cloud Agent v1 - Gemini primary + Groq fallback. Keys from .env locally / Railway env in prod. Never prints keys."""
import os, json, urllib.request
def _load_env():
    try:
        for line in open(".env", encoding="utf-8"):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k, v)
    except FileNotFoundError:
        pass
_load_env()
def ask(task, code=""):
    # 1. Gemini ראשי
    gkey = os.getenv("GEMINI_API_KEY", "")
    if gkey:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={gkey}"
            data = json.dumps({"contents": [{"parts": [{"text": f"Task (Hebrew): {task}\nCode:\n{code[:3000]}\nReturn ONLY fixed code, no explanation."}]}]}).encode()
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
                return "[Gemini] " + j["candidates"][0]["content"]["parts"][0]["text"][:1500]
        except Exception as e:
            print(f"Gemini נכשל, עובר ל-Groq: {str(e)[:100]}")
    # 2. Groq גיבוי
    qkey = os.getenv("GROQ_API_KEY", "")
    if qkey:
        try:
            data = json.dumps({"model": "llama-3.1-8b-instant", "messages": [{"role": "user", "content": f"Task: {task}\nCode:\n{code[:3000]}"}], "temperature": 0.1}).encode()
            req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", data=data, headers={"Authorization": f"Bearer {qkey}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
                return "[Groq] " + j["choices"][0]["message"]["content"][:1500]
        except Exception as e:
            return f"❌ Groq נכשל: {str(e)[:200]}"
    return "❌ אין מפתחות"
if __name__ == "__main__":
    print("בודק חיבור לענן (בלי לחשוף מפתחות)...")
    print(ask("Say 'cloud agent works' in 5 words", "print('hi')"))

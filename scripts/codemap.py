# מפה אוטומטית של bot.py - לא מנחשים יותר חתימות
import re
src = open('bot.py', encoding='utf-8').read()
for m in re.finditer(r'^(async def|def) (\w+)\((.*?)\)', src, re.M):
    print(f"{m.group(2)}({m.group(3)[:80]})")

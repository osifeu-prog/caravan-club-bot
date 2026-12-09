import asyncio, sys
sys.path.insert(0, ".")
import bot

class Msg:
    def __init__(self):
        self.texts = []
    async def reply_text(self, text, reply_markup=None):
        self.texts.append(text)

class Upd:
    def __init__(self):
        self.message = Msg()

class Ctx:
    def __init__(self, ud):
        self.user_data = ud

def run(ud):
    u, c = Upd(), Ctx(dict(ud))
    st = asyncio.run(bot.on_booking_back(u, c))
    return st, c.user_data, u.message.texts

# payment -> DEPOSIT, clears payment only
st, ud, t = run({"payment": "bit", "deposit": "x", "people": "2"})
assert st == bot.DEPOSIT, st
assert "payment" not in ud and ud.get("deposit") == "x", ud

# deposit -> DETAILS_LICENSE
st, ud, t = run({"deposit": "x", "details_license": "123"})
assert st == bot.DETAILS_LICENSE, st
assert "deposit" not in ud and ud.get("details_license") == "123", ud

# people -> DATES, keeps nothing after people
st, ud, t = run({"people": "2"})
assert st == bot.DATES, st
assert "people" not in ud, ud

# empty -> DATES
st, ud, t = run({})
assert st == bot.DATES, st

# pickup -> PEOPLE
st, ud, t = run({"pickup": "hadera", "people": "2"})
assert st == bot.PEOPLE, st
assert "pickup" not in ud and ud.get("people") == "2", ud

print("PATCH8 TESTS OK - 5 cases")

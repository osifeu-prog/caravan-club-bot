import asyncio
import bot as B

class FakeMsg:
    def __init__(self, text=""):
        self.text = text
        self.replies = []

    async def reply_text(self, text, reply_markup=None):
        self.replies.append(text)
        return None

class FakeUser:
    id = 1

class FakeUpdate:
    def __init__(self, text):
        self.message = FakeMsg(text)
        self.effective_user = FakeUser()

class FakeCtx:
    def __init__(self):
        self.user_data = {}

def run(coro):
    return asyncio.run(coro)

def test_name_question_rejected():
    u, c = FakeUpdate("מה השם שלי?"), FakeCtx()
    assert run(B.on_details(u, c)) == B.DETAILS
    assert "details_name" not in c.user_data

def test_name_valid_passes():
    u, c = FakeUpdate("ישראל ישראלי"), FakeCtx()
    assert run(B.on_details(u, c)) == B.DETAILS_PHONE
    assert c.user_data["details_name"] == "ישראל ישראלי"

def test_license_letters_rejected():
    u, c = FakeUpdate("abcde"), FakeCtx()
    assert run(B.on_details_license(u, c)) == B.DETAILS_LICENSE
    assert "details_license" not in c.user_data

def test_license_valid_passes():
    u, c = FakeUpdate("1234567"), FakeCtx()
    c.user_data["details_name"] = "ישראל ישראלי"
    c.user_data["details_phone"] = "0500000000"
    assert run(B.on_details_license(u, c)) == B.DEPOSIT
    assert c.user_data["details_license"] == "1234567"

def test_addons_text_does_not_advance():
    u, c = FakeUpdate("אני רוצה גנרטור"), FakeCtx()
    c.user_data["addons_selected"] = []
    assert run(B.on_addons(u, c)) == B.ADDONS_S
    assert "addons_raw" not in c.user_data

def test_payment_text_never_overwrites():
    u, c = FakeUpdate("ביט"), FakeCtx()
    c.user_data["payment"] = "כרטיס"
    assert run(B.on_payment(u, c)) == B.PAYMENT
    assert c.user_data["payment"] == "כרטיס"

def test_payment_text_without_method_sets_nothing():
    u, c = FakeUpdate("שילמתי"), FakeCtx()
    assert run(B.on_payment(u, c)) == B.PAYMENT
    assert "payment" not in c.user_data
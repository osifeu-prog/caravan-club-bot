import os, sys, pathlib, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ["BOT_TOKEN"] = "123456:TESTTOKENaaaaaaaaaaaaaaaaaaaaaaaaaaa"
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["ADMIN_ID"] = "1"
os.environ["WEBHOOK_SECRET_TOKEN"] = "test-webhook-secret-not-real"

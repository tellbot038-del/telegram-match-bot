from flask import Flask
from threading import Thread
import logging
import sys

logging.getLogger('werkzeug').setLevel(logging.ERROR)

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is alive!"

@app.route('/health')
def health():
    return {"status": "ok", "message": "Telegram bot is running"}

def run():
    try:
        app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
    except Exception as e:
        print(f"❌ Keep-Alive server error: {e}", file=sys.stderr, flush=True)

def keep_alive():
    try:
        t = Thread(target=run, daemon=True)
        t.start()
        print("✅ Keep-Alive server started on port 5000", flush=True)
    except Exception as e:
        print(f"❌ Failed to start Keep-Alive server: {e}", file=sys.stderr, flush=True)

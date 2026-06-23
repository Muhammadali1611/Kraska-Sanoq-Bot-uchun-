"""
Bot sozlamalari. Maxfiy ma'lumotlar .env faylidan o'qiladi.
Token .env bo'lmasa ham ishlashi uchun shu yerda default qo'yilgan.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Telegram bot tokeni (Kraska_sanoqbot)
BOT_TOKEN = os.getenv("BOT_TOKEN", "8362600161:AAGIl-Plc-OSQctL5jQdAY-VHLbR4qVGOU0").strip()

# Admin Telegram ID lari (vergul bilan). Default — egasi.
_admin_raw = os.getenv("ADMIN_IDS", "7242956193")
ADMIN_IDS = [int(x.strip()) for x in _admin_raw.split(",") if x.strip().isdigit()]

# SQLite bazasi. Railway'da Volume ishlatsangiz DB_PATH ni o'zgartiring (masalan /data/sklad.db).
DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "sklad.db"))

# Import uchun Excel papkasi
DATA_DIR = BASE_DIR

# --- Tahlil sozlamalari ---
FAST_COVER_DAYS = 15      # qoplama shundan kam -> tez sotyapti (yashil)
SLOW_COVER_DAYS = 45      # qoplama shundan ko'p -> sekin sotyapti
STUCK_MIN_DAYS = 14       # shuncha kun o'zgarmasa va sotuv 0 -> qotgan
LOW_STOCK_QTY = 30        # qoldiq shundan kam -> Excelda qizil

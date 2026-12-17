import os
from dotenv import load_dotenv

load_dotenv()

# --- AI ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-flash-latest"
API_VERSION = "v1beta"
AI_TIMEOUT_SECONDS = 120
THINKING_LEVEL = "LOW"   # tez jawab ke liye. Khali "" rakhne par band (model ki apni default setting)

# --- Lambi PDF ke liye ---
MAX_TOTAL_CHARS = 60000          # PDF ka kitna text padhna hai (lagbhag 25-30 page)
CHUNK_CHARS = 12000              # ek AI call me kitna text
MAX_CHUNKS = 5                   # ek PDF par zyada se zyada AI calls
CHUNK_DELAY_SECONDS = 3          # do calls ke beech ka gap
TOTAL_TIME_BUDGET_SECONDS = 240  # isse zyada time lage to baaki hisse chhod do
MAX_RETRIES = 2                  # limit/busy error par dobara koshish
RETRY_WAIT_SECONDS = 25

# --- OCR ---
OCR_DPI = 200
MAX_OCR_PAGES = 20
TESSERACT_PATH = os.getenv("TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe")

# --- Login and database ---
SECRET_KEY = os.getenv("SECRET_KEY")
DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///studygenie.db")
MAX_UPLOAD_MB = 10

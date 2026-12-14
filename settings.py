import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-flash-latest"
API_VERSION = "v1beta"
AI_TIMEOUT_SECONDS = 120

MAX_TEXT_CHARS = 4000
OCR_DPI = 200
TESSERACT_PATH = os.getenv("TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe")

# Login and database
SECRET_KEY = os.getenv("SECRET_KEY")
DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///studygenie.db")
MAX_UPLOAD_MB = 10

import io
import PyPDF2
import pymupdf
import pytesseract
from PIL import Image

import settings

pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_PATH


def extract_text_normal(pdf_bytes):
    reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""
    return text


def extract_text_ocr(pdf_bytes):
    text = ""
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    for page in doc:
        pix = page.get_pixmap(dpi=settings.OCR_DPI)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text += pytesseract.image_to_string(img)
    return text


def get_text(pdf_bytes):
    """Pehle normal reading, text na mile to OCR."""
    text = extract_text_normal(pdf_bytes)
    if not text.strip():
        text = extract_text_ocr(pdf_bytes)
    return text.strip()

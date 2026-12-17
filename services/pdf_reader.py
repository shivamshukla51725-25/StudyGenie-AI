import io
import PyPDF2
import pymupdf
import pytesseract
from PIL import Image

import settings

pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_PATH


def extract_text_normal(pdf_bytes, limit):
    reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
    text, truncated = "", False
    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"
        if len(text) > limit:
            truncated = True
            break
    return text, truncated


def extract_text_ocr(pdf_bytes, limit, max_pages):
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    text, truncated = "", False
    for number, page in enumerate(doc):
        if number >= max_pages:
            truncated = True
            break
        pix = page.get_pixmap(dpi=settings.OCR_DPI)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text += pytesseract.image_to_string(img) + "\n"
        if len(text) > limit:
            truncated = True
            break
    return text, truncated


def get_text(pdf_bytes):
    """Returns (text, truncated). Pehle normal reading, text na mile to OCR."""
    limit = settings.MAX_TOTAL_CHARS
    text, truncated = extract_text_normal(pdf_bytes, limit)
    if not text.strip():
        text, truncated = extract_text_ocr(pdf_bytes, limit, settings.MAX_OCR_PAGES)
    text = text.strip()
    if len(text) > limit:
        text = text[:limit]
        truncated = True
    return text, truncated

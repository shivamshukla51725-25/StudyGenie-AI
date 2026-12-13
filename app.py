from flask import Flask, render_template, request
import PyPDF2
from google import genai
from google.genai import types
import json
import pytesseract
import pymupdf
from PIL import Image
import io
import os
from dotenv import load_dotenv

app = Flask(__name__)

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

load_dotenv()
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(api_version="v1beta", timeout=60 * 1000),
)
MODEL_NAME = "gemini-flash-latest"


def extract_text_normal(pdf_bytes):
    pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for page in pdf_reader.pages:
        text += page.extract_text()
    return text


def extract_text_ocr(pdf_bytes):
    text = ""
    pdf_doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    for page in pdf_doc:
        pix = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_bytes))
        text += pytesseract.image_to_string(img)
    return text


def find_correct_index(options, correct_answer):
    """AI chahe letter (B) bheje ya poora text, sahi option ki position nikal lo."""
    ca = str(correct_answer).strip()
    if ca == "":
        return -1
    opts = [str(o).strip() for o in options]
    letters = "ABCD"

    # 1) Poora text bilkul match
    for i, o in enumerate(opts):
        if o.lower() == ca.lower():
            return i

    # 2) Sirf letter: "B" ya "B)" ya "B." ya "Option B"
    cleaned = ca.upper().replace("OPTION", "").strip().rstrip(").:").strip()
    if len(cleaned) == 1 and cleaned in letters and letters.index(cleaned) < len(opts):
        return letters.index(cleaned)

    # 3) Letter ke saath text: "B) LAN"
    if len(ca) > 2 and ca[0].upper() in letters and ca[1] in ").:":
        idx = letters.index(ca[0].upper())
        if idx < len(opts):
            return idx

    # 4) Aadha-adhura text match
    for i, o in enumerate(opts):
        if o.lower() in ca.lower() or ca.lower() in o.lower():
            return i

    return -1


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/generate', methods=['POST'])
def generate():
    uploaded_file = request.files['pdf_file']
    selected_language = request.form.get('language', 'English')
    mode = request.form.get('mode', 'both')

    if uploaded_file.filename == '':
        return "<h2 style='color:red; text-align:center;'>Error: No file selected. Please choose a PDF and try again.</h2>"

    if not uploaded_file.filename.lower().endswith('.pdf'):
        return "<h2 style='color:red; text-align:center;'>Error: Invalid file type. Please upload a PDF file only.</h2>"

    try:
        pdf_bytes = uploaded_file.read()
        extracted_text = extract_text_normal(pdf_bytes)

        if not extracted_text.strip():
            extracted_text = extract_text_ocr(pdf_bytes)

        if not extracted_text.strip():
            return "<h2 style='color:red; text-align:center;'>Error: Could not read any text from this PDF, even with OCR. The image quality might be too low. Please try a clearer file.</h2>"

        extracted_text = extracted_text[:4000]

        quiz_shape = '{"question": "...", "options": ["option text 1", "option text 2", "option text 3", "option text 4"], "correct_answer": "exact text of the correct option"}'

        if mode == 'flashcards':
            task_instruction = "Generate exactly 8 flashcards. Return JSON with only a flashcards key."
            json_shape = '{"flashcards": [{"question": "...", "answer": "..."}]}'
        elif mode == 'quiz':
            task_instruction = "Generate exactly 8 MCQ quiz questions. Return JSON with only a quiz key."
            json_shape = '{"quiz": [' + quiz_shape + ']}'
        else:
            task_instruction = "Generate exactly 5 flashcards and 5 MCQ quiz questions. Return JSON with both keys."
            json_shape = '{"flashcards": [{"question": "...", "answer": "..."}], "quiz": [' + quiz_shape + ']}'

        prompt = f"""
        Read the following text and {task_instruction}

        Text: {extracted_text}

        Respond ONLY with valid JSON in this exact structure, nothing else before or after:
        {json_shape}

        Rules for quiz questions:
        - Each question must have exactly 4 options.
        - Do not put letters like A, B, C, D in front of the options.
        - correct_answer must be copied exactly from one of the 4 options. Never use just a letter.

        Write everything in {selected_language} language only. Do not include markdown formatting like triple backticks json, just raw JSON.
        """

        response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
        raw_text = response.text.strip()

        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1]
            if raw_text.startswith("json"):
                raw_text = raw_text[4:]

        data = json.loads(raw_text)

        quiz = data.get('quiz', [])
        for q in quiz:
            q['correct_index'] = find_correct_index(q.get('options', []), q.get('correct_answer', ''))

        return render_template(
            'result.html',
            flashcards=data.get('flashcards', []),
            quiz=quiz,
            mode=mode,
            filename=uploaded_file.filename
        )

    except Exception as e:
        return f"<h2 style='color:red; text-align:center;'>Error: AI could not generate content. Reason: {str(e)}</h2>"


if __name__ == '__main__':
    app.run(debug=True)
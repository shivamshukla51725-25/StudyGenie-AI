from flask import Flask, render_template, request

import settings
from services.pdf_reader import get_text
from services.ai import generate_study_material

app = Flask(__name__)


def error_page(message):
    return f"<h2 style='color:red; text-align:center;'>Error: {message}</h2>"


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    uploaded_file = request.files.get("pdf_file")
    language = request.form.get("language", "English")
    mode = request.form.get("mode", "both")

    if uploaded_file is None or uploaded_file.filename == "":
        return error_page("No file selected. Please choose a PDF and try again.")

    if not uploaded_file.filename.lower().endswith(".pdf"):
        return error_page("Invalid file type. Please upload a PDF file only.")

    try:
        text = get_text(uploaded_file.read())
        if not text:
            return error_page("Could not read any text from this PDF, even with OCR. "
                              "The image quality might be too low. Please try a clearer file.")

        text = text[:settings.MAX_TEXT_CHARS]
        flashcards, quiz = generate_study_material(text, mode, language)

        return render_template(
            "result.html",
            flashcards=flashcards,
            quiz=quiz,
            mode=mode,
            filename=uploaded_file.filename,
        )
    except Exception as e:
        return error_page(f"AI could not generate content. Reason: {e}")


if __name__ == "__main__":
    app.run(debug=True)

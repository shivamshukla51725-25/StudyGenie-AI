from flask import Flask, render_template, request
from flask_login import login_required

import settings
from extensions import db, login_manager
from models import User
from auth import auth_bp
from services.pdf_reader import get_text
from services.ai import generate_study_material

app = Flask(__name__)

if not settings.SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY not found. Add a line SECRET_KEY=... to the .env file. "
        "To make one, run: python -c \"import secrets; print(secrets.token_hex(32))\""
    )

app.config["SECRET_KEY"] = settings.SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = settings.DATABASE_URI
app.config["MAX_CONTENT_LENGTH"] = settings.MAX_UPLOAD_MB * 1024 * 1024

db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to continue."

app.register_blueprint(auth_bp)

with app.app_context():
    db.create_all()


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def error_page(message):
    return f"<h2 style='color:red; text-align:center;'>Error: {message}</h2>"


@app.errorhandler(413)
def too_large(e):
    return error_page(f"File is too large. Please upload a PDF smaller than {settings.MAX_UPLOAD_MB} MB.")


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
@login_required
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

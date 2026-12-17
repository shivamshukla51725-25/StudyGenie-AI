import json

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

import settings
from extensions import db, login_manager
from models import User, StudySet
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


def get_owned_set(set_id):
    """Sirf us user ka set milega jo logged in hai, warna 404."""
    return StudySet.query.filter_by(id=set_id, user_id=current_user.id).first_or_404()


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
        text, truncated = get_text(uploaded_file.read())
        if not text:
            return error_page("Could not read any text from this PDF, even with OCR. "
                              "The image quality might be too low. Please try a clearer file.")

        flashcards, quiz, note = generate_study_material(text, mode, language)
    except Exception as e:
        return error_page(f"AI could not generate content. Reason: {e}")

    notes = [note] if note else []
    if truncated:
        notes.append(f"only the first {settings.MAX_TOTAL_CHARS:,} characters read")
    title = uploaded_file.filename + (f" ({'; '.join(notes)})" if notes else "")

    study_set = StudySet(
        user_id=current_user.id,
        title=title[:255],
        mode=mode,
        language=language,
        flashcards_json=json.dumps(flashcards, ensure_ascii=False),
        quiz_json=json.dumps(quiz, ensure_ascii=False),
    )
    db.session.add(study_set)
    db.session.commit()

    # Redirect ka fayda: page refresh karne par dobara AI request (quota) nahi katti
    return redirect(url_for("view_set", set_id=study_set.id))


@app.route("/set/<int:set_id>")
@login_required
def view_set(set_id):
    study_set = get_owned_set(set_id)
    return render_template(
        "result.html",
        flashcards=study_set.flashcards,
        quiz=study_set.quiz,
        mode=study_set.mode,
        filename=study_set.title,
    )


@app.route("/library")
@login_required
def library():
    sets = (StudySet.query.filter_by(user_id=current_user.id)
            .order_by(StudySet.created_at.desc()).all())
    return render_template("library.html", sets=sets)


@app.route("/set/<int:set_id>/delete", methods=["POST"])
@login_required
def delete_set(set_id):
    study_set = get_owned_set(set_id)
    db.session.delete(study_set)
    db.session.commit()
    flash("Study set deleted.", "info")
    return redirect(url_for("library"))


if __name__ == "__main__":
    app.run(debug=True)

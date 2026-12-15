import json
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class StudySet(db.Model):
    """Ek generate kiya hua set: flashcards aur/ya quiz, kisi ek user ka."""
    __tablename__ = "study_sets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    mode = db.Column(db.String(20), nullable=False)
    language = db.Column(db.String(20), nullable=False)
    flashcards_json = db.Column(db.Text, nullable=False, default="[]")
    quiz_json = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", backref=db.backref("study_sets", lazy=True, cascade="all, delete-orphan"))

    @property
    def flashcards(self):
        return json.loads(self.flashcards_json)

    @property
    def quiz(self):
        return json.loads(self.quiz_json)

    @property
    def flashcard_count(self):
        return len(self.flashcards)

    @property
    def quiz_count(self):
        return len(self.quiz)

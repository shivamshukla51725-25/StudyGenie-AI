import json
from google import genai
from google.genai import types

import settings

_client = None


def get_client():
    """Client pehli baar zarurat padne par banta hai, taaki key na ho to saaf error mile."""
    global _client
    if _client is None:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY not found. Please add it to the .env file.")
        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(
                api_version=settings.API_VERSION,
                timeout=settings.AI_TIMEOUT_SECONDS * 1000,
            ),
        )
    return _client


def find_correct_index(options, correct_answer):
    """AI chahe letter (B) bheje ya poora text, sahi option ki position nikalo."""
    ca = str(correct_answer).strip()
    if ca == "":
        return -1
    opts = [str(o).strip() for o in options]
    letters = "ABCD"

    for i, o in enumerate(opts):
        if o.lower() == ca.lower():
            return i

    cleaned = ca.upper().replace("OPTION", "").strip().rstrip(").:").strip()
    if len(cleaned) == 1 and cleaned in letters and letters.index(cleaned) < len(opts):
        return letters.index(cleaned)

    if len(ca) > 2 and ca[0].upper() in letters and ca[1] in ").:":
        idx = letters.index(ca[0].upper())
        if idx < len(opts):
            return idx

    for i, o in enumerate(opts):
        if o.lower() in ca.lower() or ca.lower() in o.lower():
            return i

    return -1


def build_prompt(text, mode, language):
    quiz_shape = ('{"question": "...", "options": ["option text 1", "option text 2", '
                  '"option text 3", "option text 4"], "correct_answer": "exact text of the correct option"}')

    if mode == "flashcards":
        task = "Generate exactly 8 flashcards. Return JSON with only a flashcards key."
        shape = '{"flashcards": [{"question": "...", "answer": "..."}]}'
    elif mode == "quiz":
        task = "Generate exactly 8 MCQ quiz questions. Return JSON with only a quiz key."
        shape = '{"quiz": [' + quiz_shape + ']}'
    else:
        task = "Generate exactly 5 flashcards and 5 MCQ quiz questions. Return JSON with both keys."
        shape = '{"flashcards": [{"question": "...", "answer": "..."}], "quiz": [' + quiz_shape + ']}'

    return f"""
    Read the following text and {task}

    Text: {text}

    Respond ONLY with valid JSON in this exact structure, nothing else before or after:
    {shape}

    Rules for quiz questions:
    - Each question must have exactly 4 options.
    - Do not put letters like A, B, C, D in front of the options.
    - correct_answer must be copied exactly from one of the 4 options. Never use just a letter.

    Write everything in {language} language only. Do not include markdown formatting like triple backticks json, just raw JSON.
    """


def clean_json(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.split("```")[1]
        if raw_text.startswith("json"):
            raw_text = raw_text[4:]
    return json.loads(raw_text)


def generate_study_material(text, mode, language):
    """Returns (flashcards, quiz)."""
    prompt = build_prompt(text, mode, language)
    response = get_client().models.generate_content(model=settings.MODEL_NAME, contents=prompt)
    data = clean_json(response.text)

    quiz = data.get("quiz", [])
    for q in quiz:
        q["correct_index"] = find_correct_index(q.get("options", []), q.get("correct_answer", ""))

    return data.get("flashcards", []), quiz

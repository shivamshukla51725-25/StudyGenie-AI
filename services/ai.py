import json
import time

from google import genai
from google.genai import types

import settings
from services.chunking import split_into_chunks, pick_chunks

_client = None

QUIZ_SHAPE = ('{"question": "...", "options": ["option text 1", "option text 2", '
              '"option text 3", "option text 4"], "correct_answer": "exact text of the correct option"}')


class DailyLimitError(RuntimeError):
    pass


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
        if o and (o.lower() in ca.lower() or ca.lower() in o.lower()):
            return i

    return -1


def counts_for(mode, multi_part):
    """(flashcards, quiz) ki ginti ek AI call ke liye."""
    if multi_part:
        return {"flashcards": (6, 0), "quiz": (0, 6)}.get(mode, (4, 4))
    return {"flashcards": (8, 0), "quiz": (0, 8)}.get(mode, (5, 5))


def build_prompt(text, n_flash, n_quiz, language):
    parts = []
    if n_flash:
        parts.append(f"{n_flash} flashcards")
    if n_quiz:
        parts.append(f"{n_quiz} MCQ quiz questions")
    task = "Generate exactly " + " and ".join(parts) + "."

    shape_parts = []
    if n_flash:
        shape_parts.append('"flashcards": [{"question": "...", "answer": "..."}]')
    if n_quiz:
        shape_parts.append('"quiz": [' + QUIZ_SHAPE + ']')
    shape = "{" + ", ".join(shape_parts) + "}"

    return f"""
    Read the following text and {task}
    Cover different important ideas from the text and do not repeat the same question.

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
    start, end = raw_text.find("{"), raw_text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The AI reply did not contain valid data.")
    return json.loads(raw_text[start:end + 1])


_thinking_ok = True   # agar model is setting ko na maane to apne aap band ho jati hai


def make_config():
    """Thinking level LOW: kam sochkar tez jawab (summary/sawal banane ke liye kaafi)."""
    level = (settings.THINKING_LEVEL or "").upper()
    if not level:
        return None
    try:
        return types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_level=getattr(types.ThinkingLevel, level))
        )
    except AttributeError:
        return None


def call_model(prompt):
    """AI ko bulana. Limit/busy/deadline error par kuch dobara koshish karta hai."""
    global _thinking_ok
    busy_retries, deadline_retries = 0, 0
    while True:
        try:
            kwargs = {"model": settings.MODEL_NAME, "contents": prompt}
            config = make_config() if _thinking_ok else None
            if config is not None:
                kwargs["config"] = config
            return get_client().models.generate_content(**kwargs).text
        except Exception as e:
            msg = str(e)
            if "PerDay" in msg:
                raise DailyLimitError(
                    "The free daily AI limit has been reached. Please try again tomorrow."
                ) from e
            if _thinking_ok and "thinking" in msg.lower() and ("400" in msg or "INVALID_ARGUMENT" in msg):
                _thinking_ok = False          # is model par ye setting nahi chalti, bina uske chalao
                continue
            if any(k in msg for k in ("504", "DEADLINE_EXCEEDED")) and deadline_retries < 1:
                deadline_retries += 1         # deadline par sirf ek baar aur koshish
                continue
            busy = any(k in msg for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE"))
            if busy and busy_retries < settings.MAX_RETRIES:
                busy_retries += 1
                time.sleep(settings.RETRY_WAIT_SECONDS)
                continue
            raise


def clean_flashcards(items):
    good = []
    for item in items or []:
        if isinstance(item, dict):
            q, a = str(item.get("question", "")).strip(), str(item.get("answer", "")).strip()
            if q and a:
                good.append({"question": q, "answer": a})
    return good


def clean_quiz(items):
    good = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        options = [str(o).strip() for o in item.get("options", []) if str(o).strip()]
        if not question or len(options) < 2:
            continue
        index = find_correct_index(options, item.get("correct_answer", ""))
        if index < 0:
            continue  # sahi jawab pehchana nahi ja saka, aise sawal chhod do
        good.append({"question": question, "options": options,
                     "correct_answer": options[index], "correct_index": index})
    return good


def remove_duplicates(items):
    seen, unique = set(), []
    for item in items:
        key = " ".join(item["question"].lower().split())
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def generate_study_material(text, mode, language):
    """Returns (flashcards, quiz, note). note = chhota sa sandesh agar poori PDF cover nahi hui."""
    all_chunks = split_into_chunks(text, settings.CHUNK_CHARS)
    chunks = pick_chunks(all_chunks, settings.MAX_CHUNKS)
    n_flash, n_quiz = counts_for(mode, multi_part=len(chunks) > 1)

    flashcards, quiz = [], []
    done, tried, last_error = 0, 0, None
    started = time.time()

    for i, chunk in enumerate(chunks):
        if i > 0:
            if time.time() - started > settings.TOTAL_TIME_BUDGET_SECONDS:
                break
            time.sleep(settings.CHUNK_DELAY_SECONDS)
        tried += 1
        try:
            data = clean_json(call_model(build_prompt(chunk, n_flash, n_quiz, language)))
            flashcards += clean_flashcards(data.get("flashcards"))
            quiz += clean_quiz(data.get("quiz"))
            done += 1
        except DailyLimitError as e:
            last_error = e
            break
        except Exception as e:
            last_error = e

    if not n_flash:
        flashcards = []
    if not n_quiz:
        quiz = []
    flashcards, quiz = remove_duplicates(flashcards), remove_duplicates(quiz)

    if done == 0:
        raise last_error or RuntimeError("The AI did not return any content.")
    if not flashcards and not quiz:
        raise RuntimeError("The AI did not return usable questions. Please try again.")

    notes = []
    if len(all_chunks) > len(chunks):
        notes.append(f"{len(chunks)} of {len(all_chunks)} parts used")
    if done < len(chunks):
        notes.append(f"{done} of {len(chunks)} parts processed")
    return flashcards, quiz, "; ".join(notes)

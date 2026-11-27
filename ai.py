"""Calls to Ollama: making a flatmate answer.

This file knows nothing about the rules of the game: it receives instructions and a history,
and returns a text.
"""

import struct
import tempfile
from pathlib import Path

import httpx
import ollama

# Sentence used if the model returns an empty answer
FALLBACK_REPLY = "Uh… can you repeat the question?"

# Step 8: the ollama library does not handle sound, so we talk to the server directly
OLLAMA_URL = "http://localhost:11434"

# Improvement: Ollama unloads the model after 5 minutes without a question, and reloading it
# takes time. We ask it to keep the model in memory for 30 minutes, the length of a game.
KEEP_IN_MEMORY = "30m"

# Improvement: the sounds already made, so the same work is not done twice.
# Key: (model, voice, text)  ->  value: path of the WAV file
SOUNDS_ALREADY_MADE = {}


# ============================================================
# Step 3 — Bringing a flatmate to life
# ============================================================

def reply(model, system_prompt, history, question):
    """Returns the model's reply to a question, taking the history into account."""
    # The model has no memory: we send it the whole conversation on every call.
    messages = (
        [{"role": "system", "content": system_prompt}]   # the flatmate's instructions
        + history                                        # the previous questions and answers
        + [{"role": "user", "content": question}]        # the new question
    )
    response = ollama.chat(model=model, messages=messages, keep_alive=KEEP_IN_MEMORY)
    text = response.message.content.strip()
    if text == "":
        return FALLBACK_REPLY
    return text


def warm_up(model):
    """Loads the model into memory at launch, so that the first answer is fast."""
    ollama.chat(
        model=model,
        messages=[{"role": "user", "content": "Hello"}],
        keep_alive=KEEP_IN_MEMORY,
    )


# ============================================================
# Step 7 (bonus) — Evidence as an image
# ============================================================

def describe_image(model, image_path):
    """Returns one sentence, in English, describing what the model sees in the image."""
    # The model only DESCRIBES. Python (game.evidence_is_valid) decides whether
    # the evidence is right: in tests, the model accepted any image at all.
    message = {
        "role": "user",
        "content": "Describe this image in one sentence, in English. Name the main object.",
        "images": [image_path],
    }
    response = ollama.chat(model=model, messages=[message], keep_alive=KEEP_IN_MEMORY)
    return response.message.content.strip()


# ============================================================
# Step 8 (bonus) — Listening and speaking
# ============================================================

def transcribe(model, audio_path):
    """Returns the text spoken in an audio recording (WAV)."""
    with open(audio_path, "rb") as file:
        response = httpx.post(
            f"{OLLAMA_URL}/v1/audio/transcriptions",
            data={"model": model},
            files={"file": file},
            timeout=120,
        )
    response.raise_for_status()           # clear error if the server refuses
    return response.json()["text"].strip()


def fix_wav_header(sound):
    """Rewrites the two sizes in the WAV header, which Ollama leaves wrong."""
    # Ollama announces a size of 4294967295 bytes (it writes the sound as it goes).
    # A WAV file contains two sizes:
    #  - bytes 4 to 8: size of the file minus 8;
    #  - right after the word "data": size of the sound itself.
    sound = bytearray(sound)
    sound[4:8] = struct.pack("<I", len(sound) - 8)          # "<I" = 4-byte integer
    position = sound.find(b"data")
    sound[position + 4:position + 8] = struct.pack("<I", len(sound) - position - 8)
    return bytes(sound)


def speak(model, text, voice):
    """Says a text out loud and returns the path of the WAV file created."""
    # Improvement: if this text was already said with this voice, the file is reused.
    # The model often repeats the same line: that saves several seconds.
    key = (model, voice, text)
    if key in SOUNDS_ALREADY_MADE and Path(SOUNDS_ALREADY_MADE[key]).exists():
        return SOUNDS_ALREADY_MADE[key]

    response = httpx.post(
        f"{OLLAMA_URL}/v1/audio/speech",
        json={"model": model, "voice": voice, "input": text, "response_format": "wav"},
        timeout=300,
    )
    response.raise_for_status()
    sound = fix_wav_header(response.content)
    # A temporary file: it is stored in the computer's temporary folder
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as file:
        file.write(sound)
    SOUNDS_ALREADY_MADE[key] = file.name
    return file.name

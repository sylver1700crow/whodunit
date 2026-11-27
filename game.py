"""Rules of the game: game, questions, accusation, score.

This file uses ai.py (to make the flatmates talk) and storage.py (to read and save).
Rule errors are reported with a ValueError carrying a message for the player.
"""

import unicodedata
from dataclasses import dataclass, field

import ai
import config
import storage

# Adjustable values (the number of questions and the profiles are in config.py)
QUESTIONS_PER_GAME = config.QUESTIONS_PER_GAME
POINTS_EVIDENCE = 50
POINTS_CULPRIT = 40
POINTS_SPEED_MAX = 10

# Going further: the price of a hint, and the titles by score (from best to worst)
POINTS_HINT = 10
TITLES = [
    (95, "🕵️ Flatshare Sherlock"),
    (80, "🔎 Seasoned detective"),
    (50, "📋 Trainee inspector"),
    (1, "🥄 Sunday detective"),
    (0, "🙈 Gullible flatmate"),
]


# ============================================================
# Step 3 — A flatmate's instructions
# ============================================================

def build_prompt(case, suspect, all_suspects):
    """Turns a flatmate's CSV record into instructions for the model."""
    # Rules learned from testing:
    #  - NEVER tell the model it is guilty (it would confess straight away);
    #  - no words "game" or "player" (the flatmate would think it is the player);
    #  - the model copies the record: the humour comes from the CSV text.
    others = [s["name"] for s in all_suspects if s["name"] != suspect["name"]]

    if suspect["guilty"]:
        title_b = "Who you suspect"
        choices = "A, B, C or D"
    else:
        title_b = "What you noticed"
        choices = "A, B or C"

    text = (
        f"You are {suspect['name']}. You share a flat with {' and '.join(others)}.\n"
        "Someone is investigating the case below and is asking you questions.\n"
        f"The case: {case['description']}\n"
        f"Your personality: {suspect['personality']}\n"
        "\n"
        f"A. What you were doing: \"{suspect['alibi']}\"\n"
        f"B. {title_b}: \"{suspect['clue']}\"\n"
        f"C. If you are accused: \"{suspect['defense']}\"\n"
    )
    # Block D only exists for the culprit: their flaw and their ridiculous excuse
    if suspect["guilty"]:
        text += f"D. If someone tells you that {suspect['flaw']}, you answer: \"{suspect['excuse']}\"\n"

    text += (
        "\n"
        "Rules:\n"
        f"- Choose the answer {choices} that matches the question.\n"
        "- Answer in 1 to 3 sentences.\n"
        "- Do not make anything up.\n"
        "- Answer in English."
    )
    return text


# ============================================================
# Step 4 — A complete game
# ============================================================

@dataclass
class Game:
    """Record of a game in progress."""
    player: str
    case: dict
    suspects: list
    profile: str                # Step 9: name of the profile (full, image, voice, light)
    model: str                  # Step 9: the Ollama model of that profile
    level: str = config.DEFAULT_LEVEL                   # Going further
    max_questions: int = QUESTIONS_PER_GAME             # depends on the level
    questions_left: int = QUESTIONS_PER_GAME
    finished: bool = False
    # One history (list of messages) per flatmate: each one only remembers THEIR conversation
    histories: dict = field(default_factory=dict)
    # Going further: the hints already bought (texts shown to the player)
    hints_seen: list = field(default_factory=list)


def new_game(player, case_id, profile_name, profile, level=config.DEFAULT_LEVEL):
    """Creates a game, with an empty history for each flatmate."""
    if level not in config.LEVELS:
        raise ValueError(f"Unknown level. Available levels: {', '.join(config.LEVELS)}.")
    case, suspects = storage.load_case(case_id)
    # "﻿": invisible character that some terminals add. Without removing it,
    # "Steph" and "﻿Steph" would be two different players in the leaderboard.
    player = player.replace("﻿", "").strip() or "Anonymous"
    histories = {s["name"]: [] for s in suspects}
    questions = config.LEVELS[level]           # Going further: 16, 12 or 8 questions
    return Game(
        player=player, case=case, suspects=suspects,
        profile=profile_name, model=profile["model"], histories=histories,
        level=level, max_questions=questions, questions_left=questions,
    )


def find_suspect(game, name):
    """Returns the record of the flatmate with this name."""
    for suspect in game.suspects:
        if suspect["name"] == name:
            return suspect
    raise ValueError(f"{name} does not live in this flatshare.")


def ask_question(game, name, question):
    """Makes a flatmate answer, updates their history and the counter. Returns the reply."""
    if game.finished:
        raise ValueError("The game is over. Start a new game.")
    if question.strip() == "":
        return None                     # empty question: nothing happens
    if game.questions_left <= 0:
        raise ValueError("No questions left: you must name the culprit.")

    suspect = find_suspect(game, name)
    instructions = build_prompt(game.case, suspect, game.suspects)
    history = game.histories[name]

    answer = ai.reply(game.model, instructions, history, question)

    # Only THIS flatmate's history grows
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": answer})
    game.questions_left -= 1

    # Step 5: keep a record of every question asked
    storage.save_exchange(
        game.player, game.case["case_id"], name, question, answer
    )
    return answer


def strip_accents(text):
    """Puts the text in lower case and removes the accents (é -> e)."""
    # NFD splits each letter from its accent (é -> e + ´), then the accents are removed.
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def evidence_is_valid(case, description):
    """Returns True if the description contains one of the case's keywords."""
    text = strip_accents(description)
    keywords = [word.strip() for word in case["keywords"].split(",")]
    for word in keywords:
        if word != "" and word in text:
            return True
    return False


def compute_score(right_culprit, evidence_accepted, questions_left,
                  max_questions=QUESTIONS_PER_GAME, hints=0):
    """Applies the scoring: 50 for the evidence, 40 for the culprit, up to 10 for speed."""
    score = 0
    if evidence_accepted:
        score += POINTS_EVIDENCE
    if right_culprit:
        score += POINTS_CULPRIT
        # Speed only counts if the culprit is found.
        # Going further: it is computed on the number of questions of the level.
        score += round(POINTS_SPEED_MAX * questions_left / max_questions)
    # Going further: each hint bought costs points (never below 0)
    score -= POINTS_HINT * hints
    return max(score, 0)


# ============================================================
# Going further — Hints and detective title
# ============================================================

def ask_hint(game):
    """Reveals what an innocent flatmate noticed, in exchange for points. Returns the hint text."""
    # The clues of the two innocents, put together, point to the culprit:
    # they are given one at a time, and the culprit is never named directly.
    if game.finished:
        raise ValueError("Start a new game.")
    innocents = [s for s in game.suspects if not s["guilty"]]
    if len(game.hints_seen) >= len(innocents):
        raise ValueError("You already have all the hints: your turn now!")

    witness = innocents[len(game.hints_seen)]
    hint = f"{witness['name']} noticed: “{witness['clue']}”"
    game.hints_seen.append(hint)
    return hint


def detective_title(score):
    """Returns a fun title based on the score."""
    for minimum_score, title in TITLES:
        if score >= minimum_score:
            return title
    return TITLES[-1][1]


def accuse(game, accused_name, image=None, description=None):
    """Checks the accusation, computes the score, saves the game and returns the verdict."""
    if game.finished:
        raise ValueError("Start a new game.")
    if not accused_name:
        raise ValueError("First choose who you are accusing.")

    # The evidence can be described in writing (F10), shown as an image (F15, step 7),
    # or both. With neither, the evidence is simply refused.
    written_text = (description or "").strip()

    # Step 7 (bonus): if an image is given, the model says what it sees.
    seen_by_judge = ai.describe_image(game.model, image) if image else ""

    culprit = [s for s in game.suspects if s["guilty"]][0]
    right_culprit = accused_name == culprit["name"]
    # Python always decides: the keywords are searched in the written text
    # AND in what the judge saw. One keyword in either of them is enough.
    evidence_accepted = evidence_is_valid(game.case, f"{written_text} {seen_by_judge}")
    score = compute_score(
        right_culprit, evidence_accepted, game.questions_left,
        max_questions=game.max_questions, hints=len(game.hints_seen),
    )
    game.finished = True

    # Step 5: save the finished game
    storage.save_game(
        player=game.player,
        case_id=game.case["case_id"],
        case=game.case["title"],
        accused=accused_name,
        right_culprit=right_culprit,
        evidence_accepted=evidence_accepted,
        questions_used=game.max_questions - game.questions_left,
        score=score,
        profile=game.profile,
        level=game.level,
        hints=len(game.hints_seen),
    )

    return {
        "right_culprit": right_culprit,
        "evidence_accepted": evidence_accepted,
        "culprit": culprit["name"],
        "expected_evidence": game.case["expected_evidence"],
        "solution": game.case["solution"],
        "score": score,
        "image": bool(image),               # Step 7: was there an image?
        "seen_by_judge": seen_by_judge,     # Step 7: what the judge saw in the image
        "written_text": written_text,       # what the player wrote
        "hints": len(game.hints_seen),      # Going further
        "title": detective_title(score),    # Going further
    }

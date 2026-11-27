"""Game data with pandas: reading the case files, saving games, ranking players.

This file knows neither Ollama nor the rules of the game.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd

# No hard-coded path: everything starts from the folder of this file
DATA = Path(__file__).parent / "data"
CASES_FILE = DATA / "cases.csv"
SUSPECTS_FILE = DATA / "suspects.csv"
GAMES_FILE = DATA / "games.csv"
EXCHANGES_FILE = DATA / "exchanges.csv"

# All CSV files: ";" separator and utf-8-sig encoding (so that Excel shows accents properly)
SEPARATOR = ";"
ENCODING = "utf-8-sig"

GAME_COLUMNS = [
    "date", "player", "case_id", "case", "accused",
    "right_culprit", "evidence_accepted", "questions_used", "score", "profile",
    "level", "hints",                        # Going further: level and hints bought
]
EXCHANGE_COLUMNS = ["date", "player", "case_id", "suspect", "question", "reply"]


# ============================================================
# Step 2 — Reading the data
# ============================================================

def read_cases():
    """Returns the table of all the cases."""
    return pd.read_csv(CASES_FILE, sep=SEPARATOR, encoding=ENCODING)


def read_suspects(case_id):
    """Returns the table of the three flatmates of a case."""
    suspects = pd.read_csv(SUSPECTS_FILE, sep=SEPARATOR, encoding=ENCODING)
    suspects = suspects.fillna("")                          # empty cells -> ""
    suspects["guilty"] = suspects["guilty"] == "yes"        # "yes"/"no" -> True/False
    return suspects[suspects["case_id"] == case_id]


def load_case(case_id):
    """Returns (case, suspects): a dictionary and a list of dictionaries."""
    cases = read_cases()
    case = cases[cases["case_id"] == case_id].iloc[0].to_dict()
    suspects = read_suspects(case_id).to_dict("records")
    return case, suspects


# ============================================================
# Step 5 — Saving and ranking
# ============================================================

def now():
    """Returns the current date and time as text."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def append_row(file, row):
    """Adds a row (a dictionary) at the end of a CSV file."""
    new = pd.DataFrame([row])

    # Going further: if the row has columns that the old file doesn't have
    # (for example "level"), the whole file is rewritten with the new header.
    # The old rows then get an empty cell in those columns.
    if file.exists():
        old = pd.read_csv(file, sep=SEPARATOR, encoding=ENCODING)
        if list(old.columns) != list(new.columns):
            everything = pd.concat([old, new], ignore_index=True)
            everything.to_csv(file, index=False, sep=SEPARATOR, encoding=ENCODING)
            return

    # Normal case. mode="a": append at the end instead of overwriting.
    # header=not file.exists(): the header is only written the first time.
    new.to_csv(
        file, mode="a", header=not file.exists(),
        index=False, sep=SEPARATOR, encoding=ENCODING,
    )


def save_exchange(player, case_id, suspect, question, reply):
    """Adds a row to exchanges.csv for a question asked."""
    append_row(EXCHANGES_FILE, {
        "date": now(),
        "player": player,
        "case_id": case_id,
        "suspect": suspect,
        "question": question,
        "reply": reply,
    })


def save_game(player, case_id, case, accused, right_culprit,
              evidence_accepted, questions_used, score, profile,
              level="Normal", hints=0):
    """Adds a row to games.csv for a finished game."""
    append_row(GAMES_FILE, {
        "date": now(),
        "player": player,
        "case_id": case_id,
        "case": case,
        "accused": accused,
        "right_culprit": right_culprit,
        "evidence_accepted": evidence_accepted,
        "questions_used": questions_used,
        "score": score,
        "profile": profile,
        "level": level,
        "hints": hints,
    })


def read_games():
    """Returns the table of games, or an empty table if no game has been played yet."""
    if not GAMES_FILE.exists():
        return pd.DataFrame(columns=GAME_COLUMNS)
    games = pd.read_csv(GAMES_FILE, sep=SEPARATOR, encoding=ENCODING)
    # Going further: games played before levels existed have empty cells.
    # They were played with 12 questions (Normal level) and without hints.
    if "level" in games.columns:
        games["level"] = games["level"].fillna("Normal")
    if "hints" in games.columns:
        games["hints"] = games["hints"].fillna(0).astype(int)   # 1.0 -> 1
    return games


def leaderboard():
    """Returns, for each player, the total points, the number of games and the best score."""
    games = read_games()
    if games.empty:
        return pd.DataFrame(columns=["player", "points", "games", "best"])
    table = games.groupby("player").agg(
        points=("score", "sum"),
        games=("score", "count"),
        best=("score", "max"),
    )
    return table.sort_values("points", ascending=False).reset_index()


def stats_per_case():
    """Returns, for each case, the number of games, the success rate and the average questions."""
    games = read_games()
    if games.empty:
        return pd.DataFrame(columns=["case", "games", "success_percent",
                                     "avg_questions", "avg_score"])
    stats = games.groupby("case").agg(
        games=("score", "count"),
        success_percent=("right_culprit", "mean"),   # mean of True/False = share of True
        avg_questions=("questions_used", "mean"),
        avg_score=("score", "mean"),                 # Going further
    )
    stats["success_percent"] = (stats["success_percent"] * 100).round(0)
    stats["avg_questions"] = stats["avg_questions"].round(1)
    stats["avg_score"] = stats["avg_score"].round(1)
    # Going further: the hardest case first (the lowest average score)
    return stats.sort_values("avg_score").reset_index()


# ============================================================
# Going further — Analysing games and exchanges
# ============================================================

def read_exchanges():
    """Returns the table of questions asked, or an empty table if no question has been asked."""
    if not EXCHANGES_FILE.exists():
        return pd.DataFrame(columns=EXCHANGE_COLUMNS)
    return pd.read_csv(EXCHANGES_FILE, sep=SEPARATOR, encoding=ENCODING)


def questions_per_flatmate():
    """Returns the number of questions each flatmate received, from most to least questioned."""
    exchanges = read_exchanges()
    if exchanges.empty:
        return pd.DataFrame(columns=["suspect", "case_id", "questions"])
    # .size() counts the rows of each group
    table = exchanges.groupby(["suspect", "case_id"]).size().reset_index(name="questions")
    return table.sort_values("questions", ascending=False).reset_index(drop=True)


def frequent_questions(count=5):
    """Returns the most asked questions (ignoring capital letters and surrounding spaces)."""
    exchanges = read_exchanges()
    if exchanges.empty:
        return pd.DataFrame(columns=["question", "times"])
    # "Where were you?" and "where were you?  " are counted together
    questions = exchanges["question"].str.strip().str.lower()
    table = questions.value_counts().head(count).reset_index()
    table.columns = ["question", "times"]
    return table


def wrongly_accused():
    """Returns the innocent flatmates who were accused, from most to least often."""
    games = read_games()
    if games.empty:
        return pd.DataFrame(columns=["accused", "times"])
    mistakes = games[games["right_culprit"] == False]   # the games where the player was wrong
    table = mistakes["accused"].value_counts().reset_index()
    table.columns = ["accused", "times"]
    return table


def player_scores(player):
    """Returns a player's scores in the order they were played, with the number of each game."""
    games = read_games()
    # kind="stable": two games saved in the same second keep their saving order
    of_player = games[games["player"] == player].sort_values("date", kind="stable")
    table = of_player[["date", "case", "score"]].reset_index(drop=True)
    table.insert(0, "game", range(1, len(table) + 1))     # 1, 2, 3...
    return table


def player_list():
    """Returns the list of players who have already played, in alphabetical order."""
    return sorted(read_games()["player"].dropna().unique().tolist())


# ============================================================
# Checks (only when running: python storage.py)
# ============================================================
if __name__ == "__main__":
    # Step 2
    case, suspects = load_case(1)
    print(case["title"])
    for s in suspects:
        print(s["name"], "-", s["personality"], "- guilty:", s["guilty"])

    # Step 5
    print(leaderboard())
    print(stats_per_case())

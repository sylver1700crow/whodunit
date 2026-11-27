# ============================================================
# Going further — Analysing games and exchanges with pandas
# ============================================================
# Launch: python analysis.py              (all the analyses)
#         python analysis.py Steph        (plus: Steph's score history)
#
# All the computing functions are in storage.py: this file only displays.
# The same tables appear in the "Leaderboard" tab of the game.

import sys

import storage


def show(title, table):
    """Shows a title then a table, or a message if the table is empty."""
    print(f"\n=== {title} ===")
    if table.empty:
        print("(nothing yet: play a few games!)")
    else:
        print(table.to_string(index=False))


def bar(score):
    """Returns a small text bar proportional to the score (one # per 5 points)."""
    return "#" * (int(score) // 5)


def text_chart(player):
    """Shows a player's score history with text bars."""
    scores = storage.player_scores(player)
    print(f"\n=== Score history of {player} ===")
    if scores.empty:
        print("This player hasn't played any game yet.")
        return
    for _, row in scores.iterrows():
        print(f"Game {row['game']:>2} | {row['score']:>3} | {bar(row['score'])}")
    # Progress: last score minus first score
    progress = scores["score"].iloc[-1] - scores["score"].iloc[0]
    print(f"Progress since the 1st game: {progress:+d} points")


if __name__ == "__main__":
    show("Player leaderboard", storage.leaderboard())
    show("The cases, from hardest to easiest", storage.stats_per_case())
    show("Which flatmate gets the most questions?", storage.questions_per_flatmate())
    show("The most asked questions", storage.frequent_questions())
    show("Innocents wrongly accused", storage.wrongly_accused())

    # The player name can be given at launch: python analysis.py Steph
    if len(sys.argv) > 1:
        text_chart(sys.argv[1])
    else:
        for player in storage.player_list():
            text_chart(player)

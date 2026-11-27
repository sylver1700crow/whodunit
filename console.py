# ============================================================
# Step 4 — A complete game in the terminal
# ============================================================
# Launch: python console.py
# Type "accuse" instead of a name to move on to the accusation.

import config
import game
import storage


def choose_case():
    """Shows the list of cases and returns the chosen number."""
    cases = storage.read_cases()
    for _, row in cases.iterrows():
        print(f"  {row['case_id']}. {row['title']}")
    numbers = cases["case_id"].tolist()
    while True:
        choice = input("Case number: ").strip()
        if choice.isdigit() and int(choice) in numbers:
            return int(choice)
        print("Unknown number.")


def choose_level():
    """Going further: asks for the level (Enter alone = Normal level)."""
    names = list(config.LEVELS)
    for name in names:
        print(f"  {name}: {config.LEVELS[name]} questions")
    while True:
        entry = input(f"Level ({config.DEFAULT_LEVEL} if you press Enter): ").strip()
        if entry == "":
            return config.DEFAULT_LEVEL
        for name in names:
            if game.strip_accents(name) == game.strip_accents(entry):
                return name
        print("Unknown level.")


def find_name(current, entry):
    """Returns the name of the flatmate typed (ignoring accents and capitals), otherwise None."""
    for suspect in current.suspects:
        if game.strip_accents(suspect["name"]) == game.strip_accents(entry.strip()):
            return suspect["name"]
    return None


def play():
    """Plays a whole game: questions, accusation, verdict."""
    print("=== Whodunit? ===")
    player = input("Your player name: ")
    case_id = choose_case()
    # Step 9: the profile is chosen according to the machine (in the terminal, only text matters)
    profile_name, profile = config.choose_profile()
    level = choose_level()                      # Going further
    current = game.new_game(player, case_id, profile_name, profile, level)

    # Presenting the case and the flatmates
    print(f"\n{current.case['title']}")
    print(current.case["description"])
    print("\nThe flatmates:")
    for suspect in current.suspects:
        print(f"  - {suspect['name']}: {suspect['personality']}")
    print(f"\nYou have {current.questions_left} questions. Type \"accuse\" when you've found them,")
    print(f"or \"hint\" for a hint (−{game.POINTS_HINT} points).\n")

    # The questions
    while current.questions_left > 0:
        entry = input("Who are you talking to? ")
        if entry.strip().lower() == "accuse":
            break
        # Going further: a hint in exchange for points
        if entry.strip().lower() == "hint":
            try:
                print("💡", game.ask_hint(current), "\n")
            except ValueError as error:
                print(error, "\n")
            continue
        name = find_name(current, entry)
        if name is None:
            print("This flatmate isn't part of this case.")
            continue
        question = input("Your question: ")
        answer = game.ask_question(current, name, question)
        if answer is None:              # empty question: nothing is counted
            continue
        print(f"{name}: {answer}")
        print(f"Questions left: {current.questions_left}\n")

    if current.questions_left == 0:
        print("No questions left: you must name the culprit.")

    # The accusation
    accused_name = None
    while accused_name is None:
        accused_name = find_name(current, input("Who is the culprit? "))
    description = input("Describe your piece of evidence: ")
    result = game.accuse(current, accused_name, description=description)

    # The verdict
    print("\n=== Verdict ===")
    if result["right_culprit"]:
        print(f"Well done, it was {result['culprit']}!")
    else:
        print(f"Wrong, the culprit was {result['culprit']}.")
    if result["evidence_accepted"]:
        print("Evidence accepted.")
    else:
        print(f"Evidence refused. You needed: {result['expected_evidence']}.")
    print(f"Solution: {result['solution']}")
    if result["hints"] > 0:
        print(f"Hints bought: {result['hints']} (−{game.POINTS_HINT * result['hints']} points)")
    print(f"Score: {result['score']} / 100")
    print(f"Your title: {result['title']}")          # Going further


if __name__ == "__main__":
    play()

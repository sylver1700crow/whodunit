# ============================================================
# Step 3 — Bringing a flatmate to life (test file)
# ============================================================
# A flatmate from case 1 answers from their CSV record and remembers the conversation.
# Launch: python step3.py   (type "end" to stop)

import ai
import config
import game
import storage

# Since step 9, the model name is stored in config.py
MODEL = config.PROFILES["full"]["model"]

# Load case 1 and its three flatmates
case, suspects = storage.load_case(1)
names = [s["name"] for s in suspects]
print(case["title"])
print("Flatmates:", ", ".join(names))

# Choose a flatmate
name = input("Who are you talking to? ").strip()
while name not in names:
    name = input(f"Choose from {', '.join(names)}: ").strip()
suspect = [s for s in suspects if s["name"] == name][0]

# The instructions built from the record
instructions = game.build_prompt(case, suspect, suspects)

# The memory of the conversation: a list that grows
history = []

while True:
    question = input("You: ")
    if question.strip().lower() == "end":
        break
    answer = ai.reply(MODEL, instructions, history, question)
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": answer})
    print(f"{name}: {answer}")

# Suggested check:
#   Bastien: "What were you doing last night?"   -> the gym from 8 to 10 pm
#            "Did you see or hear anything?"     -> kitchen light, drawer, library closes at 8 pm
#   Léa:     "Where were you?"                   -> the library until midnight
#            "The library closes at 8 pm!"       -> "Objection! Uh… I was OUTSIDE the library…"
#            "Did you eat the tiramisu?"         -> she denies it

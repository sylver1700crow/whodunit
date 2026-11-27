# ============================================================
# Step 1 — Making the model talk
# ============================================================
# Test file: we send questions to the model and print its answers.
# Launch: python step1.py   (type "end" to stop)

# 1. Import ollama
import ollama

MODEL = "lfm3-omni"

# 3. The "system" message gives the model a character
instructions = {
    "role": "system",
    "content": "You are Bastien, a sporty guy who is always hungry. Answer in one sentence.",
}

# 4. The question loop: stop when "end" is typed
while True:
    question = input("You: ")
    if question.strip().lower() == "end":
        break

    # 2. Call the model with a list of messages
    response = ollama.chat(
        model=MODEL,
        messages=[instructions, {"role": "user", "content": question}],
    )
    print("Bastien:", response.message.content)

# To observe: ask "What's your name?" then "What did I just ask you?".
# The model doesn't remember: the history is not sent.
# This problem is solved in step 3.

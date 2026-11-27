"""Gradio interface of the game "Whodunit?" (Text and Voice modes).

This file contains no rules: it shows the screen and calls game.py and storage.py,
and ai.py for sound (Voice mode).
Launch: python app.py, then open http://localhost:7860

Tip: start, send and accuse are GENERATORS (yield instead of return).
Each yield updates the screen straight away: the player sees the text appear,
then the sound arrives a few seconds later, instead of waiting in front of a frozen screen.
"""

import sys
from pathlib import Path

import gradio as gr
import httpx

import ai
import config
import game
import storage

# ============================================================
# Step 9 (bonus) — The profile, read at launch
# ============================================================
# python app.py          -> the game picks the most complete profile it can
# python app.py light    -> forced profile (full, image, voice or light)
FORCED_PROFILE = sys.argv[1] if len(sys.argv) > 1 else None
try:
    PROFILE_NAME, PROFILE = config.choose_profile(FORCED_PROFILE)
except (ValueError, RuntimeError, ConnectionError) as error:
    # ConnectionError: Ollama is not running, so the models cannot be listed
    print(error if str(error) else "Ollama is not responding: start Ollama, then restart the game.")
    sys.exit(1)

MODEL = PROFILE["model"]
print(f"Profile: {PROFILE_NAME} (model {MODEL}, voice: {PROFILE['voice']}, image: {PROFILE['image']})")
if FORCED_PROFILE and MODEL not in config.installed_models():
    print(f"Warning: the model {MODEL} is not installed. Type: ollama pull {MODEL}")

# List of cases for the menu: (title shown, number returned)
CASES = storage.read_cases()
CASE_CHOICES = list(zip(CASES["title"], CASES["case_id"]))

# Step 8: the two game modes, and the voice that reads the case and the verdict
MODES = ["Text", "Voice"]
NARRATOR_VOICE = "female-english"

RULES = f"""
Something has gone wrong in the flatshare. Three flatmates: two tell the truth, **the third one lies**.

- 🗣️ **Question** the flatmates one by one: each one only remembers THEIR own conversation.
- ⏳ **Limited questions** depending on the level: Easy ({config.LEVELS['Easy']}),
  Normal ({config.LEVELS['Normal']}) or Hard ({config.LEVELS['Hard']}).
- 👉 **Name the culprit** and show the **piece of evidence** that gives them away.
- 🏅 **Scoring**: 50 points for the evidence, 40 for the culprit, up to 10 for speed,
  and **−{game.POINTS_HINT} points** per hint bought.
"""

# ============================================================
# Improvement — The look: a blue theme + a style.css file
# ============================================================
# The theme sets the basic colours (buttons, titles, background, font).
# "*primary_600" means: shade 600 of the main colour (here, blue).
THEME = gr.themes.Soft(
    primary_hue="blue",          # main colour: buttons, links, ticked boxes
    secondary_hue="sky",         # sky blue, for the gradients
    neutral_hue="slate",         # slightly bluish grey for text and borders
    radius_size=gr.themes.sizes.radius_lg,
    font=[gr.themes.GoogleFont("Nunito"), "Arial", "sans-serif"],   # round, readable font
).set(
    body_background_fill="#eef4ff",                     # very pale blue background
    body_background_fill_dark="#0b1220",                # night blue background in dark mode
    button_primary_background_fill="linear-gradient(90deg, *primary_600, *secondary_500)",
    button_primary_background_fill_hover="linear-gradient(90deg, *primary_700, *secondary_600)",
    button_primary_text_color="white",
    # The accusation button (variant="stop") stays red: it's the dramatic moment!
    button_cancel_background_fill="linear-gradient(90deg, #dc2626, #f97316)",
    button_cancel_background_fill_hover="linear-gradient(90deg, #b91c1c, #ea580c)",
    button_cancel_text_color="white",
    block_shadow="0 4px 14px rgba(37, 99, 235, 0.08)",  # bluish shadow under each block
    block_title_text_color="*primary_700",
    block_title_text_color_dark="*primary_300",
)
# The "cards" (banner, case, verdict…) are described in style.css
STYLE = Path(__file__).parent / "style.css"

BANNER = """
<div class="banner">
  <div class="magnifier">🔍</div>
  <div>
    <h1>Whodunit?</h1>
    <p>Trouble in the flatshare. Three suspects. One liar. Your move, detective.</p>
  </div>
</div>
"""

MEDALS = ["🥇", "🥈", "🥉"]


# ============================================================
# Small display functions
# ============================================================

def counter_text(current):
    """Returns the text of the question counter."""
    if current is None:
        return f"Questions left: **{config.QUESTIONS_PER_GAME}**"
    # Going further: the total depends on the chosen level
    text = f"Questions left: **{current.questions_left}** / {current.max_questions}"
    # Improvement: a gauge, one blue dot per question left
    used = current.max_questions - current.questions_left
    text += "  \n" + "🔵" * current.questions_left + "⚪" * used
    if current.questions_left == 0:
        text += "  \nNo questions left: you must name the culprit."
    return text


def hints_text(current):
    """Going further: returns the hints already bought, ready to display."""
    if current is None or not current.hints_seen:
        return ""
    lines = [f"💡 {hint}" for hint in current.hints_seen]
    lines.append(f"*Hints bought: {len(current.hints_seen)} "
                 f"(−{game.POINTS_HINT * len(current.hints_seen)} points)*")
    return "\n\n".join(lines)


def personality_text(current, name):
    """Returns the personality of the chosen flatmate, ready to display."""
    suspect = game.find_suspect(current, name)
    return f"🧑 **{name}**: {suspect['personality']}"


def with_medals(table):
    """Improvement: adds a "rank" column to the leaderboard, with 🥇 🥈 🥉 for the podium."""
    table = table.copy()
    ranks = [MEDALS[i] if i < len(MEDALS) else str(i + 1) for i in range(len(table))]
    table.insert(0, "rank", ranks)
    return table


def make_sound(text, voice):
    """Step 8: returns the path of the sound, or None if the sound could not be made."""
    try:
        return ai.speak(MODEL, text, voice)
    except httpx.HTTPError:
        gr.Warning("The sound could not be made, but the game goes on.")
        return None


# ============================================================
# Step 6 — The functions linked to events (+ the voice of step 8)
# ============================================================

# 2. "New game" button
def start(player, case_id, mode, level):
    """Creates the game, shows the case, clears the screen, and reads the case aloud in Voice mode."""
    if case_id is None:
        raise gr.Error("First choose a case.")
    current = game.new_game(player, case_id, PROFILE_NAME, PROFILE, level)
    names = [s["name"] for s in current.suspects]
    description = (
        f"## 📁 {current.case['title']}\n\n{current.case['description']}\n\n"
        f"The flatmates: **{', '.join(names)}**. {current.level} level: "
        f"{current.max_questions} questions. Good luck, {current.player}!"
    )

    def screen(sound, status):
        """All the outputs of start; only the sound and the status change from one yield to the next."""
        return (
            current,                                    # state of the game
            description,                                # description of the case
            gr.update(choices=names, value=names[0]),   # flatmate choice
            personality_text(current, names[0]),        # personality
            [],                                         # empty conversation
            "",                                         # empty question box
            counter_text(current),                      # counter
            gr.update(choices=names, value=None),       # culprit choice
            "",                                         # empty evidence box
            None,                                       # Step 7: image cleared
            gr.update(value="", elem_classes=[]),       # empty verdict (and no coloured frame)
            None,                                       # Step 8: microphone cleared
            sound,                                      # Step 8: speaker
            status,                                     # waiting message
            "",                                         # Going further: hints cleared
        )

    if mode != "Voice":
        yield screen(None, "")
        return

    # Step 8 (Voice mode): the case is shown first, then it is read aloud
    yield screen(None, "🔊 Preparing to read the case…")
    text = f"{current.case['title']} {current.case['description']}"
    yield screen(make_sound(text, NARRATOR_VOICE), "")


# 4. Choosing a flatmate
def change_suspect(current, name):
    """Shows the personality of the chosen flatmate and THEIR conversation."""
    if current is None or name is None:
        return "", []
    return personality_text(current, name), list(current.histories[name])


# 3. "Send" button or Enter key
def send(current, name, question, mode):
    """Asks the question, shows the answer, then has the flatmate say it in Voice mode."""
    if current is None:
        raise gr.Error("First start a new game.")
    if name is None:
        raise gr.Error("First choose who you are talking to.")

    history = list(current.histories[name])
    if question.strip() == "":                      # empty question: nothing happens
        yield current, history, question, counter_text(current), gr.update(), ""
        return

    # Improvement: straight away, the question appears and the flatmate is "thinking"
    waiting = history + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": f"*{name} is thinking…*"},
    ]
    yield current, waiting, "", counter_text(current), None, ""

    try:
        answer = game.ask_question(current, name, question)
    except ValueError as error:
        # Put the screen back as it was (question included), then warn the player
        yield current, history, question, counter_text(current), None, ""
        raise gr.Error(str(error))

    conversation = list(current.histories[name])
    if mode != "Voice":
        yield current, conversation, "", counter_text(current), None, ""
        return

    # Step 8 (Voice mode): the answer is shown, then said in the flatmate's voice (voice column)
    yield current, conversation, "", counter_text(current), None, f"🔊 {name} is warming up their voice…"
    voice = game.find_suspect(current, name)["voice"]
    yield current, conversation, "", counter_text(current), make_sound(answer, voice), ""


# 5. "It's them!" button
def accuse(current, accused_name, image, description, mode):
    """Sends the accusation, shows the verdict, then reads it aloud in Voice mode."""
    if current is None:
        raise gr.Error("First start a new game.")

    # Improvement: examining an image takes a few seconds, so we tell the player
    if image and not current.finished:
        yield current, "*🔍 The judge is examining the evidence…*", None, ""

    try:
        result = game.accuse(current, accused_name, image=image, description=description)
    except ValueError as error:
        yield current, gr.update(), None, ""        # leave the verdict already shown untouched
        raise gr.Error(str(error))

    # Remind the player what they showed: their text, and (step 7) what the judge saw
    judge_line = ""
    if result["written_text"]:
        judge_line += f"*Your description: {result['written_text']}*\n\n"
    if result["image"]:
        judge_line += f"*The judge saw: {result['seen_by_judge']}*\n\n"

    if result["right_culprit"]:
        culprit_line = f"Well done, it was {result['culprit']}!"
    else:
        culprit_line = f"Wrong, the culprit was {result['culprit']}."
    if result["evidence_accepted"]:
        evidence_line = "Evidence accepted."
    else:
        evidence_line = f"Evidence refused. You needed: {result['expected_evidence']}."
    # Improvement: a badge in front of each line (not read by the voice, see below)
    culprit_badge = "✅" if result["right_culprit"] else "❌"
    evidence_badge = "✅" if result["evidence_accepted"] else "❌"

    # Improvement: the colour of the frame (see style.css) — green, orange or red
    successes = result["right_culprit"] + result["evidence_accepted"]     # True counts as 1
    colour = ["lost", "half", "won"][successes]

    # Going further: the cost of the hints bought
    if result["hints"] > 0:
        hints_line = (f"Hints bought: {result['hints']} "
                      f"(−{game.POINTS_HINT * result['hints']} points)\n\n")
    else:
        hints_line = ""

    verdict_text = (
        f"## ⚖️ Verdict\n\n{judge_line}"
        f"{culprit_badge} **{culprit_line}**  \n{evidence_badge} {evidence_line}\n\n"
        f"**Solution:** {result['solution']}\n\n{hints_line}"
        f"# Score: {result['score']} / 100\n\n"
        f"### Your title: {result['title']}"               # Going further
    )
    # gr.update changes both the text AND the CSS classes (the coloured frame)
    verdict = gr.update(value=verdict_text, elem_classes=["verdict", colour])
    if mode != "Voice":
        yield current, verdict, None, ""
        return

    # Step 8 (Voice mode): the same verdict, without formatting, read by the narrator
    yield current, verdict, None, "🔊 Preparing to read the verdict…"
    text = (
        f"{culprit_line} {evidence_line} {result['solution']} "
        f"Score: {result['score']} out of 100."
    )
    yield current, verdict, make_sound(text, NARRATOR_VOICE), ""


# 6. "Leaderboard" tab (+ the analyses of "Going further")
def refresh_leaderboard(chosen_player):
    """Returns the leaderboard, the statistics, the analyses and the list of players."""
    players = storage.player_list()
    # Keep the player already chosen if they exist, otherwise take the first one in the list
    if chosen_player not in players:
        chosen_player = players[0] if players else None
    return (
        with_medals(storage.leaderboard()),       # Improvement: 🥇 🥈 🥉
        storage.stats_per_case(),
        storage.questions_per_flatmate(),
        storage.frequent_questions(),
        storage.wrongly_accused(),
        gr.update(choices=players, value=chosen_player),
        plot_scores(chosen_player),
    )


# ============================================================
# Going further — Hints and score history
# ============================================================

def get_hint(current):
    """Buys a hint and shows all the hints bought."""
    if current is None:
        raise gr.Error("First start a new game.")
    try:
        game.ask_hint(current)
    except ValueError as error:
        raise gr.Error(str(error))
    return current, hints_text(current)


def plot_scores(player):
    """Returns a player's scores, game after game, for the line chart."""
    if not player:
        return None                                     # no player: empty chart
    return storage.player_scores(player)


# ============================================================
# Step 8 (bonus) — Voice mode
# ============================================================

def change_mode(mode):
    """Shows the microphone and the speaker in Voice mode, hides them in Text mode."""
    in_voice = mode == "Voice"
    return gr.update(visible=in_voice, value=None), gr.update(visible=in_voice, value=None)


def dictate(audio_path):
    """Writes into the question box what the player said into the microphone."""
    if not audio_path:
        return gr.update()                      # nothing recorded: leave everything as is
    try:
        return ai.transcribe(MODEL, audio_path)
    except httpx.HTTPError:
        raise gr.Error("I couldn't listen to the recording. Try again or type your question.")


# ============================================================
# Step 6 — The screen (section 9 of the functional specification)
# ============================================================

with gr.Blocks(title="Whodunit?") as demo:
    # The state of the game, specific to each browser tab
    state = gr.State(None)

    # 1. The title banner (above the tabs) — Improvement
    gr.HTML(BANNER)

    with gr.Tab("🕵️ Play"):
        # 1. Reminder of the rules, in a panel that can be folded
        with gr.Accordion("📜 Rules of the game", open=True):
            gr.Markdown(RULES)

        # 2. Launch row: player name, case, game mode, button
        with gr.Row():
            player_box = gr.Textbox(label="Player name", placeholder="Anonymous", scale=2)
            case_choice = gr.Dropdown(CASE_CHOICES, label="Case", value=None, scale=3)
            # Step 9: Voice mode is only offered if the machine can listen and speak
            mode = gr.Radio(MODES, value="Text", label="Game mode", scale=1,
                            visible=PROFILE["voice"])
            # Going further: the level changes the number of questions
            level = gr.Radio(list(config.LEVELS), value=config.DEFAULT_LEVEL,
                             label="Level", scale=2)
            start_button = gr.Button("🔎 New game", variant="primary", scale=1)

        # 3. Description of the case, shown as a case file (style.css: .case-card)
        description = gr.Markdown(
            "📁 Choose a case, then click “New game”.",
            elem_classes="case-card",
        )

        with gr.Row():
            # 4. Left: flatmate, personality, question block (+ microphone), counter
            with gr.Column(scale=1):
                flatmate_choice = gr.Radio([], label="Who are you talking to?")
                personality = gr.Markdown("*The flatmate's personality will show here.*",
                                          elem_classes="flatmate-card")
                with gr.Group():
                    question = gr.Textbox(label="Your question",
                                          placeholder="What were you doing last night?")
                    # Step 8: the microphone, hidden in Text mode
                    microphone = gr.Audio(
                        sources=["microphone"], type="filepath", format="wav",
                        label="Dictate your question", visible=False,
                    )
                    send_button = gr.Button("Send ➤", variant="primary")
                counter = gr.Markdown(counter_text(None), elem_classes="counter")
                # Going further: a hint in exchange for points (doesn't cost a question)
                hint_button = gr.Button(f"💡 A hint? (−{game.POINTS_HINT} points)", size="sm")
                hints_area = gr.Markdown()
            # 5. Right: the conversation and the speaker
            with gr.Column(scale=2):
                conversation = gr.Chatbot(
                    label="Conversation", height=420,
                    placeholder="🕵️ Choose a flatmate and ask your first question…",
                )
                # Step 8: the speaker, which plays by itself (autoplay), hidden in Text mode
                speaker = gr.Audio(
                    label="Speaker", autoplay=True, interactive=False, visible=False,
                )
                status = gr.Markdown(elem_classes="status")   # waiting messages ("… is warming up")

        # 6. Accusation area, with a dashed frame (style.css: .accusation-area)
        with gr.Column(elem_classes="accusation-area"):
            gr.Markdown("### 👉 Accusation")
            with gr.Row():
                accused_choice = gr.Radio([], label="The culprit")
                # Step 7 (bonus): the evidence as an image, on top of the text.
                # Step 9: if the machine cannot see, the image is hidden and only the text remains.
                evidence_image = gr.Image(type="filepath", label="Evidence (image)",
                                          height=200, visible=PROFILE["image"])
                with gr.Column():
                    # F10 (essential): the evidence can ALWAYS be described in writing
                    if PROFILE["image"]:
                        label = "Evidence (write it, drop an image, or both)"
                    else:
                        label = "Evidence"
                    evidence_text = gr.Textbox(label=label,
                                               placeholder="Describe the object that gives them away")
                    accuse_button = gr.Button("It's them!", variant="stop")

        # 7. Verdict (the coloured frame is added by accuse, see style.css: .verdict)
        verdict = gr.Markdown()

    with gr.Tab("🏆 Leaderboard") as leaderboard_tab:
        leaderboard_table = gr.Dataframe(label="Player leaderboard", interactive=False)
        stats_table = gr.Dataframe(
            label="Statistics per case (hardest first)", interactive=False,
        )

        # Going further: a player's score history
        gr.Markdown("### 📈 Score history")
        player_choice = gr.Dropdown([], label="Player")
        score_chart = gr.LinePlot(x="game", y="score", y_lim=[0, 100],
                                  title="Score for each game")

        # Going further: the analyses of exchanges.csv and games.csv
        gr.Markdown("### 🔬 Fun flatshare statistics")
        with gr.Row():
            flatmates_table = gr.Dataframe(label="Most questioned flatmates", interactive=False)
            questions_table = gr.Dataframe(label="Most asked questions", interactive=False)
            wrongly_accused_table = gr.Dataframe(label="Innocents wrongly accused", interactive=False)

    # Footer: the machine's profile (step 9) and the three building blocks of the project
    gr.Markdown(
        f"Machine profile: **{PROFILE_NAME}** (model `{MODEL}`) · pandas + Ollama + Gradio",
        elem_classes="footer",
    )

    # ---------- Events ----------
    start_button.click(
        start,
        inputs=[player_box, case_choice, mode, level],
        outputs=[state, description, flatmate_choice, personality, conversation,
                 question, counter, accused_choice, evidence_text, evidence_image, verdict,
                 microphone, speaker, status, hints_area],
    )

    # Going further: hint button and player choice for the chart
    hint_button.click(get_hint, inputs=state, outputs=[state, hints_area])
    player_choice.change(plot_scores, inputs=player_choice, outputs=score_chart)

    flatmate_choice.change(
        change_suspect,
        inputs=[state, flatmate_choice],
        outputs=[personality, conversation],
    )

    sending = dict(
        fn=send,
        inputs=[state, flatmate_choice, question, mode],
        outputs=[state, conversation, question, counter, speaker, status],
    )
    send_button.click(**sending)
    question.submit(**sending)

    accuse_button.click(
        accuse,
        inputs=[state, accused_choice, evidence_image, evidence_text, mode],
        outputs=[state, verdict, speaker, status],
    )

    # Step 8: changing mode, and end of a microphone recording
    mode.change(change_mode, inputs=mode, outputs=[microphone, speaker])
    microphone.stop_recording(dictate, inputs=microphone, outputs=question)

    leaderboard_tab.select(
        refresh_leaderboard,
        inputs=player_choice,
        outputs=[leaderboard_table, stats_table, flatmates_table, questions_table,
                 wrongly_accused_table, player_choice, score_chart],
    )


if __name__ == "__main__":
    # Improvement: load the model BEFORE opening the game, so that the 1st answer is fast
    print("Warming up the model, a few seconds…")
    try:
        ai.warm_up(MODEL)
        print("Model ready.")
    except Exception:
        print(f"Ollama is not responding. Start Ollama, check that the model is installed "
              f"(ollama pull {MODEL}), then restart the game.")
    # Improvement: the blue theme and the style.css file are given at launch
    demo.launch(theme=THEME, css_paths=[STYLE])

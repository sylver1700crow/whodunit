# 🔍 Whodunit?

> Trouble in the flatshare. Three suspects. One liar. Your move, detective.

A detective game that runs in your browser. The flatmates are played by an AI model running
**locally on your computer** through [Ollama](https://ollama.com), with no Internet needed.

Final project of the **Computer Programming (with Python)** course at SKEMA Business School
(original French title: *« C'est Qui Qui ? »*).

The project brings together three building blocks:

| Library | Role in the game |
|---|---|
| **pandas** | reads the cases and flatmates, saves games, computes the leaderboard and statistics |
| **Ollama** | makes the flatmates talk, looks at an image (bonus 7), listens and speaks (bonus 8) |
| **Gradio** | the game screen in the browser |

---

## 1. The game in a nutshell

1. Choose a **case** (“Who ate the last tiramisu?”…) and a **level**, then start the game.
2. **Question** the three flatmates. Two tell the truth, but **the culprit lies**.
   A flaw gives them away, and they defend themselves with a ridiculous excuse.
3. You have a **limited number of questions**: 16 (Easy), 12 (Normal) or 8 (Hard).
4. **Name the culprit** and show the **piece of evidence**. You can write it (“a spoon”),
   drop a photo, or do both.
5. The game shows the **verdict**, a **score out of 100** and a **title**, from “Gullible flatmate” to “Flatshare Sherlock”.

### Scoring

| | Points |
|---|---|
| Right evidence | **50** |
| Right culprit | **40** |
| Speed (only if the culprit is found) | up to **10**: `round(10 × questions left / questions of the level)` |
| Each hint bought | **−10** (the score never goes below 0) |

*Example: accusing Léa with “a spoon” after 2 questions out of 12 gives
50 + 40 + round(10 × 10/12) = **98 points**.*

---

## 2. Running the game

**Requirements:**

1. Install [Ollama](https://ollama.com/download).
2. Download the model: `ollama pull lfm3-omni` (about 2 GB).
3. Install the Python libraries: `pip install -r requirements.txt`.

```bash
python check_setup.py   # checks the libraries, the data and the model
python app.py           # starts the game, then open http://localhost:7860
```

Other ways to play or explore:

```bash
python app.py light       # forces a profile: full, image, voice or light (bonus 9)
python console.py         # the same game, in the terminal (step 4)
python config.py          # which profile can this machine run?
python analysis.py        # game statistics in the terminal
python analysis.py Steph  # + one player's score history
```

---

## 3. The files

```
whodunit/
├── app.py           ← the Gradio screen (no game rules here)
├── game.py          ← the rules: game, questions, hint, accusation, score
├── ai.py            ← everything that talks to Ollama (text, image, sound)
├── storage.py       ← everything that touches the CSV files, with pandas
├── config.py        ← settings: questions, levels, machine profiles
├── style.css        ← the look: banner, cards, coloured verdict
├── console.py       ← terminal version of the game (step 4)
├── analysis.py      ← statistics in the terminal (going further)
├── step1.py, step3.py, check_setup.py   ← checks for the first steps
├── data/
│   ├── cases.csv       ← the 6 cases (read by the game)
│   ├── suspects.csv    ← the 18 flatmates, 3 per case (read by the game)
│   ├── games.csv       ← one row per finished game (created by the game)
│   └── exchanges.csv   ← one row per question asked (created by the game)
└── images/          ← photos of evidence to test bonus 7
```

### Who calls whom?

```
                 app.py  (screen)        console.py  (terminal)
                    │                        │
                    └──────────┬─────────────┘
                               ▼
                            game.py  (rules)
                     ┌─────────┼──────────┐
                     ▼         ▼          ▼
                   ai.py   storage.py   config.py
                     │         │
                  Ollama    CSV files
```

Each file has **a single responsibility**:

- `ai.py` knows **no rules**: it passes a text to the model and returns the answer.
- `storage.py` knows **nothing about Ollama**: it reads and writes tables.
- `game.py` decides everything. When a rule is broken (game over, no questions left…),
  it raises a `ValueError` with a message for the player.
- `app.py` only displays. It turns those `ValueError`s into red Gradio messages (`gr.Error`).

Thanks to this split, `console.py` and `app.py` play **exactly the same game** with the same `game.py`.

---

## 4. How it works, step by step

### 4.1 The data (`storage.py`)

All CSV files use the `;` separator and the `utf-8-sig` encoding, so that they open properly in Excel.

- `load_case(case_id)` returns the case (a dictionary) and its three flatmates (a list of dictionaries).
- In `suspects.csv`, each flatmate has an `alibi`, a `clue` (what they noticed) and a `defense`.
  The culprit also has a `flaw` and an `excuse`. Everything comes from the record: the model makes nothing up.
- `save_game` and `save_exchange` **append** a row at the end of the file
  (`mode="a"`), with the header only the first time.
- `leaderboard()`, `stats_per_case()`, `frequent_questions()`… are pandas `groupby` /
  `value_counts` calls.

### 4.2 Making a flatmate talk (`game.build_prompt` + `ai.reply`)

The flatmate's CSV record becomes **instructions** for the model:

```
You are Léa. You share a flat with Bastien and Inès.
The case: …          Your personality: …
A. What you were doing: "…"
B. Who you suspect: "…"           (or "What you noticed" for an innocent)
C. If you are accused: "…"
D. If someone tells you that …, you answer: "…"     ← only for the culprit
Rules: choose the answer A, B, C or D that matches the question. 1 to 3 sentences. Do not make anything up.
```

Three rules learned from testing:

- **never** tell the model it is guilty, otherwise it confesses straight away;
- avoid the words “game” and “player”, otherwise the flatmate thinks it is the player;
- the model **copies** the record: the humour comes from the CSV text.

**Each flatmate has their own memory**: the game keeps one history per flatmate (`game.histories[name]`).
Léa doesn't know what you asked Bastien.

### 4.3 One question, from click to answer

```
click "Send"
  → app.send             shows the question straight away, and "Léa is thinking…"
  → game.ask_question    checks the rules, builds the instructions
  → ai.reply             sends instructions + Léa's history + question to Ollama
  → game.ask_question    adds the question and answer to the history, removes 1 question,
                         saves the exchange in exchanges.csv
  → app.send             shows the answer (and, in Voice mode, has Léa say it)
```

`app.send`, `app.start` and `app.accuse` are **generators** (`yield` instead of `return`).
Each `yield` updates the screen straight away: the player sees the text, then the sound arrives a few seconds
later, instead of waiting in front of a frozen screen.

### 4.4 The accusation (`game.accuse`)

1. The player **writes** the evidence, **drops an image**, or **both**.
2. If an image is given, the model describes what it sees (`ai.describe_image`).
3. **Python decides, not the model.** The case's `keywords` (for example
   `spoon,mug,cup`) are searched in the written text **and** in what the model saw, ignoring capitals
   and accents (`strip_accents`). One keyword found is enough.
4. `compute_score` applies the scoring, then the game is saved in `games.csv`.

---

## 5. Bonus features

| Bonus | What was done | Where |
|---|---|---|
| **7 — Evidence as an image** | Drop a photo: the model describes it, Python checks the keywords. Writing the evidence is always possible too. | `ai.describe_image`, `game.accuse` |
| **8 — Voice mode** | Microphone to dictate the question, each flatmate speaks with their own voice (`voice` column), a narrator reads the case and the verdict. Sounds already made are cached, the model is warmed up at launch, and “*Léa is thinking…*” shows while waiting. | `ai.transcribe`, `ai.speak`, `app.py` |
| **9 — Adapting to the machine** | 4 profiles (full, image, voice, light). The game picks the most complete one that fits in memory, and the screen hides what the model can't do. | `config.py` |
| **10 — My own case** | Case 6: “Who scratched the flatshare's new frying pan?” (Zoé, Malik, Romain). | `data/cases.csv`, `data/suspects.csv` |

## 6. Going further

- **Levels** Easy / Normal / Hard, which change the number of questions.
- **Hints**: 💡 reveals what an innocent flatmate noticed, for 10 points. The culprit is never named directly.
- **Detective title** depending on the score.
- **Leaderboard tab**:
  - leaderboard with 🥇🥈🥉;
  - cases from hardest to easiest;
  - a player's score chart;
  - most questioned flatmates;
  - most asked questions;
  - innocents wrongly accused.
- **`analysis.py`**: the same analyses in the terminal.

## 7. The look

- A **blue Gradio theme** (`gr.themes.Soft`, Nunito font), set in `app.py` (`THEME`).
- A **`style.css`** file for the “cards”. Each class matches an `elem_classes="…"` in `app.py`:
  - the gradient banner with a swinging magnifying glass;
  - the case shown as a case file;
  - the accusation area with a dashed frame;
  - the verdict framed in **green** (culprit + evidence), **orange** (one of the two) or **red** (neither).
- A **question gauge** 🔵🔵🔵⚪⚪, and the rules in a foldable panel.
- The theme and the CSS are given at launch: `demo.launch(theme=THEME, css_paths=[STYLE])`.

---

## 8. Troubleshooting

| Problem | Solution |
|---|---|
| `Ollama is not responding` | Start the Ollama application, then restart the game. |
| `None of the game's models is installed` | `ollama pull lfm3-omni` |
| The first answer is slow | Normal: the model is loading into memory. The game warms it up at launch. |
| No sound | Check that the profile has a voice (`python config.py`). The game goes on without sound. |
| Port 7860 is already in use | An old game is still running. Close it, or open the address shown in the terminal (7861…). |

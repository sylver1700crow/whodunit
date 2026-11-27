"""Hardware profiles and game settings (used by app.py and game.py).

Step 9 (bonus) — Adapting to the machine: the game decides by itself what it can offer.
"""

import ollama
import psutil

# Number of questions per game (moved here from game.py: it is a setting)
QUESTIONS_PER_GAME = 12

# Going further — Difficulty levels: the level changes the number of questions
LEVELS = {
    "Easy": 16,
    "Normal": QUESTIONS_PER_GAME,
    "Hard": 8,
}
DEFAULT_LEVEL = "Normal"

# ============================================================
# 1. The profiles: the model, what it can do, and how much memory it needs
# ============================================================
# ram_gb: RAM needed, a little above the size of the model on disk.
PROFILES = {
    "full": {"model": "lfm3-omni", "voice": True, "image": True, "ram_gb": 3.0},
    "image": {"model": "lfm3-vl", "voice": False, "image": True, "ram_gb": 2.0},
    "voice": {"model": "lfm3-audio", "voice": True, "image": False, "ram_gb": 2.5},
    "light": {"model": "lfm2.5-thinking", "voice": False, "image": False, "ram_gb": 1.0},
}

# From the most complete to the lightest: profiles are tried in this order
ORDER = ["full", "image", "voice", "light"]


# ============================================================
# 2. What the machine has: installed models, loaded models, free memory
# ============================================================

def without_tag(name):
    """Removes the version tag from a model name: "lfm3-omni:latest" -> "lfm3-omni"."""
    return name.split(":")[0]


def installed_models():
    """Returns the list of models available in Ollama."""
    return [without_tag(m.model) for m in ollama.list().models]


def loaded_models():
    """Returns the list of models already loaded in memory by Ollama."""
    # A loaded model already takes its place: it no longer shows in the free memory,
    # but it obviously fits. Without this check, the game would think the machine is full.
    return [without_tag(m.model) for m in ollama.ps().models]


def free_ram_gb():
    """Returns the available RAM, in GB."""
    return psutil.virtual_memory().available / 1024 ** 3


# ============================================================
# 3. Choosing the profile
# ============================================================

def choose_profile(forced=None):
    """Returns (name, profile): the forced profile, otherwise the most complete one this machine can run."""
    # Profile forced at launch: python app.py light
    if forced is not None:
        if forced not in PROFILES:
            raise ValueError(
                f"Unknown profile \"{forced}\". Available profiles: {', '.join(ORDER)}."
            )
        return forced, PROFILES[forced]

    installed = installed_models()
    loaded = loaded_models()
    ram = free_ram_gb()

    # The most complete one whose model is installed AND fits in memory
    for name in ORDER:
        profile = PROFILES[name]
        if profile["model"] not in installed:
            continue
        if profile["model"] in loaded or profile["ram_gb"] <= ram:
            return name, profile

    # Nothing fits in memory: take the most complete installed one anyway
    for name in ORDER:
        if PROFILES[name]["model"] in installed:
            print(f"Warning: only {ram:.1f} GB of free memory. "
                  "The game may be slow: close other applications.")
            return name, PROFILES[name]

    # None of the game's models is installed
    raise RuntimeError(
        "None of the game's models is installed. Type in a terminal: "
        f"ollama pull {PROFILES['full']['model']}"
    )


# Check: python config.py
if __name__ == "__main__":
    print("Installed models:", installed_models())
    print("Loaded models   :", loaded_models())
    print(f"Free memory     : {free_ram_gb():.1f} GB")
    print("Chosen profile  :", choose_profile())

"""Maps recognised speech to actions. No hardware needed."""
WAKE = "robot"

COMMANDS = {
    "forward": "forward", "go forward": "forward",
    "backward": "backward", "go back": "backward",
    "turn left": "left", "turn right": "right",
    "look left": "look_left", "look right": "look_right",
    "look up": "look_up", "look down": "look_down",
    "look ahead": "look_ahead",
    "take a photo": "photo", "take a picture": "photo",
    "start video": "video_start", "end video": "video_end",
    "what do you see": "describe",
    "follow me": "follow",
}


# Phrases Vosk must be able to hear so it does not force them into a command.
# Without these, "robot do not go forward" is recognised as "robot go forward".
DECOYS = ["do not", "don't", "never", f"{WAKE} do not", f"{WAKE} don't", f"{WAKE} never"]


def grammar():
    """Closed phrase list for Vosk: far more accurate than free dictation."""
    return ["stop"] + DECOYS + [f"{WAKE} {c}" for c in COMMANDS] + [f"{WAKE} stop", "[unk]"]


def wants_stop(text):
    return "stop" in text.split()


def parse(text):
    """Return an action name or None.

    "stop" works without the wake word. Everything else must be exactly
    "robot <command>", so "robot do not go forward" is rejected.
    """
    words = text.lower().split()
    if "stop" in words:
        return "stop"
    if words.count(WAKE) != 1 or {"not", "don't", "never"} & set(words):
        return None                       # unclear or negated: do nothing
    rest = words[words.index(WAKE) + 1:]
    while rest and rest[-1] == "[unk]":   # trailing background noise
        rest.pop()
    return COMMANDS.get(" ".join(rest))

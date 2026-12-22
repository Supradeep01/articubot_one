"""Everything you are likely to tune for your own robot."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = HERE / "models"
MEDIA = HERE / "media"

# --- Motors: port -> reversed? Run check_motors.py and fix these first. ---
LEFT_MOTORS = {"M0": True, "M1": True}
RIGHT_MOTORS = {"M2": False, "M3": False}
MIN_POWER = 20        # % at which your wheels just start to turn
MAX_POWER = 60        # % hard limit; raise only once everything works
DRIVE_POWER = 40
TURN_POWER = 40
DRIVE_SECONDS = 2.0   # a spoken "forward" lasts this long, then auto-stops
TURN_SECONDS = 0.6

# --- Camera pan/tilt servos. Set to None if your camera is fixed. ---
PAN_SERVO = "P0"
TILT_SERVO = "P1"
PAN_LEFT_SIGN = 1     # use -1 if "look left" looks right
TILT_UP_SIGN = 1      # use -1 if "look up" looks down
SERVO_STEP = 20       # degrees per command
SERVO_LIMIT = 60      # degrees either side of centre

# --- Voice ---
VOSK_MODEL = MODELS / "vosk-model-small-en-us-0.15"
MIC_DEVICE = None     # None = system default (the Fusion HAT+ microphone)

# --- Vision ---
DETECTOR_MODEL = MODELS / "yolox_nano.onnx"
CONFIDENCE = 0.45
FOLLOW_STOP_HEIGHT = 0.75   # stop when the person fills this much of the frame
FOLLOW_TURN_GAIN = 35
FOLLOW_TIMEOUT = 0.6        # stop if no fresh detection arrives in this time

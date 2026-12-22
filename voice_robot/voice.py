"""Offline speech recognition (Vosk) and speech output (eSpeak)."""
import json
import queue
import threading
import time

import config
from commands import grammar, parse, wants_stop


class Speaker:
    """Speaks in the background so the robot can still hear "stop"."""

    def __init__(self, dry_run=False):
        self.queue = queue.Queue()
        self.busy = threading.Event()
        self.engine = None
        if not dry_run:
            from fusion_hat.tts import Espeak
            self.engine = Espeak()
        threading.Thread(target=self._run, daemon=True).start()

    def say(self, text):
        print("Robot:", text)
        if self.engine:
            self.queue.put(text)

    def _run(self):
        while True:
            text = self.queue.get()
            self.busy.set()
            try:
                self.engine.say(text)
                time.sleep(0.3)           # let the echo fade
            except Exception as exc:
                print("Speech failed:", exc)
            finally:
                self.busy.clear()


class Recogniser:
    """Feeds audio to Vosk and yields action names."""

    def __init__(self, sample_rate, model_path=config.VOSK_MODEL):
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        self.vosk = KaldiRecognizer(
            Model(str(model_path)), sample_rate, json.dumps(grammar()))
        self.was_muted = False

    def feed(self, audio, muted=False):
        """Return an action or None. While muted, only "stop" gets through."""
        if self.was_muted and not muted:
            self.vosk.Reset()             # forget the robot's own voice
        self.was_muted = muted
        if self.vosk.AcceptWaveform(audio):
            text = json.loads(self.vosk.Result())["text"]
            if text and text != "[unk]":
                print("Heard:", text)
            action = parse(text)
            return action if action == "stop" or not muted else None
        # React to "stop" mid-sentence instead of waiting for silence.
        if wants_stop(json.loads(self.vosk.PartialResult())["partial"]):
            self.vosk.Reset()
            return "stop"
        return None


def microphone_actions(speaker):
    import sounddevice as sd
    rate = int(sd.query_devices(config.MIC_DEVICE, "input")["default_samplerate"])
    recogniser = Recogniser(rate)
    audio = queue.Queue()

    def callback(data, frames, when, status):
        audio.put(bytes(data))

    with sd.RawInputStream(samplerate=rate, blocksize=rate // 10, dtype="int16",
                           channels=1, device=config.MIC_DEVICE, callback=callback):
        print('Listening. Say "robot forward", or just "stop". Ctrl+C quits.')
        while True:
            try:
                data = audio.get(timeout=3)
            except queue.Empty:
                raise RuntimeError("The microphone stopped sending audio") from None
            action = recogniser.feed(data, speaker.busy.is_set())
            if action:
                yield action


def keyboard_actions():
    print('Type commands such as "robot forward" or "stop". Ctrl+D quits.')
    while True:
        try:
            text = input("> ")
        except EOFError:
            return
        action = parse(text)
        if action:
            yield action
        elif text.strip():
            print("Not a command")

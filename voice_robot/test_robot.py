"""Hardware-free tests: python -m pytest test_robot.py"""
import threading
import time

import numpy as np
import pytest

import config
import main
import vision
from commands import COMMANDS, parse
from drive import Drive


class Quiet:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)


class FakeCamera:
    def frame(self):
        return np.zeros((360, 640, 3), np.uint8)

    def close(self):
        pass


PERSON = [("person", 0.9, (280, 100, 80, 150))]


class SlowDetector:
    """Blocks inside detect() until the test releases it."""

    def __init__(self):
        self.entered, self.release = threading.Event(), threading.Event()

    def detect(self, frame):
        self.entered.set()
        self.release.wait(2)
        return PERSON


def powers(drive):
    return [m.value for m in drive.left + drive.right]


@pytest.fixture
def drive():
    d = Drive(dry_run=True)
    yield d
    d.close()


@pytest.mark.parametrize("phrase,action", COMMANDS.items())
def test_every_command(phrase, action):
    assert parse(f"robot {phrase}") == action
    assert parse(phrase) is None
    assert (action in main.MOVES or action.startswith("look_")
            or action == "follow" or hasattr(main.Robot, "_" + action))


@pytest.mark.parametrize("text,action", [
    ("stop", "stop"), ("robot stop", "stop"), ("[unk] stop [unk]", "stop"),
    ("[unk] robot forward [unk]", "forward"), ("robot [unk] forward", None),
    ("robot", None), ("", None), ("robot robot go forward", None),
    ("do not robot forward", None), ("robot do not stop", "stop"),
])
def test_parse_edges(text, action):
    assert parse(text) == action


def test_move_stops_by_itself(drive):
    drive.move(40, -40, 0.1)
    assert powers(drive) == [40, 40, -40, -40]
    time.sleep(0.3)
    assert powers(drive) == [0, 0, 0, 0]


def test_power_is_capped(drive):
    drive.move(100, 10, 1)
    assert powers(drive)[0] == config.MAX_POWER
    assert powers(drive)[2] == config.MIN_POWER


def test_one_broken_motor_does_not_block_stop(drive):
    drive.move(40, 40, 5)
    good_power = drive.left[0].power

    def broken(value):
        raise OSError("i2c")
    drive.left[0].power = broken
    with pytest.raises(OSError):
        drive.stop()
    assert powers(drive)[1:] == [0, 0, 0]
    drive.left[0].power = good_power


def test_follow_steers_towards_person():
    left, right = vision.follow_power([("person", .9, (0, 0, 100, 100))], 640, 360)
    assert left < right
    left, right = vision.follow_power([("person", .9, (540, 0, 100, 100))], 640, 360)
    assert left > right
    assert vision.follow_power([("person", .9, (270, 0, 100, 350))], 640, 360) == (0, 0)
    assert vision.follow_power([("dog", .9, (0, 0, 9, 9))], 640, 360) is None


def test_stop_wins_over_a_detection_in_progress(drive):
    detector = SlowDetector()
    robot = main.Robot(drive, Quiet(), vision.PanTilt(True), FakeCamera(), detector)
    robot.handle("follow")
    assert detector.entered.wait(1)
    robot.handle("stop")
    detector.release.set()
    time.sleep(0.2)
    assert powers(drive) == [0, 0, 0, 0]
    robot.close()


def test_follow_drives_and_close_stops(drive):
    detector = SlowDetector()
    detector.release.set()
    robot = main.Robot(drive, Quiet(), vision.PanTilt(True), FakeCamera(), detector)
    robot.handle("follow")
    time.sleep(0.2)
    assert powers(drive) == [config.DRIVE_POWER] * 4
    robot.close()
    assert powers(drive) == [0, 0, 0, 0]


def test_pan_is_limited():
    pan = vision.PanTilt(dry_run=True)
    for _ in range(10):
        pan.look("left")
    assert abs(pan.angles["pan"]) == config.SERVO_LIMIT

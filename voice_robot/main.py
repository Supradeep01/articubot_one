#!/usr/bin/env python3
"""Offline voice-controlled robot: Raspberry Pi 5 + SunFounder Fusion HAT+."""
import argparse
import signal
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import config
import vision
import voice
from drive import Drive

MOVES = {   # action: (left power, right power, seconds)
    "forward": (config.DRIVE_POWER, config.DRIVE_POWER, config.DRIVE_SECONDS),
    "backward": (-config.DRIVE_POWER, -config.DRIVE_POWER, config.DRIVE_SECONDS),
    "left": (-config.TURN_POWER, config.TURN_POWER, config.TURN_SECONDS),
    "right": (config.TURN_POWER, -config.TURN_POWER, config.TURN_SECONDS),
}


class Robot:
    def __init__(self, drive, speaker, pan_tilt, camera=None, detector=None):
        self.drive, self.speaker, self.pan_tilt = drive, speaker, pan_tilt
        self.camera, self.detector = camera, detector
        self.lock = threading.Lock()      # makes "stop" win over following
        self.follow_id = 0                # changes whenever following must end
        # One worker owns the camera, so listening never waits for it.
        self.worker = ThreadPoolExecutor(max_workers=1)

    def handle(self, action):
        print("Action:", action)
        if action == "stop":
            self.halt()
        elif action in MOVES:
            with self.lock:
                self.follow_id += 1
                self.drive.move(*MOVES[action])
        elif action == "look_ahead":
            self.pan_tilt.centre()
        elif action.startswith("look_"):
            self.pan_tilt.look(action[5:])
        elif self.camera is None:
            self.speaker.say("The camera is not available")
        elif action == "follow":
            self.pan_tilt.centre()
            with self.lock:
                self.follow_id += 1
                my_id = self.follow_id
            self.speaker.say("Following")
            self.worker.submit(self._safely, self._follow_step, my_id)
        else:
            self.worker.submit(self._safely, getattr(self, "_" + action))

    def halt(self):
        with self.lock:
            self.follow_id += 1
            self.drive.stop()

    def _safely(self, job, *args):
        try:
            job(*args)
        except Exception as exc:
            print("Camera task failed:", repr(exc))
            self.halt()
            self.speaker.say("Sorry, that failed")

    def _photo(self):
        print("Saved", self.camera.photo())
        self.speaker.say("Photo saved")

    def _video_start(self):
        started = self.camera.start_video()
        self.speaker.say("Recording" if started else "Already recording")

    def _video_end(self):
        ended = self.camera.end_video()
        self.speaker.say("Video saved" if ended else "I was not recording")

    def _describe(self):
        self.speaker.say(vision.describe(self.detector.detect(self.camera.frame())))

    def _follow_step(self, my_id):
        """One detection, one steering update, then queue the next step.

        Requeueing lets photos and video commands run in between.
        """
        if my_id != self.follow_id:
            return
        frame = self.camera.frame()
        height, width = frame.shape[:2]
        power = vision.follow_power(self.detector.detect(frame), width, height)
        with self.lock:
            if my_id != self.follow_id:   # "stop" arrived during detection
                return
            if power is None:
                self.drive.stop()
            else:
                self.drive.move(*power, config.FOLLOW_TIMEOUT)
            self.worker.submit(self._safely, self._follow_step, my_id)

    def close(self):
        with self.lock:
            self.follow_id += 1
        try:
            self.drive.close()
        finally:
            self.worker.shutdown(wait=True, cancel_futures=True)
            if self.camera:
                self.camera.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyboard", action="store_true",
                        help="type commands instead of speaking")
    parser.add_argument("--dry-run", action="store_true",
                        help="print motor power; use no Fusion HAT+ or camera")
    parser.add_argument("--no-camera", action="store_true")
    args = parser.parse_args()

    # systemd and "kill" send SIGTERM: leave through the same clean-up path.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    drive = Drive(args.dry_run)
    robot = None
    try:
        speaker = voice.Speaker(args.dry_run)
        pan_tilt = vision.PanTilt(args.dry_run)
        camera = detector = None
        if not (args.dry_run or args.no_camera):
            detector = vision.Detector()
            camera = vision.Camera()
        robot = Robot(drive, speaker, pan_tilt, camera, detector)
        actions = (voice.keyboard_actions() if args.keyboard
                   else voice.microphone_actions(speaker))
        for action in actions:
            robot.handle(action)
    except KeyboardInterrupt:
        print("\nShutting down")
    finally:
        (robot or drive).close()


if __name__ == "__main__":
    main()

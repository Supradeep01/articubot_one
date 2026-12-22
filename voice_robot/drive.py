"""Four-motor skid-steer drive with an automatic stop."""
import threading
import time

import config


class FakeMotor:
    def __init__(self, name, is_reversed=False):
        self.name, self.value = name, 0

    def power(self, value):
        if value != self.value:
            print(f"  [{self.name}] {value:.0f}%")
        self.value = value


def open_motor(name, is_reversed, dry_run=False):
    if dry_run:
        return FakeMotor(name, is_reversed)
    from fusion_hat.motor import Motor
    return Motor(name, is_reversed=is_reversed)


def limit(power):
    """Skip the range where motors only hum, and cap the top speed."""
    if abs(power) < 5:
        return 0
    size = min(max(abs(power), config.MIN_POWER), config.MAX_POWER)
    return size if power > 0 else -size


class Drive:
    """Every movement has a deadline. If nobody renews it, the wheels stop."""

    def __init__(self, dry_run=False):
        self._lock = threading.RLock()
        self._deadline = None
        self._closed = threading.Event()
        self.left = [open_motor(n, r, dry_run) for n, r in config.LEFT_MOTORS.items()]
        self.right = [open_motor(n, r, dry_run) for n, r in config.RIGHT_MOTORS.items()]
        self.stop()
        self._thread = threading.Thread(target=self._watchdog, daemon=True)
        self._thread.start()

    def move(self, left, right, seconds):
        with self._lock:
            if self._closed.is_set():
                return
            self._deadline = time.monotonic() + seconds
            for motors, power in ((self.left, left), (self.right, right)):
                for motor in motors:
                    motor.power(limit(power))

    def stop(self):
        with self._lock:
            self._deadline = None
            error = None
            for motor in self.left + self.right:
                try:                      # one failure must not skip the others
                    motor.power(0)
                except Exception as exc:
                    error = exc
            if error:
                raise error

    def _watchdog(self):
        while not self._closed.wait(0.05):
            with self._lock:
                if self._deadline and time.monotonic() >= self._deadline:
                    try:
                        self.stop()
                    except Exception as exc:
                        print("Motor stop failed, retrying:", exc)
                        self._deadline = time.monotonic()

    def close(self):
        self._closed.set()
        self.stop()

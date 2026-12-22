#!/usr/bin/env python3
"""Spins one motor at a time. LIFT THE WHEELS OFF THE GROUND FIRST."""
import time

import config
from drive import open_motor

for side, ports in (("LEFT", config.LEFT_MOTORS), ("RIGHT", config.RIGHT_MOTORS)):
    for name, is_reversed in ports.items():
        input(f"Enter to spin {name}: expect a {side} wheel rolling FORWARD ")
        motor = open_motor(name, is_reversed)
        try:
            motor.power(config.DRIVE_POWER)
            time.sleep(1)
        finally:
            motor.power(0)
print("Wrong direction? Flip True/False in config.py. Wrong side? Move the port.")

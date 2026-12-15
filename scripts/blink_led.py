#!/usr/bin/env python3
"""Blink an LED on a Raspberry Pi 5.

Wiring (BCM numbering):
    GPIO17 (physical pin 11) -> 330 ohm resistor -> LED anode (long leg)
    LED cathode (short leg)  -> GND (physical pin 6)

The Pi 5 uses the RP1 I/O chip, so the old RPi.GPIO library does not work.
This script uses gpiozero, which on the Pi 5 drives the pins through lgpio.

Install (Raspberry Pi OS Bookworm has these by default):
    sudo apt install python3-gpiozero python3-lgpio

Run:
    python3 blink_led.py                 # GPIO17, 0.5 s on / 0.5 s off
    python3 blink_led.py --pin 27 --on 0.2 --off 0.8
"""

import argparse
from signal import pause

from gpiozero import LED


def main():
    parser = argparse.ArgumentParser(description="Blink an LED on a Raspberry Pi 5")
    parser.add_argument("--pin", type=int, default=17, help="BCM GPIO pin number (default: 17)")
    parser.add_argument("--on", type=float, default=0.5, help="seconds the LED stays on (default: 0.5)")
    parser.add_argument("--off", type=float, default=0.5, help="seconds the LED stays off (default: 0.5)")
    args = parser.parse_args()

    led = LED(args.pin)
    led.blink(on_time=args.on, off_time=args.off)  # runs in a background thread
    print(f"Blinking LED on GPIO{args.pin}. Press Ctrl+C to stop.")

    try:
        pause()
    except KeyboardInterrupt:
        pass
    finally:
        led.off()
        led.close()
        print("\nStopped.")


if __name__ == "__main__":
    main()

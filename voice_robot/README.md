# Offline voice robot

Raspberry Pi 5 + SunFounder Fusion HAT+ + 4 DC motors + Raspberry Pi camera.
Speech recognition, object detection and speech output all run on the Pi. The
internet is needed only during setup.

    HAT microphone -> Vosk (speech) ----> commands -> motors / servos / speaker
    Pi camera ------> YOLOX-Nano (vision) --^

## 1. Wire it (power off)

| Part | Fusion HAT+ port |
|---|---|
| Left motors | M0, M1 |
| Right motors | M2, M3 |
| Camera pan / tilt servo (optional) | PWM P0 / P1 |
| Camera | Pi 5 CSI connector (22-pin cable) |
| Battery, 6-8.4 V | HAT 3-pin power input |

Each motor may draw at most **1.8 A**, including when stalled. The HAT feeds
battery voltage straight to the motors. Set the servo options to `None` in
`config.py` if your camera is fixed.

## 2. Install the HAT library, then reboot

    curl -sSL https://raw.githubusercontent.com/sunfounder/fusion-hat/v1/install.sh | sudo bash

After the reboot:

    fusion_hat doctor          # every line should be ticked
    fusion_hat speaker setup
    rpicam-hello --list-cameras

## 3. Install this project

    cd voice_robot
    ./setup.sh

## 4. Check the motors, wheels off the ground

    .venv/bin/python check_motors.py

Fix directions and sides in `config.py`.

## 5. Run it

    .venv/bin/python main.py --keyboard   # type commands first
    .venv/bin/python main.py              # then use your voice

`--no-camera` skips the camera. `--dry-run --keyboard` works on any computer.

## Commands

| Say | Result |
|---|---|
| **"stop"** (no "robot" needed) | Stops the wheels and following |
| "robot forward" / "robot backward" | Drives 2 s, then stops |
| "robot turn left" / "robot turn right" | Short turn on the spot |
| "robot look left / right / up / down / ahead" | Moves the camera |
| "robot take a photo" | Saves to `media/` |
| "robot start video" / "robot end video" | Records to `media/` |
| "robot what do you see" | Speaks the detected objects |
| "robot follow me" | Follows the largest person in view |

Add your own in `commands.py`, then handle the action in `main.py`.

## Safety

There is no obstacle or cliff sensor: the robot **will** drive into things.
Voice "stop" can be missed over motor noise, so keep the HAT power switch within
reach. Every move has a time limit, but a killed (`kill -9`) or frozen program
cannot stop the motors. Test "follow me" in an open space, at low power.

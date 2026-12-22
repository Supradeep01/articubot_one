#!/usr/bin/env bash
# Run once on the Pi, with internet, AFTER installing the Fusion HAT+ library.
set -euo pipefail
cd "$(dirname "$0")"

if ! python3 -c "import fusion_hat" 2>/dev/null; then
  echo "Install the Fusion HAT+ library first (README step 2)." >&2
  exit 1
fi

sudo apt-get update
sudo apt-get install -y python3-venv python3-picamera2 python3-opencv \
  ffmpeg unzip curl espeak

# System packages stay visible: picamera2 and fusion_hat live there.
python3 -m venv --system-site-packages .venv
.venv/bin/pip install onnxruntime vosk sounddevice

mkdir -p models
if ! echo "c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d  models/yolox_nano.onnx" \
    | sha256sum -c --status 2>/dev/null; then
  curl -fL -o models/yolox_nano.onnx \
    https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx
  echo "c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d  models/yolox_nano.onnx" \
    | sha256sum -c
fi
if [ ! -d models/vosk-model-small-en-us-0.15 ]; then
  curl -fL -o models/vosk.zip \
    https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
  unzip -q models/vosk.zip -d models
  rm models/vosk.zip
fi
echo "Done. No internet is needed from here on."

"""Camera, pan/tilt servos and on-device object detection."""
import time

import config

COCO = (
    "person,bicycle,car,motorcycle,airplane,bus,train,truck,boat,traffic light,"
    "fire hydrant,stop sign,parking meter,bench,bird,cat,dog,horse,sheep,cow,"
    "elephant,bear,zebra,giraffe,backpack,umbrella,handbag,tie,suitcase,frisbee,"
    "skis,snowboard,sports ball,kite,baseball bat,baseball glove,skateboard,"
    "surfboard,tennis racket,bottle,wine glass,cup,fork,knife,spoon,bowl,banana,"
    "apple,sandwich,orange,broccoli,carrot,hot dog,pizza,donut,cake,chair,couch,"
    "potted plant,bed,dining table,toilet,tv,laptop,mouse,remote,keyboard,"
    "cell phone,microwave,oven,toaster,sink,refrigerator,book,clock,vase,"
    "scissors,teddy bear,hair drier,toothbrush"
).split(",")


class Detector:
    """YOLOX-Nano on the Pi's CPU through ONNX Runtime."""

    def __init__(self, path=config.DETECTOR_MODEL):
        import numpy as np
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3      # leave one core for speech
        self.session = ort.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0]
        self.size = self.input.shape[2]
        grids, strides = [], []
        for stride in (8, 16, 32):
            n = self.size // stride
            ys, xs = np.mgrid[:n, :n]
            grids.append(np.stack([xs.ravel(), ys.ravel()], 1))
            strides.append(np.full((n * n, 1), stride))
        self.grid = np.concatenate(grids)
        self.stride = np.concatenate(strides)

    def detect(self, bgr):
        """Return [(label, confidence, (x, y, width, height)), ...]."""
        import cv2
        import numpy as np
        h, w = bgr.shape[:2]
        scale = min(self.size / h, self.size / w)
        small = cv2.resize(bgr, (int(w * scale), int(h * scale)))
        canvas = np.full((self.size, self.size, 3), 114, np.uint8)
        canvas[:small.shape[0], :small.shape[1]] = small
        blob = canvas.transpose(2, 0, 1)[None].astype(np.float32)
        out = self.session.run(None, {self.input.name: blob})[0][0]

        scores = out[:, 4:5] * out[:, 5:]
        classes = scores.argmax(1)
        best = scores.max(1)
        keep = best >= config.CONFIDENCE
        centre = (out[keep, :2] + self.grid[keep]) * self.stride[keep] / scale
        size = np.exp(out[keep, 2:4]) * self.stride[keep] / scale
        boxes = np.concatenate([centre - size / 2, size], 1)
        classes, best = classes[keep], best[keep]

        found = []
        for cls in set(classes.tolist()):     # non-max suppression per class
            idx = np.flatnonzero(classes == cls)
            picked = cv2.dnn.NMSBoxes(
                boxes[idx].tolist(), best[idx].tolist(), config.CONFIDENCE, 0.45)
            for i in np.array(picked, dtype=int).ravel():
                j = idx[i]
                found.append((COCO[cls], float(best[j]), tuple(boxes[j].tolist())))
        return sorted(found, key=lambda d: -d[1])


class Camera:
    """Raspberry Pi camera: 720p for photos/video, 360p for the detector."""

    def __init__(self):
        from picamera2 import Picamera2
        config.MEDIA.mkdir(exist_ok=True)
        self.cam = Picamera2()
        # Picamera2's "RGB888" arrives as a BGR array, which OpenCV expects.
        self.cam.configure(self.cam.create_video_configuration(
            main={"size": (1280, 720), "format": "RGB888"},
            lores={"size": (640, 360), "format": "RGB888"}))
        self.cam.start()
        self.encoder = None

    def frame(self):
        return self.cam.capture_array("lores")

    def photo(self):
        import cv2
        path = config.MEDIA / time.strftime("photo_%Y%m%d_%H%M%S.jpg")
        if not cv2.imwrite(str(path), self.cam.capture_array("main")):
            raise OSError(f"could not save {path}")
        return path

    def start_video(self):
        if self.encoder:
            return False
        from picamera2.encoders import H264Encoder
        from picamera2.outputs import FfmpegOutput
        path = config.MEDIA / time.strftime("video_%Y%m%d_%H%M%S.mp4")
        encoder = H264Encoder(4_000_000)
        self.cam.start_encoder(encoder, FfmpegOutput(str(path)))
        self.encoder = encoder
        return True

    def end_video(self):
        if not self.encoder:
            return False
        self.cam.stop_encoder(self.encoder)
        self.encoder = None
        return True

    def close(self):
        self.end_video()
        self.cam.stop()
        self.cam.close()


class PanTilt:
    def __init__(self, dry_run=False):
        self.angles = {"pan": 0, "tilt": 0}
        self.servos = {}
        if not dry_run:
            for axis, port in (("pan", config.PAN_SERVO), ("tilt", config.TILT_SERVO)):
                if port:
                    from fusion_hat.servo import Servo
                    self.servos[axis] = Servo(port)
        self.centre()

    def _set(self, axis, angle):
        angle = max(-config.SERVO_LIMIT, min(config.SERVO_LIMIT, angle))
        self.angles[axis] = angle
        if axis in self.servos:
            self.servos[axis].angle(angle)

    def look(self, direction):
        axis, sign = {
            "left": ("pan", config.PAN_LEFT_SIGN),
            "right": ("pan", -config.PAN_LEFT_SIGN),
            "up": ("tilt", config.TILT_UP_SIGN),
            "down": ("tilt", -config.TILT_UP_SIGN),
        }[direction]
        self._set(axis, self.angles[axis] + sign * config.SERVO_STEP)

    def centre(self):
        self._set("pan", 0)
        self._set("tilt", 0)


def describe(detections):
    """Turn detections into a short sentence."""
    counts = {}
    for label, _, _ in detections:
        counts[label] = counts.get(label, 0) + 1
    if not counts:
        return "I do not see anything I recognise"
    return "I see " + ", ".join(f"{n} {label}" for label, n in counts.items())


def follow_power(detections, width, height):
    """Wheel power (left, right) towards the largest person, or None."""
    people = [box for label, _, box in detections if label == "person"]
    if not people:
        return None
    x, _, w, h = max(people, key=lambda b: b[2] * b[3])
    offset = (x + w / 2) / width * 2 - 1          # -1 left edge, +1 right edge
    turn = config.FOLLOW_TURN_GAIN * offset if abs(offset) > 0.15 else 0
    forward = config.DRIVE_POWER if h / height < config.FOLLOW_STOP_HEIGHT else 0
    return forward + turn, forward - turn

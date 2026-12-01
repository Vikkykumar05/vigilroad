import os
import cv2
import numpy as np
from PIL import Image
from Car_Detection.detect import detect_image
from Car_Detection.darknet import Darknet
from Mosse_Tracker.TrackerManager import Tracker


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_CFG = os.path.join(ROOT_DIR, "Car_Detection", "config", "yolov3.cfg")
DEFAULT_WEIGHTS = os.path.join(ROOT_DIR, "Car_Detection", "config", "yolov3.weights")


class Detection:
    def __init__(self, yolo=None, weights_path=None):
        self.yolo = yolo
        self.model = None
        self.weights_path = weights_path or DEFAULT_WEIGHTS
        self._tried_weights = False
        self.last_mode = "Motion Detector"

    def _ensure_yolo_model(self):
        if self.model is not None or self._tried_weights:
            return self.model
        self._tried_weights = True
        if os.path.exists(DEFAULT_CFG) and os.path.exists(self.weights_path):
            model = Darknet(DEFAULT_CFG, CUDA=False)
            model.load_weight(self.weights_path)
            model.eval()
            self.model = model
        return self.model

    @staticmethod
    def detect_moving_vehicles(frames, min_area=380, max_area=65000):
        if not frames or len(frames) < 4:
            return []
        sample = frames[: min(len(frames), 12)]
        grays = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (5, 5), 0) for f in sample]
        bg = np.median(np.stack(grays, axis=0), axis=0).astype(np.uint8)
        diff = cv2.absdiff(grays[0], bg)
        _, thresh = cv2.threshold(diff, 22, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        mask = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.dilate(mask, kernel, iterations=1)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        h, w = frames[0].shape[:2]
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < min_area or area > max_area:
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            if bw < 20 or bh < 18:
                continue
            boxes.append(["vehicle", float(max(0, x)), float(min(w - 1, x + bw)), float(max(0, y)), float(min(h - 1, y + bh)), 0.75])
        return boxes

    def detect(self, frames, frame_width, frame_height, read_file, boxes_file=None, read_file_self=False, tf=True):
        if read_file_self and boxes_file is not None:
            self.last_mode = "Saved Boxes"
            return boxes_file
        if self.yolo is not None and tf:
            self.last_mode = "TF YOLO"
            img = Image.fromarray(frames[0])
            _, boxes = self.yolo.detect_image(img)
            return boxes
        model = self._ensure_yolo_model()
        if model is not None:
            self.last_mode = "YOLOv3"
            return detect_image(frames[0], model)
        self.last_mode = "Motion Detector"
        return self.detect_moving_vehicles(frames)

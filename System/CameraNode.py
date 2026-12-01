import copy
import os
import threading
from time import time

import cv2
from System.Controller.JsonEncoder import JsonEncoder
from boxes.yoloFiles import loadFile


class CameraNode(threading.Thread):

    def __init__(
        self,
        camera_id,
        file_path=None,
        files=True,
        city="None",
        district_no="None",
        stop_event=None,
        on_status=None,
        on_frame=None,
    ):
        threading.Thread.__init__(self)
        self.daemon = True
        self.camera_id = int(camera_id)
        self.read_file = files
        self.file_path = file_path
        self.no_of_frames = 0
        self.frame_width = 480
        self.frame_height = 360
        self.city = city
        self.district_no = district_no
        self.json_encoder = JsonEncoder()
        self.stop_event = stop_event or threading.Event()
        self.on_status = on_status
        self.on_frame = on_frame

    def _emit_status(self, text):
        if self.on_status is not None:
            try:
                self.on_status(text)
            except Exception:
                pass

    def _emit_frame(self, frame, frame_no, boxes=None, is_saved_boxes=False):
        if self.on_frame is not None:
            try:
                self.on_frame(frame, frame_no, boxes or [], is_saved_boxes)
            except Exception:
                pass

    def run(self):
        self.startStreaming()

    def startStreaming(self):
        fileBoxes = None
        use_saved_boxes = False

        if self.read_file and isinstance(self.file_path, str):
            stem = os.path.splitext(os.path.basename(self.file_path))[0]
            box_path = os.path.join("boxes", f"{stem}.txt")
            if os.path.exists(box_path):
                fileBoxes = loadFile(self.file_path)
                use_saved_boxes = True
            else:
                self._emit_status(f"No pre-saved boxes at {box_path}; using live vehicle detection.")

        source = self.file_path
        is_live_stream = False
        if isinstance(source, str) and source.strip().isdigit():
            source = int(source.strip())
            is_live_stream = True
        elif isinstance(source, str) and source.strip().lower().startswith(("rtsp://", "http://", "https://")):
            is_live_stream = True

        cap = cv2.VideoCapture(source)
        if is_live_stream and cap.isOpened():
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass
        if not cap.isOpened():
            self._emit_status(f"Error: Could not open video/stream source: {self.file_path}")
            cap.release()
            return

        self._emit_status(f"Streaming Camera #{self.camera_id} ({self.city}, {self.district_no})...")
        frames = []
        t = time()
        failed_reads = 0

        try:
            while not self.stop_event.is_set():
                ret, frame = cap.read()
                if not ret or frame is None:
                    if is_live_stream and failed_reads < 15:
                        failed_reads += 1
                        self.stop_event.wait(0.05)
                        continue
                    break
                failed_reads = 0
                frame = cv2.resize(frame, (self.frame_width, self.frame_height), interpolation=cv2.INTER_AREA)
                frames.append(frame)

                self.no_of_frames += 1
                if self.no_of_frames % 3 == 1:
                    preview_boxes = []
                    idx = self.no_of_frames - 1
                    if use_saved_boxes and fileBoxes is not None and idx < len(fileBoxes):
                        preview_boxes = fileBoxes[idx]
                    self._emit_frame(frame.copy(), self.no_of_frames, preview_boxes, use_saved_boxes)
                if len(frames) == 30:
                    new_frames_list = copy.deepcopy(frames)
                    frames = frames[15:]
                    box_idx = self.no_of_frames - 30
                    new_boxes = []
                    active_read_file = False
                    if use_saved_boxes and fileBoxes is not None and box_idx < len(fileBoxes):
                        new_boxes = fileBoxes[box_idx]
                        active_read_file = True

                    self.json_encoder.feed(
                        self.camera_id,
                        self.no_of_frames - 29,
                        new_frames_list,
                        self.frame_width,
                        self.frame_height,
                        active_read_file,
                        new_boxes,
                        self.city,
                        self.district_no,
                    )
                    self._emit_status(
                        f"Cam #{self.camera_id}: sent window starting frame {self.no_of_frames - 29} "
                        f"({'pre-saved boxes' if active_read_file else 'live detection'})"
                    )
                if self.no_of_frames % 30 == 0:
                    current_time = time() - t
                    print(max(1 - current_time, 0))
                    t = time()
        finally:
            cap.release()
            if self.stop_event.is_set():
                self._emit_status(f"Stream stopped ({self.no_of_frames} frames processed).")
            else:
                self._emit_status(f"Stream finished ({self.no_of_frames} frames processed).")

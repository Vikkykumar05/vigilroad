import glob
import os
import sys
import threading
import cv2
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QImage, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from System.Alerts.EmailNotifier import CITY_DISTRICTS, DEFAULT_CITIES, EmailNotifier
from System.CameraNode import CameraNode
from System.Functions.Detection import DEFAULT_WEIGHTS, Detection
from System.UITheme import (
    APP_STYLE,
    FONT_DISPLAY,
    FONT_MONO,
    ScaledVideoLabel,
    clamp_window_to_screen,
    init_qt_application,
)

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


class DropLineEdit(QLineEdit):
    fileDropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.accept()
        else:
            e.ignore()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            self.setText(path)
            self.fileDropped.emit(path)


def draw_preview_boxes(frame, boxes):
    if not boxes:
        return frame
    out = frame.copy()
    for b in boxes:
        try:
            label = str(b[0])
            x1, x2, y1, y2 = int(float(b[1])), int(float(b[2])), int(float(b[3])), int(float(b[4]))
            # OpenCV uses BGR: (248, 189, 56) -> bright sky-cyan
            cv2.rectangle(out, (x1, y1), (x2, y2), (248, 189, 56), 2)
            cv2.putText(out, label, (x1 + 3, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (248, 189, 56), 1, cv2.LINE_AA)
        except Exception:
            continue
    return out


class Client(QWidget):
    statusChanged = pyqtSignal(int, str)
    frameChanged = pyqtSignal(int, object, int, object, bool)
    previewReady = pyqtSignal(int, object, object, int, int, float, str)

    def __init__(self):
        super().__init__()
        self.camera_thread = None
        self.stop_event = None
        self._stream_seq = 0
        self._preview_seq = 0
        self._ext_stop_event = threading.Event()
        self.notifier = EmailNotifier()

        self.setWindowTitle("VigilRoad - Camera Node")
        self.setWindowIcon(QIcon(os.path.join(ROOT_DIR, "UI", "icon.png")))
        self.setMinimumSize(540, 440)
        clamp_window_to_screen(self, 760, 660)
        self.setStyleSheet(APP_STYLE)

        self.statusChanged.connect(self._set_status)
        self.frameChanged.connect(self._on_live_frame)
        self.previewReady.connect(self._on_preview_ready)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header Strip
        hdr = QFrame()
        hdr.setObjectName("Card")
        h_lay = QHBoxLayout(hdr)
        h_lay.setContentsMargins(12, 8, 12, 8)
        h_lay.setSpacing(10)

        title = QLabel("Camera Node")
        title.setObjectName("SectionTitle")
        title.setStyleSheet(f"font-family: {FONT_DISPLAY}; font-size: 19px; font-weight: 700; color: #f59e0b;")
        h_lay.addWidget(title)
        h_lay.addStretch()

        has_weights = os.path.exists(DEFAULT_WEIGHTS)
        eng_txt = "YOLOv3 Ready" if has_weights else "OpenCV Motion + Saved Boxes"
        self.engine_pill = QLabel(eng_txt)
        self.engine_pill.setStyleSheet(
            "background: #15171c; color: #34d399; border: 1px solid #2e3440; "
            "border-radius: 12px; padding: 4px 12px; font-size: 13px; font-weight: 600;"
        )
        self.dispatch_pill = QLabel("Email Trigger: Checking...")
        self.dispatch_pill.setStyleSheet(
            "background: #15171c; color: #e5e7eb; border: 1px solid #2e3440; "
            "border-radius: 12px; padding: 4px 12px; font-size: 13px; font-weight: 600;"
        )
        h_lay.addWidget(self.engine_pill)
        h_lay.addWidget(self.dispatch_pill)
        root.addWidget(hdr)

        # Source & Zone Configuration Card
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        grid = QGridLayout(cfg_card)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setSpacing(8)

        self.source_input = DropLineEdit()
        self.source_input.setPlaceholderText("Video file, rtsp:// URL, or webcam 0")
        self.source_input.fileDropped.connect(self._on_source_selected)

        browse_btn = QPushButton("Browse")
        browse_btn.setToolTip("Upload a video file (.mp4, .mkv, .avi, .gif)")
        browse_btn.clicked.connect(self.getfiles)

        self.demo_combo = QComboBox()
        self.demo_combo.setMinimumWidth(135)
        self._populate_demos()
        self.demo_combo.currentIndexChanged.connect(self._on_demo_picked)

        test_btn = QPushButton("Preview")
        test_btn.setObjectName("SecondaryBtn")
        test_btn.setToolTip("Test source connectivity and preview initial frame")
        test_btn.clicked.connect(self.loadPreviewFromInput)

        src_row = QHBoxLayout()
        src_row.setSpacing(6)
        src_row.addWidget(self.source_input, stretch=1)
        src_row.addWidget(browse_btn)
        src_row.addWidget(self.demo_combo)
        src_row.addWidget(test_btn)

        src_lbl = QLabel("Source:")
        src_lbl.setObjectName("MutedLabel")
        grid.addWidget(src_lbl, 0, 0)
        grid.addLayout(src_row, 0, 1, 1, 5)

        self.cam_id_input = QLineEdit("1506")
        self.cam_id_input.setMaximumWidth(95)
        cam_lbl = QLabel("Cam ID:")
        cam_lbl.setObjectName("MutedLabel")
        grid.addWidget(cam_lbl, 1, 0)
        grid.addWidget(self.cam_id_input, 1, 1)

        self.city_input = QComboBox()
        self.city_input.setEditable(True)
        self.city_input.addItems(DEFAULT_CITIES)
        self.city_input.setCurrentText("Cairo")
        self.city_input.currentTextChanged.connect(self._on_city_changed)
        city_lbl = QLabel("City:")
        city_lbl.setObjectName("MutedLabel")
        grid.addWidget(city_lbl, 1, 2)
        grid.addWidget(self.city_input, 1, 3)

        self.district_input = QComboBox()
        self.district_input.setEditable(True)
        self.district_input.currentTextChanged.connect(self._update_dispatch_pill)
        dist_lbl = QLabel("District:")
        dist_lbl.setObjectName("MutedLabel")
        grid.addWidget(dist_lbl, 1, 4)
        grid.addWidget(self.district_input, 1, 5)

        self.detect_mode = QComboBox()
        self.detect_mode.addItems([
            "Auto (Saved Boxes -> Live Detector)",
            "Live Vehicle Detector",
            "Saved Boxes Only (boxes/*.txt)",
        ])
        self.detect_mode.setToolTip("Auto uses matching boxes/*.txt if available, else runs live vehicle detection.")
        det_lbl = QLabel("Detector:")
        det_lbl.setObjectName("MutedLabel")
        grid.addWidget(det_lbl, 2, 0)
        grid.addWidget(self.detect_mode, 2, 1, 1, 5)

        grid.setColumnStretch(3, 1)
        grid.setColumnStretch(5, 1)
        root.addWidget(cfg_card)

        # Live Video & Detection Preview Card
        prev_card = QFrame()
        prev_card.setObjectName("Card")
        prev_lay = QVBoxLayout(prev_card)
        prev_lay.setContentsMargins(12, 10, 12, 10)
        prev_lay.setSpacing(6)

        prev_top = QHBoxLayout()
        self.feed_meta_lbl = QLabel("Idle — pick a Demo Clip, Browse a video, or enter RTSP/webcam 0")
        self.feed_meta_lbl.setStyleSheet(f"font-family: {FONT_MONO}; color: #d1d5db; font-size: 12px; font-weight: 600;")
        self.box_count_pill = QLabel("0 Vehicles")
        self.box_count_pill.setStyleSheet(
            f"background: #15171c; color: #fbbf24; border: 1px solid #2e3440; "
            f"border-radius: 10px; padding: 3px 10px; font-family: {FONT_MONO}; font-size: 12px; font-weight: 700;"
        )
        prev_top.addWidget(self.feed_meta_lbl, stretch=1)
        prev_top.addWidget(self.box_count_pill)
        prev_lay.addLayout(prev_top)

        self.preview_label = ScaledVideoLabel("No active video stream")
        self.preview_label.setMinimumSize(260, 170)
        self.preview_label.setStyleSheet(
            "background-color: #111317; color: #d1d5db; border: 1px solid #2e3440; "
            "border-radius: 8px; font-size: 14px; font-weight: 600;"
        )
        prev_lay.addWidget(self.preview_label, stretch=1)
        root.addWidget(prev_card, stretch=1)

        # Controls + Status
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.process_btn = QPushButton("Start Stream")
        self.process_btn.setObjectName("SuccessBtn")
        self.process_btn.clicked.connect(self.sendToBk)
        btn_row.addWidget(self.process_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("DangerBtn")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(lambda: self.stopStream(wait=False))
        btn_row.addWidget(self.stop_btn)

        self.play_raw_btn = QPushButton("External Window")
        self.play_raw_btn.setObjectName("SecondaryBtn")
        self.play_raw_btn.clicked.connect(self.playVideo)
        btn_row.addWidget(self.play_raw_btn)
        root.addLayout(btn_row)

        self.status_label = QLabel("Ready")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            "background: #1e2127; border: 1px solid #2e3440; padding: 8px 10px; "
            "border-radius: 7px; color: #f3f4f6; font-size: 13px; font-weight: 600;"
        )
        root.addWidget(self.status_label)

        self._on_city_changed(self.city_input.currentText())

    def _populate_demos(self):
        self.demo_combo.addItem("Demo / Preset...", "")
        self.demo_combo.addItem("Live Webcam (0)", "0")
        preferred = ["Gif/1506.gif", "Gif/1513.gif", "Gif/1518.gif", "Gif/1528.gif"]
        seen = set()
        for p in preferred + sorted(glob.glob(os.path.join("Gif", "*.gif"))):
            norm = os.path.normpath(p)
            if os.path.exists(norm) and norm not in seen:
                seen.add(norm)
                label = os.path.basename(norm)
                self.demo_combo.addItem(f"Demo: {label}", norm)

    def _on_demo_picked(self, idx):
        path = self.demo_combo.itemData(idx)
        if path:
            self.source_input.setText(path)
            self._on_source_selected(path)

    def _on_city_changed(self, city):
        cur = self.district_input.currentText()
        dists = list(CITY_DISTRICTS.get(city.strip(), ["District 1", "District 2", "Central"]))
        self.district_input.blockSignals(True)
        self.district_input.clear()
        self.district_input.addItems(dists)
        if cur:
            self.district_input.setCurrentText(cur)
        self.district_input.blockSignals(False)
        self._update_dispatch_pill()

    def _update_dispatch_pill(self):
        cfg = self.notifier.load_config()
        if not cfg.get("enabled"):
            self.dispatch_pill.setText("Email Trigger: OFF")
            self.dispatch_pill.setStyleSheet(
                "background: #15171c; color: #d1d5db; border: 1px solid #2e3440; "
                "border-radius: 12px; padding: 4px 12px; font-size: 13px; font-weight: 600;"
            )
            return
        city = self.city_input.currentText().strip()
        dist = self.district_input.currentText().strip()
        recips, rule = self.notifier.resolve_recipients(city, dist, cfg=cfg)
        if recips:
            self.dispatch_pill.setText(f"Email: {len(recips)} ({rule})")
            self.dispatch_pill.setStyleSheet(
                "background: #052e16; color: #34d399; border: 1px solid #10b981; "
                "border-radius: 12px; padding: 4px 12px; font-size: 13px; font-weight: 600;"
            )
        else:
            self.dispatch_pill.setText("Email: No Route")
            self.dispatch_pill.setStyleSheet(
                "background: #451a03; color: #fbbf24; border: 1px solid #d97706; "
                "border-radius: 12px; padding: 4px 12px; font-size: 13px; font-weight: 600;"
            )

    def _set_status(self, seq, text):
        if seq != self._stream_seq and seq != 0:
            return
        self.status_label.setText(text)
        if "Stream finished" in text or "Stream stopped" in text or text.startswith("Error:"):
            self.process_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)

    def _render_frame(self, frame, boxes=None):
        annotated = draw_preview_boxes(frame, boxes)
        rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        fh, fw, ch = rgb.shape
        qimg = QImage(rgb.data, fw, fh, ch * fw, QImage.Format_RGB888).copy()
        self.preview_label.setVideoPixmap(QPixmap.fromImage(qimg))

    def _on_live_frame(self, seq, frame, frame_no, boxes, is_saved_boxes):
        if seq != self._stream_seq:
            return
        self._render_frame(frame, boxes)
        city = self.city_input.currentText().strip() or "Unknown"
        dist = self.district_input.currentText().strip() or "Unknown"
        mode_tag = "Saved Boxes" if is_saved_boxes else "Live Detector"
        self.feed_meta_lbl.setText(f"Cam #{self.cam_id_input.text().strip()} · {city}, {dist} · Frame #{frame_no} · {mode_tag}")
        vcnt = len(boxes or [])
        self.box_count_pill.setText(f"{vcnt} Vehicle{'s' if vcnt != 1 else ''}")

    def _on_source_selected(self, path):
        if self.camera_thread is not None and self.camera_thread.is_alive():
            self.stopStream(wait=True)
        stem = os.path.splitext(os.path.basename(path))[0]
        if stem.isdigit():
            self.cam_id_input.setText(stem)
        elif not self.cam_id_input.text().strip().isdigit():
            self.cam_id_input.setText("9001")
        self.loadVideo(path)

    def getfiles(self):
        start_dir = "Gif" if os.path.isdir("Gif") else "."
        fileName, _ = QFileDialog.getOpenFileName(
            self, "Select Video File", start_dir, "Video/Media (*.mp4 *.mkv *.avi *.gif)"
        )
        if not fileName:
            return
        self.demo_combo.blockSignals(True)
        self.demo_combo.setCurrentIndex(0)
        self.demo_combo.blockSignals(False)
        self.source_input.setText(fileName)
        self._on_source_selected(fileName)

    def loadPreviewFromInput(self):
        raw = self.source_input.text().strip()
        if not raw:
            QMessageBox.warning(self, "Missing Source", "Select a Demo clip, browse a video, or enter an RTSP URL / webcam index.")
            return
        self.loadVideo(raw)

    def _probe_source(self, path):
        src = int(path.strip()) if isinstance(path, str) and path.strip().isdigit() else path
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            cap.release()
            return None, [], 0, 0, 0.0
        frames = []
        for _ in range(6):
            ret, f = cap.read()
            if not ret or f is None:
                break
            frames.append(cv2.resize(f, (480, 360), interpolation=cv2.INTER_AREA))
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        cap.release()
        boxes = Detection.detect_moving_vehicles(frames) if len(frames) >= 4 else []
        return (frames[0] if frames else None), boxes, w, h, fps

    def _on_preview_ready(self, pseq, frame, boxes, w, h, fps, path):
        if pseq != self._preview_seq:
            return
        if frame is None:
            self._set_status(0, f"Error: Cannot open source '{path}'.")
            QMessageBox.warning(self, "Connection Failed", f"Could not open video or live stream:\n{path}")
            return
        self._render_frame(frame, boxes)
        self.feed_meta_lbl.setText(f"Preview · {w}x{h} @ {fps:.1f} FPS")
        vcnt = len(boxes or [])
        self.box_count_pill.setText(f"{vcnt} Vehicle{'s' if vcnt != 1 else ''}")
        self._set_status(0, f"Ready ({w}x{h} @ {fps:.1f} FPS)")

    def loadVideo(self, path):
        self._preview_seq += 1
        pseq = self._preview_seq
        is_local = isinstance(path, str) and os.path.exists(path)
        if is_local:
            frame, boxes, w, h, fps = self._probe_source(path)
            self._on_preview_ready(pseq, frame, boxes, w, h, fps, path)
            return

        self._set_status(0, f"Connecting to '{path}'...")
        def _bg():
            frame, boxes, w, h, fps = self._probe_source(path)
            self.previewReady.emit(pseq, frame, boxes, w, h, fps, path)
        threading.Thread(target=_bg, daemon=True).start()

    def sendToBk(self):
        src_text = self.source_input.text().strip()
        if not src_text:
            QMessageBox.warning(self, "Missing Source", "Select a video, Demo clip, RTSP URL, or webcam index.")
            return

        cam_txt = self.cam_id_input.text().strip()
        if not cam_txt.isdigit():
            QMessageBox.warning(self, "Invalid Camera ID", "Camera ID must be a positive integer (e.g. 1506).")
            return

        city = self.city_input.currentText().strip() or "Unknown"
        district = self.district_input.currentText().strip() or "Unknown"
        mode_idx = self.detect_mode.currentIndex()
        if mode_idx == 2:
            stem = os.path.splitext(os.path.basename(src_text))[0]
            box_file = os.path.join("boxes", f"{stem}.txt")
            if not os.path.exists(box_file):
                QMessageBox.warning(self, "Missing Boxes File", f"Pre-saved box file not found:\n{box_file}")
                return
            use_files = True
        elif mode_idx == 1:
            use_files = False
        else:
            use_files = True

        self.stopStream(wait=True)
        self._update_dispatch_pill()
        self._stream_seq += 1
        seq = self._stream_seq
        self.stop_event = threading.Event()
        self.process_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

        self.camera_thread = CameraNode(
            int(cam_txt),
            src_text,
            files=use_files,
            city=city,
            district_no=district,
            stop_event=self.stop_event,
            on_status=lambda txt, s=seq: self.statusChanged.emit(s, txt),
            on_frame=lambda f, n, b, sb, s=seq: self.frameChanged.emit(s, f, n, b, sb),
        )
        self.camera_thread.start()

    def stopStream(self, wait=False):
        if self.stop_event is not None:
            self.stop_event.set()
        if wait and self.camera_thread is not None and self.camera_thread.is_alive():
            self.camera_thread.join(timeout=1.5)
        self.process_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def playVideo(self):
        src_text = self.source_input.text().strip()
        if not src_text:
            QMessageBox.warning(self, "Missing Source", "Select a video or live stream source first.")
            return
        self._ext_stop_event.set()
        self._ext_stop_event = threading.Event()
        ev = self._ext_stop_event

        def _loop():
            src = int(src_text) if src_text.isdigit() else src_text
            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                self.statusChanged.emit(0, f"Error: Could not open '{src_text}' in external window.")
                return
            try:
                while cap.isOpened() and not ev.is_set():
                    ret, frame = cap.read()
                    if not ret:
                        break
                    cv2.imshow("VigilRoad - External Feed (press q to close)", frame)
                    if cv2.waitKey(25) & 0xFF == ord("q"):
                        break
            finally:
                cap.release()
                cv2.destroyAllWindows()

        threading.Thread(target=_loop, daemon=True).start()

    def closeEvent(self, event):
        self._ext_stop_event.set()
        self.stopStream(wait=True)
        super().closeEvent(event)


if __name__ == "__main__":
    app = init_qt_application(sys.argv)
    form = Client()
    form.show()
    sys.exit(app.exec_())

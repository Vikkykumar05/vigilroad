import os
import sys
import threading
import cv2
import numpy as np
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtGui import QIcon, QImage, QPixmap
from PyQt5.QtCore import Qt, pyqtSignal

from System.CameraNode import CameraNode

DEFAULT_CITIES = [
    "Cairo", "Alexandria", "Gizah", "Shubra El-Kheima", "Port Said", "Suez",
    "Luxor", "Al-Mansura", "Tanta", "Asyut", "Ismailia", "Fayyum", "Zagazig",
    "Aswan", "Damietta", "Damanhur", "Al-Minya", "Beni Suef", "Qena", "Sohag",
    "Hurghada", "Shibin El Kom", "Banha", "Arish", "Mallawi", "Bilbais",
    "Marsa Matruh", "Desouk", "Qalyub", "Abu Kabir", "Girga", "Akhmim", "Matareya",
]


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


class Client(QWidget):
    statusChanged = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.camera_thread = None
        self.stop_event = None

        self.setWindowTitle("VigilRoad - Camera Node")
        self.setWindowIcon(QIcon(os.path.join("UI", "icon.png")))
        self.resize(640, 620)
        self.setStyleSheet(
            "QWidget { background-color: #f1f5f9; color: #0f172a; font-family: 'Segoe UI', Arial; }"
            "QGroupBox { font-weight: bold; border: 1px solid #cbd5e1; border-radius: 6px; margin-top: 8px; padding-top: 10px; background: #ffffff; }"
            "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }"
            "QPushButton { background-color: #0284c7; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 7px 12px; }"
            "QPushButton:hover { background-color: #0369a1; }"
            "QPushButton:disabled { background-color: #94a3b8; }"
            "QLineEdit, QComboBox { background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 4px; padding: 5px; }"
        )

        self.statusChanged.connect(self._set_status)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Source & Manual Configuration Group
        cfg_group = QGroupBox("Camera / Live IP Stream Configuration (Manual Entry)")
        form = QFormLayout(cfg_group)

        src_row = QHBoxLayout()
        self.source_input = DropLineEdit()
        self.source_input.setPlaceholderText("Enter file path, RTSP/HTTP IP URL (rtsp://...), or webcam index (0)")
        self.source_input.fileDropped.connect(self._on_source_selected)
        src_row.addWidget(self.source_input, stretch=1)

        browse_btn = QPushButton("Browse File")
        browse_btn.clicked.connect(self.getfiles)
        src_row.addWidget(browse_btn)

        test_btn = QPushButton("Test / Preview")
        test_btn.setStyleSheet("background-color: #334155; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 7px 12px;")
        test_btn.clicked.connect(self.loadPreviewFromInput)
        src_row.addWidget(test_btn)
        form.addRow("Video / IP Stream:", src_row)

        self.cam_id_input = QLineEdit("1528")
        self.cam_id_input.setPlaceholderText("Numeric Camera ID (e.g. 1528 or 9001)")
        form.addRow("Camera ID:", self.cam_id_input)

        self.city_input = QComboBox()
        self.city_input.setEditable(True)
        self.city_input.addItems(DEFAULT_CITIES)
        self.city_input.setCurrentText("Cairo")
        form.addRow("City:", self.city_input)

        self.district_input = QLineEdit("District 1")
        self.district_input.setPlaceholderText("Enter district, street, or highway name")
        form.addRow("District / Location:", self.district_input)

        self.detect_mode = QComboBox()
        self.detect_mode.addItems([
            "Auto (Use boxes/*.txt if found, else Live Detector)",
            "Live Vehicle Detector (YOLOv3 / Motion Fallback)",
            "Pre-saved Boxes Only (boxes/*.txt)",
        ])
        form.addRow("Detection Mode:", self.detect_mode)

        root.addWidget(cfg_group)

        # Preview area
        preview_group = QGroupBox("Source Preview")
        prev_layout = QVBoxLayout(preview_group)
        self.preview_label = QLabel("Browse a video or enter an RTSP/HTTP IP URL or webcam index (0) above")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMinimumSize(560, 260)
        self.preview_label.setStyleSheet("background-color: #0f172a; color: #cbd5e1; border-radius: 6px;")
        prev_layout.addWidget(self.preview_label)
        root.addWidget(preview_group, stretch=1)

        # Action controls
        btn_row = QHBoxLayout()
        self.process_btn = QPushButton("Start Processing")
        self.process_btn.setStyleSheet("background-color: #16a34a; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 8px 14px;")
        self.process_btn.clicked.connect(self.sendToBk)
        btn_row.addWidget(self.process_btn)

        self.stop_btn = QPushButton("Stop Stream")
        self.stop_btn.setStyleSheet("background-color: #dc2626; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 8px 14px;")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stopStream)
        btn_row.addWidget(self.stop_btn)

        self.play_raw_btn = QPushButton("Open Live Window")
        self.play_raw_btn.setStyleSheet("background-color: #475569; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 8px 14px;")
        self.play_raw_btn.clicked.connect(self.playVideo)
        btn_row.addWidget(self.play_raw_btn)
        root.addLayout(btn_row)

        self.status_label = QLabel("Ready. Configure source & metadata above, then click Start Processing.")
        self.status_label.setStyleSheet("background-color: #e2e8f0; padding: 6px 10px; border-radius: 4px; font-weight: bold;")
        root.addWidget(self.status_label)

    def _set_status(self, text):
        self.status_label.setText(text)
        if "Stream finished" in text or text.startswith("Error:"):
            self.process_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)

    def _on_source_selected(self, path):
        stem = os.path.splitext(os.path.basename(path))[0]
        if stem.isdigit():
            self.cam_id_input.setText(stem)
        elif not self.cam_id_input.text().strip().isdigit():
            self.cam_id_input.setText("9001")
        self.loadVideo(path)

    def getfiles(self):
        fileName, _ = QFileDialog.getOpenFileName(self, "Select Video File", "videos", "*.mp4 *.mkv *.avi")
        if not fileName:
            return
        self.source_input.setText(fileName)
        self._on_source_selected(fileName)

    def _parsed_source(self):
        raw = self.source_input.text().strip()
        if raw.isdigit():
            return int(raw)
        return raw

    def loadPreviewFromInput(self):
        raw = self.source_input.text().strip()
        if not raw:
            QMessageBox.warning(self, "Missing Source", "Enter a video path, RTSP/HTTP URL, or webcam index (e.g. 0).")
            return
        self.loadVideo(raw)

    def loadVideo(self, path):
        src = int(path.strip()) if isinstance(path, str) and path.strip().isdigit() else path
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            cap.release()
            self._set_status(f"Error: Cannot open source '{path}'. Check path/URL/credentials.")
            QMessageBox.warning(self, "Connection Failed", f"Could not open video or live stream:\n{path}")
            return

        ret, frame = cap.read()
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        cap.release()

        if not ret or frame is None:
            self._set_status(f"Error: Connected to '{path}' but failed to read a frame.")
            return

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        fh, fw, ch = rgb.shape
        qimg = QImage(rgb.data, fw, fh, ch * fw, QImage.Format_RGB888).copy()
        pix = QPixmap.fromImage(qimg).scaled(560, 260, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.preview_label.setPixmap(pix)
        self._set_status(f"Source connected ({w}x{h} @ {fps:.1f} FPS). Ready to process.")

    def sendToBk(self):
        src_text = self.source_input.text().strip()
        if not src_text:
            QMessageBox.warning(self, "Missing Source", "Please browse a video file or enter an IP/RTSP URL or webcam index.")
            return

        cam_txt = self.cam_id_input.text().strip()
        if not cam_txt.isdigit():
            QMessageBox.warning(self, "Invalid Camera ID", "Camera ID must be a positive integer (e.g. 1528 or 9001).")
            return

        city = self.city_input.currentText().strip() or "Unknown"
        district = self.district_input.text().strip() or "Unknown"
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
            use_files = True  # Auto: CameraNode checks boxes/<stem>.txt and falls back to live detection

        self.stopStream()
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
            on_status=self.statusChanged.emit,
        )
        self.camera_thread.start()

    def stopStream(self):
        if self.stop_event is not None:
            self.stop_event.set()
        self.process_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def playVideo(self):
        src_text = self.source_input.text().strip()
        if not src_text:
            return
        src = int(src_text) if src_text.isdigit() else src_text
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            self._set_status(f"Error: Could not open '{src_text}' for live window.")
            return
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            cv2.imshow("VigilRoad - Live Camera Feed (press q to close)", frame)
            if cv2.waitKey(25) & 0xFF == ord("q"):
                break
        cap.release()
        cv2.destroyAllWindows()

    def closeEvent(self, event):
        self.stopStream()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    form = Client()
    form.show()
    sys.exit(app.exec_())

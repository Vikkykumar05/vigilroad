import os
import sys
import cv2
import zmq
from numpy import ndarray
from pygame import mixer
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QDateEdit,
    QDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtGui import QColor, QDesktopServices, QFont, QIcon, QImage, QPixmap
from PyQt5.QtCore import QDate, QSize, Qt, QTime, QThread, QUrl, QObject, pyqtSignal, pyqtSlot

from System.Data.CONSTANTS import *
from System.Controller.JsonEncoder import JsonEncoder


def bgr_to_pixmap(img, max_w=None, max_h=None):
    if not isinstance(img, ndarray) or img.size == 0:
        img = cv2.imread(os.path.join("UI", "notfound.png"))
    if img is None:
        return QPixmap()
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
    pix = QPixmap.fromImage(qimg)
    if max_w and max_h:
        pix = pix.scaled(max_w, max_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pix


class LiveAlertDialog(QDialog):
    def __init__(self, payload, on_play_video, parent=None):
        super().__init__(parent)
        self.payload = payload
        self.on_play_video = on_play_video
        cam_id = payload.get(CAMERA_ID)
        frame_id = payload.get(STARTING_FRAME_ID)
        city = payload.get(CITY, "Unknown")
        district = payload.get(DISTRICT, "Unknown")
        crash_time = payload.get(CRASH_TIME, "")
        dims = payload.get(CRASH_DIMENTIONS) or []
        photo_path = payload.get(ALERT_PHOTO_PATH)

        self.setWindowTitle(f"VigilRoad LIVE ALERT — Cam #{cam_id} (Frame #{frame_id})")
        self.setWindowIcon(QIcon(os.path.join("UI", "icon.png")))
        self.setMinimumWidth(560)
        self.setStyleSheet("background-color: #0f172a; color: #f8fafc;")

        layout = QVBoxLayout(self)

        banner = QLabel(f"CRASH DETECTED  |  CAM #{cam_id}  |  LIVE FRAME #{frame_id}")
        banner.setAlignment(Qt.AlignCenter)
        banner.setStyleSheet(
            "background-color: #dc2626; color: #ffffff; font-weight: bold; "
            "font-size: 14px; padding: 8px; border-radius: 6px;"
        )
        layout.addWidget(banner)

        photo_label = QLabel()
        photo_label.setAlignment(Qt.AlignCenter)
        photo_label.setStyleSheet("border: 2px solid #ef4444; background-color: #020617; padding: 4px;")
        photo_label.setPixmap(bgr_to_pixmap(payload.get(CRASH_PIC), 520, 420))
        layout.addWidget(photo_label)

        box_txt = str(dims) if dims else "Annotated on frame"
        meta = QLabel(
            f"<b>Location:</b> {city}, {district}<br>"
            f"<b>Live Frame #:</b> {frame_id} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Camera ID:</b> {cam_id}<br>"
            f"<b>Crash Box [x1, y1, x2, y2]:</b> {box_txt}<br>"
            f"<b>Timestamp (UTC):</b> {crash_time}<br>"
            f"<b>Saved Photo:</b> {photo_path or 'In-memory alert'}"
        )
        meta.setWordWrap(True)
        meta.setStyleSheet("background-color: #1e293b; padding: 10px; border-radius: 6px; font-size: 12px;")
        layout.addWidget(meta)

        btns = QHBoxLayout()
        play_btn = QPushButton("Play Annotated Crash Clip")
        play_btn.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold; padding: 8px 14px; border-radius: 5px;")
        play_btn.clicked.connect(lambda: self.on_play_video(int(cam_id), int(frame_id)))
        btns.addWidget(play_btn)

        if photo_path and os.path.exists(photo_path):
            open_btn = QPushButton("Open Photo File")
            open_btn.setStyleSheet("background-color: #334155; color: white; padding: 8px 14px; border-radius: 5px;")
            open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(photo_path)))
            btns.addWidget(open_btn)

        close_btn = QPushButton("Dismiss")
        close_btn.setStyleSheet("background-color: #475569; color: white; padding: 8px 14px; border-radius: 5px;")
        close_btn.clicked.connect(self.close)
        btns.addWidget(close_btn)
        layout.addLayout(btns)


class WorkerThread(QObject):
    receive = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.running = True
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.REP)
        self.socket.setsockopt(zmq.RCVTIMEO, 500)
        self.socket.bind("tcp://" + GUIIP + ":" + str(GUIPORT))

    @pyqtSlot()
    def run(self):
        while self.running:
            try:
                message = self.socket.recv_pyobj()
                self.socket.send_pyobj("")
                self.receive.emit(message)
            except zmq.Again:
                continue
            except Exception as exc:
                print(f"GUI WorkerThread error: {exc}")
        self.socket.close()


class SearchForm(QWidget):
    def __init__(self, port=GUIPORT, ip=GUIIP):
        super().__init__()

        self.encoder = JsonEncoder()
        self.records_by_row = []
        self.selected_record = None
        self.alert_dialogs = []

        self.setWindowIcon(QIcon(os.path.join("UI", "icon.png")))
        self.setWindowTitle("VigilRoad - Control Center")
        self.resize(1160, 760)
        self.setStyleSheet(
            "QWidget { background-color: #f1f5f9; color: #0f172a; font-family: 'Segoe UI', Arial; }"
            "QGroupBox { font-weight: bold; border: 1px solid #cbd5e1; border-radius: 6px; margin-top: 8px; padding-top: 10px; background: #ffffff; }"
            "QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }"
            "QPushButton { background-color: #0284c7; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 6px 12px; }"
            "QPushButton:hover { background-color: #0369a1; }"
            "QLineEdit, QDateEdit, QTimeEdit { background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 4px; padding: 4px; }"
        )

        self.worker = WorkerThread()
        self.workerThread = QThread()
        self.workerThread.started.connect(self.worker.run)
        self.worker.receive.connect(self.decode)
        self.worker.moveToThread(self.workerThread)
        self.workerThread.start()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header + Search filters
        header_box = QFrame()
        header_box.setStyleSheet("background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px;")
        header_layout = QHBoxLayout(header_box)

        logo_lbl = QLabel()
        logo_pix = QPixmap(os.path.join("UI", "logo.png"))
        if not logo_pix.isNull():
            logo_lbl.setPixmap(logo_pix.scaled(210, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        header_layout.addWidget(logo_lbl)

        filter_grid = QGridLayout()
        filter_grid.addWidget(QLabel("<b>Date From</b>"), 0, 0)
        self.startDate = QDateEdit()
        self.startDate.setDisplayFormat("dd/MM/yyyy")
        self.startDate.setCalendarPopup(True)
        self.startDate.setDate(QDate.fromString("01/01/2015", "dd/MM/yyyy"))
        filter_grid.addWidget(self.startDate, 0, 1)

        filter_grid.addWidget(QLabel("<b>Date To</b>"), 1, 0)
        self.endDate = QDateEdit()
        self.endDate.setDisplayFormat("dd/MM/yyyy")
        self.endDate.setCalendarPopup(True)
        self.endDate.setDate(QDate.currentDate())
        filter_grid.addWidget(self.endDate, 1, 1)

        filter_grid.addWidget(QLabel("<b>Time From</b>"), 0, 2)
        self.startTime = QTimeEdit()
        self.startTime.setDisplayFormat("hh:mm")
        self.startTime.setTime(QTime(0, 0))
        filter_grid.addWidget(self.startTime, 0, 3)

        filter_grid.addWidget(QLabel("<b>Time To</b>"), 1, 2)
        self.endTime = QTimeEdit()
        self.endTime.setDisplayFormat("hh:mm")
        self.endTime.setTime(QTime(23, 59))
        filter_grid.addWidget(self.endTime, 1, 3)

        filter_grid.addWidget(QLabel("<b>City</b>"), 0, 4)
        self.city = QLineEdit()
        self.city.setPlaceholderText("e.g. Cairo, Shibin El Kom")
        filter_grid.addWidget(self.city, 0, 5)

        filter_grid.addWidget(QLabel("<b>District</b>"), 1, 4)
        self.loc = QLineEdit()
        self.loc.setPlaceholderText("e.g. District 1")
        filter_grid.addWidget(self.loc, 1, 5)

        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self.searchClicked)
        filter_grid.addWidget(search_btn, 0, 6)

        recent_btn = QPushButton("Recent")
        recent_btn.setStyleSheet("background-color: #334155; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 6px 12px;")
        recent_btn.clicked.connect(self.recentlyClicked)
        filter_grid.addWidget(recent_btn, 1, 6)

        header_layout.addLayout(filter_grid, stretch=1)
        root.addWidget(header_box)

        # Main split body
        body = QHBoxLayout()
        body.setSpacing(12)

        # Left: Crash records feed
        list_group = QGroupBox("Crash Records & Live Alert Feed (Click to inspect photo, double-click to play video)")
        list_layout = QVBoxLayout(list_group)
        self.results = QListWidget()
        self.results.setStyleSheet("background-color: #e2e8f0; border: 1px solid #cbd5e1; border-radius: 6px;")
        self.results.itemClicked.connect(self.onItemSelected)
        self.results.itemDoubleClicked.connect(self.listwidgetClicked)
        list_layout.addWidget(self.results)
        body.addWidget(list_group, stretch=5)

        # Right: Live Alert Photo & Location Inspector
        inspector = QGroupBox("Live Crash Photo & Location Inspector")
        insp_layout = QVBoxLayout(inspector)

        self.alert_banner = QLabel("Waiting for live crash alerts or select a record...")
        self.alert_banner.setAlignment(Qt.AlignCenter)
        self.alert_banner.setStyleSheet(
            "background-color: #1e293b; color: #e2e8f0; font-weight: bold; padding: 8px; border-radius: 6px;"
        )
        insp_layout.addWidget(self.alert_banner)

        self.preview_photo = QLabel("No photo selected")
        self.preview_photo.setAlignment(Qt.AlignCenter)
        self.preview_photo.setMinimumSize(460, 360)
        self.preview_photo.setStyleSheet("background-color: #0f172a; color: #94a3b8; border-radius: 6px;")
        insp_layout.addWidget(self.preview_photo, stretch=1)

        self.meta_label = QLabel("Select any crash row or wait for a live detection.")
        self.meta_label.setWordWrap(True)
        self.meta_label.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px; font-size: 12px;"
        )
        insp_layout.addWidget(self.meta_label)

        action_row = QHBoxLayout()
        self.auto_popup_chk = QCheckBox("Auto-popup alert photo on crash")
        self.auto_popup_chk.setChecked(True)
        action_row.addWidget(self.auto_popup_chk)
        action_row.addStretch()

        self.play_btn = QPushButton("Play Crash Clip")
        self.play_btn.clicked.connect(self.playSelectedVideo)
        action_row.addWidget(self.play_btn)

        self.open_photo_btn = QPushButton("Open Photo File")
        self.open_photo_btn.setStyleSheet("background-color: #475569; color: #ffffff; font-weight: bold; border-radius: 5px; padding: 6px 12px;")
        self.open_photo_btn.clicked.connect(self.openSelectedPhoto)
        action_row.addWidget(self.open_photo_btn)

        insp_layout.addLayout(action_row)
        body.addWidget(inspector, stretch=5)

        root.addLayout(body, stretch=1)

        self.recentlyClicked()

    def closeEvent(self, event):
        self.worker.running = False
        self.workerThread.quit()
        self.workerThread.wait(1500)
        super().closeEvent(event)

    def _play_siren(self):
        try:
            if not mixer.get_init():
                mixer.init()
            mixer.music.load(os.path.join("UI", "siren.mp3"))
            mixer.music.play()
        except Exception as exc:
            print(f"Audio alert skipped: {exc}")

    def _update_inspector(self, item_data, is_live=False):
        self.selected_record = item_data
        cam_id = item_data.get(CAMERA_ID)
        frame_id = item_data.get(STARTING_FRAME_ID)
        city = item_data.get(CITY, "Unknown")
        district = item_data.get(DISTRICT, "Unknown")
        crash_time = item_data.get(CRASH_TIME, "")
        dims = item_data.get(CRASH_DIMENTIONS) or []
        photo_path = item_data.get(ALERT_PHOTO_PATH)

        if is_live:
            self.alert_banner.setText(f"LIVE CRASH ALERT — CAM #{cam_id} | FRAME #{frame_id}")
            self.alert_banner.setStyleSheet(
                "background-color: #dc2626; color: #ffffff; font-weight: bold; padding: 8px; border-radius: 6px;"
            )
        else:
            self.alert_banner.setText(f"Record Preview — Cam #{cam_id} | Frame #{frame_id}")
            self.alert_banner.setStyleSheet(
                "background-color: #0f172a; color: #38bdf8; font-weight: bold; padding: 8px; border-radius: 6px;"
            )

        self.preview_photo.setPixmap(bgr_to_pixmap(item_data.get(CRASH_PIC), 500, 390))
        box_txt = str(dims) if dims else "See frame annotation / video"
        self.meta_label.setText(
            f"<b>Camera ID:</b> {cam_id} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Live Frame #:</b> {frame_id}<br>"
            f"<b>Location:</b> {city}, {district}<br>"
            f"<b>Crash Box [x1, y1, x2, y2]:</b> {box_txt}<br>"
            f"<b>Timestamp (UTC):</b> {crash_time}<br>"
            f"<b>Saved Alert Photo:</b> {photo_path or 'Placeholder (no saved clip for historical row)'}"
        )

    def onItemSelected(self, item):
        row = self.results.row(item)
        if 0 <= row < len(self.records_by_row):
            self._update_inspector(self.records_by_row[row], is_live=False)

    def playSelectedVideo(self):
        if not self.selected_record:
            return
        self.encoder.requestVideo(
            camera_id=int(self.selected_record[CAMERA_ID]),
            starting_frame_id=int(self.selected_record[STARTING_FRAME_ID]),
        )

    def openSelectedPhoto(self):
        if not self.selected_record:
            return
        photo_path = self.selected_record.get(ALERT_PHOTO_PATH)
        if photo_path and os.path.exists(photo_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(photo_path))
        else:
            QMessageBox.information(
                self,
                "No Saved Alert Photo",
                "No annotated alert photo file exists on disk for this record yet.",
            )

    def listwidgetClicked(self, item):
        row = self.results.row(item)
        if 0 <= row < len(self.records_by_row):
            rec = self.records_by_row[row]
            self.encoder.requestVideo(camera_id=int(rec[CAMERA_ID]), starting_frame_id=int(rec[STARTING_FRAME_ID]))

    def searchClicked(self):
        city = self.city.text().strip() or None
        district = self.loc.text().strip() or None
        self.encoder.requestData(
            self.startDate.text(),
            self.endDate.text(),
            self.startTime.text(),
            self.endTime.text(),
            city,
            district,
        )

    def recentlyClicked(self):
        self.encoder.getRecentCrashes()

    def appendToList(self, item_data, is_history=True):
        ID = item_data.get(CAMERA_ID, 0)
        Image = item_data.get(CRASH_PIC)
        Date = item_data.get(CRASH_TIME, "")
        City = item_data.get(CITY, "Unknown")
        Location = item_data.get(DISTRICT, "Unknown")
        startFrame = item_data.get(STARTING_FRAME_ID, 0)

        itemN = QListWidgetItem()
        widget = QWidget()
        widget.setStyleSheet("background-color: transparent;")

        widgetText = QLabel()
        widgetText.setPixmap(bgr_to_pixmap(Image, 115, 86))

        info = QLabel()
        font = QFont("Segoe UI", 9)
        font.setBold(True)
        info.setFont(font)
        prefix = "[LIVE ALERT] " if not is_history else ""
        info.setText(
            f"{prefix}Cam #{ID} | Frame #{startFrame}\n"
            f"{City}, {Location}\n"
            f"{Date}"
        )

        widgetLayout = QHBoxLayout()
        widgetLayout.setContentsMargins(6, 4, 6, 4)
        widgetLayout.addWidget(widgetText)
        widgetLayout.addSpacing(8)
        widgetLayout.addWidget(info)
        widgetLayout.addStretch()
        widgetLayout.setSizeConstraint(QLayout.SetFixedSize)
        widget.setLayout(widgetLayout)

        itemN.setSizeHint(widget.sizeHint())
        if is_history:
            self.records_by_row.append(item_data)
            self.results.addItem(itemN)
            self.results.setItemWidget(itemN, widget)
        else:
            self._play_siren()
            itemN.setBackground(QColor("#86efac"))
            self.records_by_row.insert(0, item_data)
            self.results.insertItem(0, itemN)
            self.results.setItemWidget(itemN, widget)
            self.results.setCurrentRow(0)
            self._update_inspector(item_data, is_live=True)
            if self.auto_popup_chk.isChecked():
                dlg = LiveAlertDialog(
                    item_data,
                    lambda cid, fid: self.encoder.requestVideo(camera_id=cid, starting_frame_id=fid),
                    parent=self,
                )
                dlg.show()
                dlg.raise_()
                self.alert_dialogs.append(dlg)

    def playVideo(self, video):
        if not video:
            QMessageBox.information(
                self,
                "Clip Not Available",
                "No saved crash video clip (.avi) exists on disk for this record.\n"
                "Pre-populated 2021 sample rows only store metadata until you process a video live.",
            )
            return
        for frame in video:
            cv2.imshow("VigilRoad - Crash Clip Playback (press q to close)", frame)
            if cv2.waitKey(31) & 0xFF == ord("q"):
                break
        cv2.destroyAllWindows()

    def decode(self, msg):
        func = msg[FUNCTION]

        if func == REP_QUERY:
            self.results.clear()
            self.records_by_row = []
            items = msg[LIST_OF_CRASHES]
            for item in items:
                self.appendToList(item, is_history=True)
            if self.records_by_row:
                self.results.setCurrentRow(0)
                self._update_inspector(self.records_by_row[0], is_live=False)
            return

        if func == NOTIFICATION:
            self.appendToList(msg, is_history=False)
            return

        if func == REP_VIDEO:
            self.playVideo(msg[FRAMES])
            return


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    form = SearchForm()
    form.show()
    sys.exit(app.exec_())

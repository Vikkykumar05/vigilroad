import os
import sys
import cv2
import numpy as np
import zmq
from numpy import ndarray
from pygame import mixer
from PyQt5.QtCore import QDate, Qt, QThread, QTimer, QUrl, QObject, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QColor, QDesktopServices, QIcon, QImage, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from System.Alerts.EmailNotifier import CITY_DISTRICTS, DEFAULT_CITIES, EmailNotifier, parse_recipient_list
from System.Controller.JsonEncoder import JsonEncoder
from System.Data.CONSTANTS import *
from System.UITheme import APP_STYLE, FONT_DISPLAY, FONT_MONO, init_qt_application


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


def render_telemetry_frame(jpg_bytes, boxes, crash_dims, show_boxes=True):
    """Decode JPEG telemetry frame and overlay tracked vehicle boxes & crash alert box."""
    if not jpg_bytes:
        return None
    arr = np.frombuffer(jpg_bytes, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        return None

    if show_boxes and boxes:
        for item in boxes:
            try:
                tid, xmin, ymin, xmax, ymax = int(item[0]), int(item[1]), int(item[2]), int(item[3]), int(item[4])
                speed = item[5] if len(item) > 5 else None
                cv2.rectangle(frame, (xmin, ymin), (xmax, ymax), (56, 189, 248), 2)
                tag = f"V{tid}" if speed is None else f"V{tid} {speed:.0f}"
                cv2.rectangle(frame, (xmin, max(0, ymin - 18)), (min(frame.shape[1], xmin + 84), ymin), (2, 132, 199), -1)
                cv2.putText(frame, tag, (xmin + 4, max(13, ymin - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (255, 255, 255), 1, cv2.LINE_AA)
            except Exception:
                continue

    if crash_dims and len(crash_dims) == 4:
        xmin, ymin, xmax, ymax = [int(v) for v in crash_dims]
        cv2.rectangle(frame, (xmin, ymin), (xmax, ymax), (0, 0, 255), 3)
        cv2.rectangle(frame, (xmin, max(0, ymin - 24)), (min(frame.shape[1], xmin + 145), ymin), (220, 38, 38), -1)
        cv2.putText(frame, "CRASH ALERT", (xmin + 6, max(16, ymin - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2, cv2.LINE_AA)

    return frame


def make_stat_pill(title, initial_value="0", accent="#f59e0b", clickable=False):
    card = QFrame()
    card.setObjectName("StatPill")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 8, 14, 8)
    lay.setSpacing(2)
    lbl_t = QLabel(title)
    lbl_t.setStyleSheet("color: #d1d5db; font-size: 12px; font-weight: 600;")
    if clickable:
        lbl_v = QPushButton(initial_value)
        lbl_v.setCursor(Qt.PointingHandCursor)
        lbl_v.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {accent}; font-family: {FONT_DISPLAY}; "
            "font-size: 21px; font-weight: 700; text-align: left; padding: 0; min-height: 0; }}"
            "QPushButton:hover { text-decoration: underline; }"
        )
    else:
        lbl_v = QLabel(initial_value)
        lbl_v.setStyleSheet(f"color: {accent}; font-family: {FONT_DISPLAY}; font-size: 21px; font-weight: 700;")
    lay.addWidget(lbl_t)
    lay.addWidget(lbl_v)
    return card, lbl_v


def make_metric_tile(label, value="-", mono=False):
    tile = QFrame()
    tile.setObjectName("StatPill")
    lay = QVBoxLayout(tile)
    lay.setContentsMargins(10, 8, 10, 8)
    lay.setSpacing(3)
    t = QLabel(label)
    t.setStyleSheet("color: #d1d5db; font-size: 12px; font-weight: 600;")
    v = QLabel(value)
    v.setWordWrap(True)
    fam = f"font-family: {FONT_MONO}; font-size: 13px;" if mono else "font-size: 14px;"
    v.setStyleSheet(f"color: #f9fafb; {fam} font-weight: 600;")
    lay.addWidget(t)
    lay.addWidget(v)
    return tile, v


class LiveAlertDialog(QDialog):
    def __init__(self, payload, on_play_video, parent=None):
        super().__init__(parent)
        cam_id = payload.get(CAMERA_ID)
        frame_id = payload.get(STARTING_FRAME_ID)
        city = payload.get(CITY, "Unknown")
        district = payload.get(DISTRICT, "Unknown")
        crash_time = payload.get(CRASH_TIME, "")
        dims = payload.get(CRASH_DIMENTIONS) or []
        photo_path = payload.get(ALERT_PHOTO_PATH)
        email_status = payload.get(EMAIL_STATUS) or "Email trigger OFF"

        self.setWindowTitle(f"VigilRoad Live Alert — Cam #{cam_id}")
        self.setWindowIcon(QIcon(os.path.join("UI", "icon.png")))
        self.setMinimumWidth(600)
        self.setStyleSheet(APP_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        banner = QLabel(f"Crash Detected  ·  Cam #{cam_id}  ·  {city}, {district}")
        banner.setAlignment(Qt.AlignCenter)
        banner.setStyleSheet(
            "background-color: #dc2626; color: #ffffff; font-weight: 700; "
            "font-size: 16px; padding: 11px; border-radius: 8px;"
        )
        layout.addWidget(banner)

        photo_label = QLabel()
        photo_label.setAlignment(Qt.AlignCenter)
        photo_label.setStyleSheet("border: 2px solid #ef4444; background-color: #020617; border-radius: 8px; padding: 6px;")
        photo_label.setPixmap(bgr_to_pixmap(payload.get(CRASH_PIC), 540, 380))
        layout.addWidget(photo_label)

        tiles = QGridLayout()
        tiles.setSpacing(8)
        for idx, (k, val) in enumerate([
            ("City / District", f"{city}, {district}"),
            ("Camera / Frame", f"Cam #{cam_id} · Frame #{frame_id}"),
            ("UTC Timestamp", str(crash_time)),
            ("Email Alert", str(email_status)),
        ]):
            t, _ = make_metric_tile(k, val)
            tiles.addWidget(t, idx // 2, idx % 2)
        if dims:
            box_tile, _ = make_metric_tile("Crash Bounding Box", str(dims))
            tiles.addWidget(box_tile, 2, 0, 1, 2)
        layout.addLayout(tiles)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        play_btn = QPushButton("Play Clip")
        play_btn.clicked.connect(lambda: (on_play_video(int(cam_id), int(frame_id)), self.close()))
        btns.addWidget(play_btn)

        if photo_path and os.path.exists(photo_path):
            open_btn = QPushButton("Open Photo")
            open_btn.setObjectName("SecondaryBtn")
            open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(photo_path)))
            btns.addWidget(open_btn)

        close_btn = QPushButton("Dismiss")
        close_btn.setObjectName("SecondaryBtn")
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
        self.socket.setsockopt(zmq.LINGER, 0)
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
        self.socket.close(linger=0)
        self.context.term()


class EmailAlertsTab(QWidget):
    configSaved = pyqtSignal()

    def __init__(self, notifier: EmailNotifier, get_active_zone_cb, parent=None):
        super().__init__(parent)
        self.notifier = notifier
        self.get_active_zone_cb = get_active_zone_cb
        self.zone_routes = {}

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 10, 0, 0)
        root.setSpacing(14)

        # Left Card: SMTP & Trigger Settings
        left_card = QFrame()
        left_card.setObjectName("Card")
        left_lay = QVBoxLayout(left_card)
        left_lay.setContentsMargins(18, 16, 18, 16)
        left_lay.setSpacing(12)

        hdr = QLabel("Crash Email Trigger Settings")
        hdr.setObjectName("SectionTitle")
        left_lay.addWidget(hdr)

        self.enabled_chk = QCheckBox("Automatically send email alert when a crash is detected")
        self.enabled_chk.setStyleSheet("font-size: 14px; font-weight: 600; color: #fbbf24;")
        left_lay.addWidget(self.enabled_chk)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        host_row = QHBoxLayout()
        host_row.setSpacing(8)
        self.smtp_host = QLineEdit()
        self.smtp_host.setPlaceholderText("smtp.gmail.com")
        self.smtp_port = QSpinBox()
        self.smtp_port.setRange(1, 65535)
        self.smtp_port.setValue(587)
        self.smtp_port.setMinimumWidth(85)
        self.security_combo = QComboBox()
        self.security_combo.addItems(["STARTTLS (587)", "SSL (465)", "Plain (25)"])
        self.security_combo.currentIndexChanged.connect(self._on_security_changed)
        host_row.addWidget(self.smtp_host, stretch=3)
        host_row.addWidget(self.smtp_port, stretch=1)
        host_row.addWidget(self.security_combo, stretch=2)
        form.addRow("SMTP Server:", host_row)

        self.username = QLineEdit()
        self.username.setPlaceholderText("alerts@example.com")
        form.addRow("Username:", self.username)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(8)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("SMTP password or App Password")
        self.show_pw_btn = QPushButton("Show")
        self.show_pw_btn.setObjectName("SecondaryBtn")
        self.show_pw_btn.setFixedWidth(78)
        self.show_pw_btn.clicked.connect(self._toggle_pw)
        pw_row.addWidget(self.password, stretch=1)
        pw_row.addWidget(self.show_pw_btn)
        form.addRow("Password:", pw_row)

        self.from_email = QLineEdit()
        self.from_email.setPlaceholderText("Optional sender email (defaults to Username)")
        form.addRow("From Address:", self.from_email)

        self.default_recipients = QLineEdit()
        self.default_recipients.setPlaceholderText("ops@example.com, safety@example.com")
        form.addRow("Global Recipients:", self.default_recipients)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(12)
        self.cooldown_spin = QSpinBox()
        self.cooldown_spin.setRange(0, 3600)
        self.cooldown_spin.setSuffix(" sec")
        self.cooldown_spin.setMinimumWidth(110)
        self.attach_photo_chk = QCheckBox("Attach crash snapshot (.jpg)")
        self.attach_photo_chk.setChecked(True)
        opts_row.addWidget(self.cooldown_spin)
        opts_row.addWidget(self.attach_photo_chk)
        opts_row.addStretch()
        form.addRow("Per-Cam Cooldown:", opts_row)

        left_lay.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.save_btn = QPushButton("Save Settings")
        self.save_btn.setObjectName("SuccessBtn")
        self.save_btn.clicked.connect(self.save_settings)
        self.test_btn = QPushButton("Send Test Email")
        self.test_btn.clicked.connect(self.send_test_email)
        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.test_btn)
        left_lay.addLayout(btn_row)

        self.status_lbl = QLabel("Configure SMTP credentials and recipients, then click Save Settings.")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet(
            "background: #15171c; border: 1px solid #2e3440; border-radius: 7px; "
            "padding: 10px 12px; color: #e5e7eb; font-size: 13px;"
        )
        left_lay.addWidget(self.status_lbl)
        left_lay.addStretch()

        root.addWidget(left_card, stretch=5)

        # Right Card: City/District Routing + Dispatch Log
        right_card = QFrame()
        right_card.setObjectName("Card")
        right_lay = QVBoxLayout(right_card)
        right_lay.setContentsMargins(18, 16, 18, 16)
        right_lay.setSpacing(12)

        route_hdr = QLabel("City & District Dispatch Routing")
        route_hdr.setObjectName("SectionTitle")
        right_lay.addWidget(route_hdr)

        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.route_zone_combo = QComboBox()
        self.route_zone_combo.setEditable(True)
        self.route_zone_combo.addItems(DEFAULT_CITIES)
        self.route_zone_combo.lineEdit().setPlaceholderText("City or City / District")
        self.route_recips_edit = QLineEdit()
        self.route_recips_edit.setPlaceholderText("zone-dispatch@example.com")
        add_btn = QPushButton("Add Route")
        add_btn.clicked.connect(self.add_zone_route)
        add_row.addWidget(self.route_zone_combo, stretch=2)
        add_row.addWidget(self.route_recips_edit, stretch=3)
        add_row.addWidget(add_btn)
        right_lay.addLayout(add_row)

        self.routes_table = QTableWidget(0, 3)
        self.routes_table.setHorizontalHeaderLabels(["City / Zone", "Recipients", ""])
        self.routes_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.routes_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.routes_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.routes_table.setColumnWidth(2, 92)
        self.routes_table.verticalHeader().setVisible(False)
        self.routes_table.verticalHeader().setDefaultSectionSize(50)
        self.routes_table.setMinimumHeight(175)
        right_lay.addWidget(self.routes_table)

        log_hdr_row = QHBoxLayout()
        log_hdr = QLabel("Recent Email Dispatches")
        log_hdr.setObjectName("SectionTitle")
        refresh_log_btn = QPushButton("Refresh")
        refresh_log_btn.setObjectName("SecondaryBtn")
        refresh_log_btn.clicked.connect(self.refresh_log)
        log_hdr_row.addWidget(log_hdr)
        log_hdr_row.addStretch()
        log_hdr_row.addWidget(refresh_log_btn)
        right_lay.addLayout(log_hdr_row)

        self.log_table = QTableWidget(0, 4)
        self.log_table.setHorizontalHeaderLabels(["UTC Time", "Zone", "Status", "Detail"])
        self.log_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.log_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.log_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.log_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.verticalHeader().setDefaultSectionSize(40)
        right_lay.addWidget(self.log_table, stretch=1)

        root.addWidget(right_card, stretch=6)

        self.load_from_disk()
        self.refresh_log()

    def _on_security_changed(self, idx):
        if idx == 0 and self.smtp_port.value() in (25, 465):
            self.smtp_port.setValue(587)
        elif idx == 1 and self.smtp_port.value() in (25, 587):
            self.smtp_port.setValue(465)
        elif idx == 2 and self.smtp_port.value() in (465, 587):
            self.smtp_port.setValue(25)

    def _toggle_pw(self):
        if self.password.echoMode() == QLineEdit.Password:
            self.password.setEchoMode(QLineEdit.Normal)
            self.show_pw_btn.setText("Hide")
        else:
            self.password.setEchoMode(QLineEdit.Password)
            self.show_pw_btn.setText("Show")

    def prefill_zone(self, city, district=None):
        zone = f"{city} / {district}" if district and district != "All Districts" else city
        if zone and zone != "All Cities":
            self.route_zone_combo.setCurrentText(zone)
            self.route_recips_edit.setFocus()

    def load_from_disk(self):
        cfg = self.notifier.load_config()
        self.enabled_chk.setChecked(bool(cfg.get("enabled")))
        self.smtp_host.setText(cfg.get("smtp_host", ""))
        self.smtp_port.setValue(int(cfg.get("smtp_port", 587)))
        if cfg.get("use_ssl"):
            self.security_combo.setCurrentIndex(1)
        elif cfg.get("use_tls", True):
            self.security_combo.setCurrentIndex(0)
        else:
            self.security_combo.setCurrentIndex(2)
        self.username.setText(cfg.get("username", ""))
        self.password.setText(cfg.get("password", ""))
        self.from_email.setText(cfg.get("from_email", ""))
        self.default_recipients.setText(", ".join(cfg.get("default_recipients") or []))
        self.cooldown_spin.setValue(int(cfg.get("cooldown_seconds", 30)))
        self.attach_photo_chk.setChecked(bool(cfg.get("attach_photo", True)))
        self.zone_routes = dict(cfg.get("zone_routes") or {})
        self._render_routes_table()

    def _render_routes_table(self):
        self.routes_table.setRowCount(0)
        for row_idx, (zone, recips) in enumerate(sorted(self.zone_routes.items())):
            self.routes_table.insertRow(row_idx)
            self.routes_table.setItem(row_idx, 0, QTableWidgetItem(zone))
            self.routes_table.setItem(row_idx, 1, QTableWidgetItem(", ".join(recips)))
            rm_btn = QPushButton("Remove")
            rm_btn.setObjectName("DangerBtn")
            rm_btn.setStyleSheet("padding: 4px 10px; min-height: 18px;")
            rm_btn.clicked.connect(lambda _, z=zone: self._remove_zone_route(z))
            self.routes_table.setCellWidget(row_idx, 2, rm_btn)

    def add_zone_route(self):
        zone = self.route_zone_combo.currentText().strip()
        recips = parse_recipient_list(self.route_recips_edit.text())
        if not zone or not recips:
            QMessageBox.warning(self, "Invalid Route", "Enter both a City/Zone name and at least one email address.")
            return
        self.zone_routes[zone] = recips
        self.route_recips_edit.clear()
        self._render_routes_table()
        self.save_settings()

    def _remove_zone_route(self, zone):
        self.zone_routes.pop(zone, None)
        self._render_routes_table()
        self.save_settings()

    def _collect_config(self):
        sec_idx = self.security_combo.currentIndex()
        return {
            "enabled": self.enabled_chk.isChecked(),
            "smtp_host": self.smtp_host.text().strip(),
            "smtp_port": int(self.smtp_port.value()),
            "use_tls": sec_idx == 0,
            "use_ssl": sec_idx == 1,
            "username": self.username.text().strip(),
            "password": self.password.text(),
            "from_email": self.from_email.text().strip(),
            "default_recipients": parse_recipient_list(self.default_recipients.text()),
            "zone_routes": dict(self.zone_routes),
            "cooldown_seconds": int(self.cooldown_spin.value()),
            "attach_photo": self.attach_photo_chk.isChecked(),
        }

    def save_settings(self):
        cfg = self.notifier.save_config(self._collect_config())
        state = "ACTIVE" if cfg.get("enabled") else "DISABLED"
        self.status_lbl.setText(f"Saved. Email trigger is {state} ({len(cfg.get('zone_routes', {}))} zone route(s)).")
        self.status_lbl.setStyleSheet(
            "background: #0f172a; border: 1px solid #16a34a; border-radius: 7px; "
            "padding: 10px 12px; color: #86efac; font-size: 13px; font-weight: 600;"
        )
        self.configSaved.emit()

    def send_test_email(self):
        self.save_settings()
        city, district = self.get_active_zone_cb()
        city = city or "Cairo"
        district = district or "District 1"
        sample_photo = os.path.join("saved_crash_photos", "(1528)_181.jpg")
        res = self.notifier.send_crash_alert(
            camera_id=1528,
            frame_id=1,
            city=city,
            district=district,
            crash_time="TEST-UTC",
            crash_dimensions=[120, 90, 260, 210],
            photo_path=sample_photo if os.path.exists(sample_photo) else None,
            force=True,
            is_test=True,
        )
        self.refresh_log()
        status = res.get("status")
        detail = res.get("detail", "")
        if status == "sent":
            self.status_lbl.setText(f"Test email sent to {', '.join(res.get('recipients', []))} ({detail}).")
            self.status_lbl.setStyleSheet(
                "background: #0f172a; border: 1px solid #16a34a; border-radius: 7px; "
                "padding: 10px 12px; color: #86efac; font-size: 13px; font-weight: 600;"
            )
        else:
            self.status_lbl.setText(f"Test email {status}: {detail}")
            self.status_lbl.setStyleSheet(
                "background: #0f172a; border: 1px solid #dc2626; border-radius: 7px; "
                "padding: 10px 12px; color: #fca5a5; font-size: 13px; font-weight: 600;"
            )

    def refresh_log(self):
        logs = self.notifier.load_dispatch_log(limit=30)
        self.log_table.setRowCount(0)
        for row_idx, item in enumerate(logs):
            self.log_table.insertRow(row_idx)
            self.log_table.setItem(row_idx, 0, QTableWidgetItem(str(item.get("time", ""))))
            self.log_table.setItem(row_idx, 1, QTableWidgetItem(str(item.get("zone", ""))))
            status = str(item.get("status", ""))
            st_item = QTableWidgetItem(status.upper())
            if status == "sent":
                st_item.setForeground(QColor("#4ade80"))
            elif status == "failed":
                st_item.setForeground(QColor("#f87171"))
            else:
                st_item.setForeground(QColor("#fbbf24"))
            self.log_table.setItem(row_idx, 2, st_item)
            self.log_table.setItem(row_idx, 3, QTableWidgetItem(str(item.get("detail", ""))))


class ZoneAnalyticsTab(QWidget):
    filterZoneRequested = pyqtSignal(str, str)
    configureRouteRequested = pyqtSignal(str, str)

    def __init__(self, notifier: EmailNotifier, parent=None):
        super().__init__(parent)
        self.notifier = notifier
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 10, 0, 0)
        root.setSpacing(12)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        self.total_zones_card, self.total_zones_val = make_stat_pill("Monitored Zones", "0", "#f59e0b")
        self.top_hotspot_card, self.top_hotspot_val = make_stat_pill("Top Hotspot", "-", "#fbbf24")
        self.total_hits_card, self.total_hits_val = make_stat_pill("Recorded Crashes", "0", "#f87171")
        top_row.addWidget(self.total_zones_card, stretch=1)
        top_row.addWidget(self.top_hotspot_card, stretch=2)
        top_row.addWidget(self.total_hits_card, stretch=1)
        root.addLayout(top_row)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(14, 14, 14, 14)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["City", "District", "Crashes", "Share", "Email Dispatch Route", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 175)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(54)
        c_lay.addWidget(self.table)
        root.addWidget(card, stretch=1)

    def update_stats(self, stats_list):
        self.table.setRowCount(0)
        total = sum(int(row[2]) for row in stats_list) if stats_list else 0
        self.total_zones_val.setText(str(len(stats_list)))
        self.total_hits_val.setText(str(total))
        if stats_list:
            top = stats_list[0]
            self.top_hotspot_val.setText(f"{top[0]}, {top[1]} ({top[2]})")
        else:
            self.top_hotspot_val.setText("-")

        cfg = self.notifier.load_config()
        max_cnt = max((int(r[2]) for r in stats_list), default=1)
        for idx, (city, district, cnt, _last_ts) in enumerate(stats_list):
            self.table.insertRow(idx)
            self.table.setItem(idx, 0, QTableWidgetItem(str(city)))
            self.table.setItem(idx, 1, QTableWidgetItem(str(district)))
            cnt_item = QTableWidgetItem(str(cnt))
            cnt_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(idx, 2, cnt_item)

            bar = QProgressBar()
            bar.setRange(0, max(1, max_cnt))
            bar.setValue(int(cnt))
            pct = (int(cnt) * 100.0 / total) if total else 0.0
            bar.setFormat(f"{pct:.0f}%")
            self.table.setCellWidget(idx, 3, bar)

            recips, rule = self.notifier.resolve_recipients(city, district, cfg=cfg)
            route_txt = f"{', '.join(recips[:2])}{'...' if len(recips) > 2 else ''} ({rule})" if recips else "Unconfigured"
            route_item = QTableWidgetItem(route_txt)
            route_item.setForeground(QColor("#4ade80" if recips else "#cbd5e1"))
            self.table.setItem(idx, 4, route_item)

            act_w = QWidget()
            act_w.setStyleSheet("background: transparent;")
            act_l = QHBoxLayout(act_w)
            act_l.setContentsMargins(6, 6, 6, 6)
            act_l.setSpacing(8)
            filt_btn = QPushButton("View")
            filt_btn.setStyleSheet("padding: 4px 12px; min-height: 18px;")
            filt_btn.clicked.connect(lambda _, c=city, d=district: self.filterZoneRequested.emit(c, d))
            email_btn = QPushButton("Route")
            email_btn.setObjectName("SecondaryBtn")
            email_btn.setStyleSheet("padding: 4px 12px; min-height: 18px;")
            email_btn.clicked.connect(lambda _, c=city, d=district: self.configureRouteRequested.emit(c, d))
            act_l.addWidget(filt_btn)
            act_l.addWidget(email_btn)
            self.table.setCellWidget(idx, 5, act_w)


class SearchForm(QWidget):
    def __init__(self, port=GUIPORT, ip=GUIIP):
        super().__init__()
        self.encoder = JsonEncoder()
        self.notifier = EmailNotifier()
        self.records_by_row = []
        self.selected_record = None
        self.alert_dialogs = []
        self.locations_map = {}
        self.zone_stats = []
        self.live_feeds = {}
        self.active_cam_id = None
        self.clip_frames = []
        self.clip_idx = 0
        self.clip_playing = False
        self.in_clip_mode = False

        self.setWindowIcon(QIcon(os.path.join("UI", "icon.png")))
        self.setWindowTitle("VigilRoad - Control Center")
        self.resize(1320, 840)
        self.setStyleSheet(APP_STYLE)

        self.worker = WorkerThread()
        self.workerThread = QThread()
        self.workerThread.started.connect(self.worker.run)
        self.worker.receive.connect(self.decode)
        self.worker.moveToThread(self.workerThread)
        self.workerThread.start()

        self.clip_timer = QTimer(self)
        self.clip_timer.setInterval(33)
        self.clip_timer.timeout.connect(self._advance_clip_frame)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 14)
        root.setSpacing(12)

        # Header + KPI Pills
        header = QFrame()
        header.setObjectName("Card")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(16, 10, 16, 10)
        h_lay.setSpacing(14)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        icon_lbl = QLabel()
        icon_pix = QPixmap(os.path.join("UI", "icon.png"))
        if not icon_pix.isNull():
            icon_lbl.setPixmap(icon_pix.scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand_lbl = QLabel("<span style='color:#f9fafb;'>Vigil</span><span style='color:#f59e0b;'>Road</span>")
        brand_lbl.setStyleSheet(f"font-family: {FONT_DISPLAY}; font-size: 26px; font-weight: 700; letter-spacing: 0.4px;")
        brand_sub = QLabel("Traffic Operations & Crash Intelligence")
        brand_sub.setStyleSheet("font-size: 13px; font-weight: 600; color: #d1d5db;")
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_text.addWidget(brand_lbl)
        brand_text.addWidget(brand_sub)
        brand_row.addWidget(icon_lbl)
        brand_row.addLayout(brand_text)
        h_lay.addLayout(brand_row)
        h_lay.addStretch()

        self.kpi_cams_card, self.kpi_cams = make_stat_pill("Active Feeds", "0", "#f59e0b")
        self.kpi_veh_card, self.kpi_veh = make_stat_pill("Vehicles Tracked", "0", "#34d399")
        self.kpi_alerts_card, self.kpi_alerts = make_stat_pill("Crash Records", "0", "#fbbf24")
        self.kpi_email_card, self.kpi_email = make_stat_pill("Email Alerts", "OFF", "#d1d5db", clickable=True)
        self.kpi_email.clicked.connect(lambda: self.tabs.setCurrentWidget(self.email_tab))
        for c in (self.kpi_cams_card, self.kpi_veh_card, self.kpi_alerts_card, self.kpi_email_card):
            c.setMinimumWidth(145)
            h_lay.addWidget(c)

        root.addWidget(header)

        # Main Tabs
        self.tabs = QTabWidget()
        self.tabs.setElideMode(Qt.ElideNone)
        self.tabs.tabBar().setUsesScrollButtons(False)
        root.addWidget(self.tabs, stretch=1)

        # ---------------- TAB 1: LIVE MONITOR ----------------
        monitor_tab = QWidget()
        m_lay = QVBoxLayout(monitor_tab)
        m_lay.setContentsMargins(0, 8, 0, 0)
        m_lay.setSpacing(10)

        # Zone Filter & Hotspot Strip
        filter_card = QFrame()
        filter_card.setObjectName("Card")
        f_outer = QVBoxLayout(filter_card)
        f_outer.setContentsMargins(14, 10, 14, 10)
        f_outer.setSpacing(8)

        f_row = QHBoxLayout()
        f_row.setSpacing(10)

        self.city_combo = QComboBox()
        self.city_combo.setEditable(True)
        self.city_combo.setMinimumWidth(175)
        self.city_combo.currentTextChanged.connect(self._on_city_changed)
        city_lbl = QLabel("City:")
        city_lbl.setObjectName("MutedLabel")
        f_row.addWidget(city_lbl)
        f_row.addWidget(self.city_combo)

        self.district_combo = QComboBox()
        self.district_combo.setEditable(True)
        self.district_combo.setMinimumWidth(160)
        self.district_combo.currentTextChanged.connect(lambda _: self._refresh_zone_dispatch_pill())
        dist_lbl = QLabel("District:")
        dist_lbl.setObjectName("MutedLabel")
        f_row.addWidget(dist_lbl)
        f_row.addWidget(self.district_combo)

        self.startDate = QDateEdit()
        self.startDate.setDisplayFormat("dd/MM/yyyy")
        self.startDate.setCalendarPopup(True)
        self.startDate.setDate(QDate.fromString("01/01/2015", "dd/MM/yyyy"))
        self.endDate = QDateEdit()
        self.endDate.setDisplayFormat("dd/MM/yyyy")
        self.endDate.setCalendarPopup(True)
        self.endDate.setDate(QDate.currentDate().addDays(1))
        rng_lbl = QLabel("Dates:")
        rng_lbl.setObjectName("MutedLabel")
        f_row.addWidget(rng_lbl)
        f_row.addWidget(self.startDate)
        f_row.addWidget(self.endDate)

        self.search_btn = QPushButton("Apply")
        self.search_btn.clicked.connect(self.searchClicked)
        self.recent_btn = QPushButton("Reset")
        self.recent_btn.setObjectName("SecondaryBtn")
        self.recent_btn.clicked.connect(self.resetFiltersAndReload)
        f_row.addWidget(self.search_btn)
        f_row.addWidget(self.recent_btn)
        f_row.addStretch()

        self.zone_dispatch_pill = QPushButton("Email Trigger: OFF")
        self.zone_dispatch_pill.setObjectName("ChipBtn")
        self.zone_dispatch_pill.clicked.connect(self._jump_to_email_for_zone)
        f_row.addWidget(self.zone_dispatch_pill)
        f_outer.addLayout(f_row)

        self.hotspots_row = QHBoxLayout()
        self.hotspots_row.setSpacing(8)
        self.hotspots_label = QLabel("Quick Zones:")
        self.hotspots_label.setObjectName("MutedLabel")
        self.hotspots_row.addWidget(self.hotspots_label)
        self.hotspots_row.addStretch()
        f_outer.addLayout(self.hotspots_row)

        m_lay.addWidget(filter_card)

        # Main Visual Split
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(10)

        # Left Stage Card
        stage_card = QFrame()
        stage_card.setObjectName("Card")
        s_lay = QVBoxLayout(stage_card)
        s_lay.setContentsMargins(14, 12, 14, 12)
        s_lay.setSpacing(10)

        stage_top = QHBoxLayout()
        stage_top.setSpacing(8)
        self.live_cam_selector = QComboBox()
        self.live_cam_selector.setMinimumWidth(220)
        self.live_cam_selector.currentIndexChanged.connect(self._on_live_cam_switched)
        stage_top.addWidget(self.live_cam_selector)

        self.detector_badge = QLabel("Engine: Idle")
        self.detector_badge.setStyleSheet("background: #15171c; color: #e5e7eb; border: 1px solid #2e3440; border-radius: 10px; padding: 5px 12px; font-size: 13px; font-weight: 600;")
        self.veh_badge = QLabel("0 Vehicles")
        self.veh_badge.setStyleSheet(f"background: #15171c; color: #34d399; border: 1px solid #2e3440; border-radius: 10px; padding: 5px 12px; font-family: {FONT_MONO}; font-size: 13px; font-weight: 700;")
        self.latency_badge = QLabel("- ms")
        self.latency_badge.setStyleSheet(f"background: #15171c; color: #fbbf24; border: 1px solid #2e3440; border-radius: 10px; padding: 5px 12px; font-family: {FONT_MONO}; font-size: 13px; font-weight: 700;")
        stage_top.addWidget(self.detector_badge)
        stage_top.addWidget(self.veh_badge)
        stage_top.addWidget(self.latency_badge)
        stage_top.addStretch()

        self.show_boxes_chk = QCheckBox("Boxes")
        self.show_boxes_chk.setChecked(True)
        self.show_boxes_chk.stateChanged.connect(self._refresh_current_live_frame)
        self.auto_popup_chk = QCheckBox("Popup")
        self.auto_popup_chk.setChecked(True)
        self.siren_chk = QCheckBox("Siren")
        self.siren_chk.setChecked(True)
        stage_top.addWidget(self.show_boxes_chk)
        stage_top.addWidget(self.auto_popup_chk)
        stage_top.addWidget(self.siren_chk)
        s_lay.addLayout(stage_top)

        self.stage_viewport = QLabel("Waiting for Camera Node stream.\nOpen Camera Node, choose a Demo Clip or video, and click Start Stream.")
        self.stage_viewport.setAlignment(Qt.AlignCenter)
        self.stage_viewport.setWordWrap(True)
        self.stage_viewport.setMinimumSize(540, 350)
        self.stage_viewport.setStyleSheet(
            "background-color: #111317; color: #d1d5db; border: 1px solid #2e3440; "
            "border-radius: 8px; font-size: 15px; font-weight: 600; padding: 20px;"
        )
        s_lay.addWidget(self.stage_viewport, stretch=1)

        # Embedded Clip Player Controls
        self.clip_controls = QFrame()
        self.clip_controls.setObjectName("StatPill")
        cc_lay = QHBoxLayout(self.clip_controls)
        cc_lay.setContentsMargins(10, 6, 10, 6)
        cc_lay.setSpacing(10)
        self.clip_play_btn = QPushButton("Pause")
        self.clip_play_btn.clicked.connect(self._toggle_clip_play)
        self.clip_slider = QSlider(Qt.Horizontal)
        self.clip_slider.valueChanged.connect(self._scrub_clip)
        self.clip_frame_lbl = QLabel("0 / 0")
        self.clip_frame_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #cbd5e1;")
        self.back_live_btn = QPushButton("Back to Live")
        self.back_live_btn.setObjectName("SecondaryBtn")
        self.back_live_btn.clicked.connect(self._exit_clip_mode)
        cc_lay.addWidget(self.clip_play_btn)
        cc_lay.addWidget(self.clip_slider, stretch=1)
        cc_lay.addWidget(self.clip_frame_lbl)
        cc_lay.addWidget(self.back_live_btn)
        self.clip_controls.setVisible(False)
        s_lay.addWidget(self.clip_controls)

        # Pipeline Stage Strip
        pipe_row = QHBoxLayout()
        pipe_row.setSpacing(8)
        self.stage_pills = []
        for title in ("1. Detect", "2. Track (MOSSE)", "3. Crash Est.", "4. ViF-SVM"):
            p = QLabel(title)
            p.setAlignment(Qt.AlignCenter)
            p.setStyleSheet(
                f"background: #15171c; color: #d1d5db; border: 1px solid #2e3440; "
                f"border-radius: 7px; padding: 6px 10px; font-family: {FONT_DISPLAY}; font-size: 13px; font-weight: 600;"
            )
            pipe_row.addWidget(p, stretch=1)
            self.stage_pills.append(p)
        s_lay.addLayout(pipe_row)

        splitter.addWidget(stage_card)

        # Right Panel: Feed List + Snapshot Card
        right_panel = QWidget()
        r_lay = QVBoxLayout(right_panel)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(10)

        feed_card = QFrame()
        feed_card.setObjectName("Card")
        fl_lay = QVBoxLayout(feed_card)
        fl_lay.setContentsMargins(12, 10, 12, 12)
        fl_lay.setSpacing(8)
        fl_hdr = QHBoxLayout()
        fl_title = QLabel("Crash Alerts & History")
        fl_title.setObjectName("SectionTitle")
        self.feed_count_lbl = QLabel("0 items")
        self.feed_count_lbl.setObjectName("MutedLabel")
        fl_hdr.addWidget(fl_title)
        fl_hdr.addStretch()
        fl_hdr.addWidget(self.feed_count_lbl)
        fl_lay.addLayout(fl_hdr)

        self.results = QListWidget()
        self.results.itemClicked.connect(self.onItemSelected)
        self.results.itemDoubleClicked.connect(self.listwidgetClicked)
        fl_lay.addWidget(self.results)
        r_lay.addWidget(feed_card, stretch=5)

        insp_card = QFrame()
        insp_card.setObjectName("Card")
        in_lay = QVBoxLayout(insp_card)
        in_lay.setContentsMargins(12, 10, 12, 12)
        in_lay.setSpacing(10)

        self.alert_banner = QLabel("Select an incident from the list to inspect")
        self.alert_banner.setAlignment(Qt.AlignCenter)
        self.alert_banner.setStyleSheet(
            f"background: #15171c; color: #fbbf24; font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; padding: 8px; border-radius: 7px;"
        )
        in_lay.addWidget(self.alert_banner)

        insp_mid = QHBoxLayout()
        insp_mid.setSpacing(10)
        self.preview_photo = QLabel("No snapshot")
        self.preview_photo.setAlignment(Qt.AlignCenter)
        self.preview_photo.setFixedSize(220, 165)
        self.preview_photo.setStyleSheet("background: #111317; color: #d1d5db; border: 1px solid #2e3440; border-radius: 7px; font-size: 13px;")
        insp_mid.addWidget(self.preview_photo)

        tiles_grid = QGridLayout()
        tiles_grid.setSpacing(8)
        self.tile_zone, self.tile_zone_val = make_metric_tile("City / District", "-")
        self.tile_cam, self.tile_cam_val = make_metric_tile("Camera / Frame", "-", mono=True)
        self.tile_time, self.tile_time_val = make_metric_tile("UTC Timestamp", "-", mono=True)
        self.tile_box, self.tile_box_val = make_metric_tile("Crash Box", "-", mono=True)
        tiles_grid.addWidget(self.tile_zone, 0, 0)
        tiles_grid.addWidget(self.tile_cam, 0, 1)
        tiles_grid.addWidget(self.tile_time, 1, 0)
        tiles_grid.addWidget(self.tile_box, 1, 1)
        insp_mid.addLayout(tiles_grid, stretch=1)
        in_lay.addLayout(insp_mid)

        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        self.play_btn = QPushButton("Play Clip")
        self.play_btn.clicked.connect(self.playSelectedVideo)
        self.open_photo_btn = QPushButton("Open Photo")
        self.open_photo_btn.setObjectName("SecondaryBtn")
        self.open_photo_btn.clicked.connect(self.openSelectedPhoto)
        self.send_email_btn = QPushButton("Email Alert")
        self.send_email_btn.setObjectName("DangerBtn")
        self.send_email_btn.clicked.connect(self.emailSelectedCrash)
        act_row.addWidget(self.play_btn)
        act_row.addWidget(self.open_photo_btn)
        act_row.addWidget(self.send_email_btn)
        in_lay.addLayout(act_row)

        r_lay.addWidget(insp_card, stretch=4)
        splitter.addWidget(right_panel)
        splitter.setSizes([720, 560])
        m_lay.addWidget(splitter, stretch=1)

        self.tabs.addTab(monitor_tab, "Live Monitor")

        # ---------------- TAB 2: ZONE ANALYTICS ----------------
        self.zone_tab = ZoneAnalyticsTab(self.notifier)
        self.zone_tab.filterZoneRequested.connect(self._apply_zone_filter_from_tab)
        self.zone_tab.configureRouteRequested.connect(self._configure_route_from_tab)
        self.tabs.addTab(self.zone_tab, "Zone Analytics")

        # ---------------- TAB 3: EMAIL ALERTS ----------------
        self.email_tab = EmailAlertsTab(self.notifier, self._current_filter_zone)
        self.email_tab.configSaved.connect(self._on_email_config_updated)
        self.tabs.addTab(self.email_tab, "Email Alerts")

        self._populate_location_combos({})
        self._on_email_config_updated()
        self.recentlyClicked()
        self.encoder.getZoneStats()

    def closeEvent(self, event):
        self.clip_timer.stop()
        self.worker.running = False
        self.workerThread.quit()
        self.workerThread.wait(1500)
        super().closeEvent(event)

    def _current_filter_zone(self):
        c = self.city_combo.currentText().strip()
        d = self.district_combo.currentText().strip()
        return (None if c in ("", "All Cities") else c, None if d in ("", "All Districts") else d)

    def _on_email_config_updated(self):
        cfg = self.notifier.load_config()
        if cfg.get("enabled"):
            self.kpi_email.setText("ACTIVE")
            self.kpi_email.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; color: #34d399; font-family: {FONT_DISPLAY}; font-size: 21px; font-weight: 700; text-align: left; padding: 0; min-height: 0; }}"
                "QPushButton:hover { text-decoration: underline; }"
            )
        else:
            self.kpi_email.setText("OFF")
            self.kpi_email.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; color: #d1d5db; font-family: {FONT_DISPLAY}; font-size: 21px; font-weight: 700; text-align: left; padding: 0; min-height: 0; }}"
                "QPushButton:hover { text-decoration: underline; }"
            )
        self._refresh_zone_dispatch_pill()
        if self.zone_stats:
            self.zone_tab.update_stats(self.zone_stats)

    def _refresh_zone_dispatch_pill(self):
        city, district = self._current_filter_zone()
        cfg = self.notifier.load_config()
        if not cfg.get("enabled"):
            self.zone_dispatch_pill.setText("Email Trigger: OFF (Configure)")
            return
        recips, rule = self.notifier.resolve_recipients(city, district, cfg=cfg)
        zone_lbl = f"{city or 'All'}" + (f" / {district}" if district else "")
        if recips:
            self.zone_dispatch_pill.setText(f"{zone_lbl} -> {len(recips)} email(s) [{rule}]")
        else:
            self.zone_dispatch_pill.setText(f"{zone_lbl} -> No recipients")

    def _jump_to_email_for_zone(self):
        city, district = self._current_filter_zone()
        if city:
            self.email_tab.prefill_zone(city, district)
        self.tabs.setCurrentWidget(self.email_tab)

    def _populate_location_combos(self, locations_map):
        self.locations_map = locations_map or {}
        prev_city = self.city_combo.currentText()
        cities = sorted(set(DEFAULT_CITIES) | set(self.locations_map.keys()))
        self.city_combo.blockSignals(True)
        self.city_combo.clear()
        self.city_combo.addItem("All Cities")
        self.city_combo.addItems(cities)
        if prev_city and prev_city in ["All Cities"] + cities:
            self.city_combo.setCurrentText(prev_city)
        self.city_combo.blockSignals(False)
        self._on_city_changed(self.city_combo.currentText())

    def _on_city_changed(self, city_text):
        prev_dist = self.district_combo.currentText()
        city = (city_text or "").strip()
        districts = set()
        if city in self.locations_map:
            districts.update(self.locations_map[city])
        if city in CITY_DISTRICTS:
            districts.update(CITY_DISTRICTS[city])
        if city in ("", "All Cities"):
            for ds in self.locations_map.values():
                districts.update(ds)
        sorted_d = sorted(districts)
        self.district_combo.blockSignals(True)
        self.district_combo.clear()
        self.district_combo.addItem("All Districts")
        self.district_combo.addItems(sorted_d)
        if prev_dist and prev_dist in ["All Districts"] + sorted_d:
            self.district_combo.setCurrentText(prev_dist)
        self.district_combo.blockSignals(False)
        self._refresh_zone_dispatch_pill()

    def _rebuild_hotspot_chips(self, stats_list):
        while self.hotspots_row.count() > 1:
            item = self.hotspots_row.takeAt(1)
            if item.widget():
                item.widget().deleteLater()

        city_totals = {}
        total_all = 0
        for city, _dist, cnt, _ in stats_list:
            city_totals[city] = city_totals.get(city, 0) + int(cnt)
            total_all += int(cnt)

        cur_city, _ = self._current_filter_zone()
        all_btn = QPushButton(f"All Zones ({total_all})")
        all_btn.setObjectName("ChipBtn")
        all_btn.setProperty("active", "true" if cur_city is None else "false")
        all_btn.clicked.connect(self.resetFiltersAndReload)
        self.hotspots_row.addWidget(all_btn)

        top_cities = sorted(city_totals.items(), key=lambda x: -x[1])[:5]
        for city, cnt in top_cities:
            btn = QPushButton(f"{city} · {cnt}")
            btn.setObjectName("ChipBtn")
            btn.setProperty("active", "true" if cur_city and cur_city.lower() == city.lower() else "false")
            btn.clicked.connect(lambda _, c=city: self._quick_filter_city(c))
            self.hotspots_row.addWidget(btn)
        self.hotspots_row.addStretch()

    def _quick_filter_city(self, city):
        self.city_combo.setCurrentText(city)
        self.district_combo.setCurrentText("All Districts")
        self._rebuild_hotspot_chips(self.zone_stats)
        self.searchClicked()

    def _apply_zone_filter_from_tab(self, city, district):
        self.city_combo.setCurrentText(city)
        self.district_combo.setCurrentText(district)
        self.tabs.setCurrentIndex(0)
        self._rebuild_hotspot_chips(self.zone_stats)
        self.searchClicked()

    def _configure_route_from_tab(self, city, district):
        self.email_tab.prefill_zone(city, district)
        self.tabs.setCurrentWidget(self.email_tab)

    def _play_siren(self):
        if not self.siren_chk.isChecked() or mixer is None:
            return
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
        email_st = item_data.get(EMAIL_STATUS)

        if is_live:
            extra = f" · {email_st}" if email_st else ""
            self.alert_banner.setText(f"Live Crash — Cam #{cam_id} · Frame #{frame_id}{extra}")
            self.alert_banner.setStyleSheet(f"background: #dc2626; color: #ffffff; font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; padding: 8px; border-radius: 7px;")
        else:
            self.alert_banner.setText(f"Snapshot — Cam #{cam_id} · Frame #{frame_id}")
            self.alert_banner.setStyleSheet(f"background: #15171c; color: #fbbf24; font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; padding: 8px; border-radius: 7px;")

        self.preview_photo.setPixmap(bgr_to_pixmap(item_data.get(CRASH_PIC), 216, 160))
        self.tile_zone_val.setText(f"{city}, {district}")
        self.tile_cam_val.setText(f"Cam #{cam_id} · #{frame_id}")
        self.tile_time_val.setText(str(crash_time))
        self.tile_box_val.setText(str(dims) if dims else "Annotated / Saved")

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
            QMessageBox.information(self, "No Saved Photo", "No alert photo exists on disk for this historical row.")

    def emailSelectedCrash(self):
        if not self.selected_record:
            return
        rec = self.selected_record
        res = self.notifier.send_crash_alert(
            camera_id=rec.get(CAMERA_ID, 0),
            frame_id=rec.get(STARTING_FRAME_ID, 0),
            city=rec.get(CITY, "Unknown"),
            district=rec.get(DISTRICT, "Unknown"),
            crash_time=rec.get(CRASH_TIME, ""),
            crash_dimensions=rec.get(CRASH_DIMENTIONS),
            photo_path=rec.get(ALERT_PHOTO_PATH),
            force=True,
        )
        self.email_tab.refresh_log()
        if res.get("status") == "sent":
            QMessageBox.information(self, "Email Sent", f"Crash alert sent to:\n{', '.join(res.get('recipients', []))}")
        else:
            QMessageBox.warning(self, "Email Dispatch", f"Status: {res.get('status')}\n{res.get('detail', '')}")

    def listwidgetClicked(self, item):
        row = self.results.row(item)
        if 0 <= row < len(self.records_by_row):
            rec = self.records_by_row[row]
            self.encoder.requestVideo(camera_id=int(rec[CAMERA_ID]), starting_frame_id=int(rec[STARTING_FRAME_ID]))

    def searchClicked(self):
        city, district = self._current_filter_zone()
        self.encoder.requestData(
            self.startDate.text(),
            self.endDate.text(),
            "00:00",
            "23:59",
            city,
            district,
        )

    def resetFiltersAndReload(self):
        self.city_combo.setCurrentText("All Cities")
        self.district_combo.setCurrentText("All Districts")
        self._rebuild_hotspot_chips(self.zone_stats)
        self.recentlyClicked()

    def recentlyClicked(self):
        self.encoder.getRecentCrashes()

    def appendToList(self, item_data, is_history=True):
        cam_id = item_data.get(CAMERA_ID, 0)
        image = item_data.get(CRASH_PIC)
        crash_time = str(item_data.get(CRASH_TIME, ""))
        city = item_data.get(CITY, "Unknown")
        district = item_data.get(DISTRICT, "Unknown")
        start_frame = item_data.get(STARTING_FRAME_ID, 0)

        item_row = QListWidgetItem()
        card = QWidget()
        card.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(12)

        thumb = QLabel()
        thumb.setFixedSize(112, 74)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet("background: #020617; border-radius: 6px;")
        thumb.setPixmap(bgr_to_pixmap(image, 112, 74))
        lay.addWidget(thumb)

        mid = QVBoxLayout()
        mid.setSpacing(4)
        title_lbl = QLabel(f"Cam #{cam_id} · Frame #{start_frame}")
        title_lbl.setStyleSheet(f"font-family: {FONT_DISPLAY}; font-weight: 700; font-size: 15px; color: #f9fafb;")
        zone_lbl = QLabel(f"{city} · {district}")
        zone_lbl.setStyleSheet("color: #fbbf24; font-size: 13px; font-weight: 600;")
        time_lbl = QLabel(crash_time)
        time_lbl.setStyleSheet(f"font-family: {FONT_MONO}; color: #d1d5db; font-size: 12px;")
        mid.addWidget(title_lbl)
        mid.addWidget(zone_lbl)
        mid.addWidget(time_lbl)
        lay.addLayout(mid, stretch=1)

        badge = QLabel("LIVE" if not is_history else "SAVED")
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedWidth(68)
        badge.setStyleSheet(
            "background: #dc2626; color: #ffffff; border-radius: 10px; padding: 4px 8px; font-size: 12px; font-weight: 700;"
            if not is_history
            else "background: #1e293b; color: #e2e8f0; border-radius: 10px; padding: 4px 8px; font-size: 12px; font-weight: 600;"
        )
        lay.addWidget(badge)

        hint = card.sizeHint()
        hint.setHeight(max(hint.height(), 94))
        item_row.setSizeHint(hint)
        if is_history:
            self.records_by_row.append(item_data)
            self.results.addItem(item_row)
            self.results.setItemWidget(item_row, card)
        else:
            self._play_siren()
            self.records_by_row.insert(0, item_data)
            self.results.insertItem(0, item_row)
            self.results.setItemWidget(item_row, card)
            self.results.setCurrentRow(0)
            self._update_inspector(item_data, is_live=True)
            self.email_tab.refresh_log()
            if self.auto_popup_chk.isChecked():
                dlg = LiveAlertDialog(
                    item_data,
                    lambda cid, fid: self.encoder.requestVideo(camera_id=cid, starting_frame_id=fid),
                    parent=self,
                )
                dlg.show()
                dlg.raise_()
                self.alert_dialogs.append(dlg)

        self.feed_count_lbl.setText(f"{len(self.records_by_row)} items")
        self.kpi_alerts.setText(str(len(self.records_by_row)))

    def _on_live_cam_switched(self):
        cam_id = self.live_cam_selector.currentData()
        if cam_id is not None:
            self.active_cam_id = cam_id
            if not self.in_clip_mode and cam_id in self.live_feeds:
                self._render_live_feed(self.live_feeds[cam_id])

    def _refresh_current_live_frame(self):
        if not self.in_clip_mode and self.active_cam_id in self.live_feeds:
            self._render_live_feed(self.live_feeds[self.active_cam_id])

    def _handle_telemetry(self, msg):
        cam_id = int(msg.get(CAMERA_ID, 0))
        self.live_feeds[cam_id] = msg
        self.kpi_cams.setText(str(len(self.live_feeds)))

        total_vehicles = sum(int(f.get(VEHICLE_COUNT, 0)) for f in self.live_feeds.values())
        self.kpi_veh.setText(str(total_vehicles))

        label = f"Cam #{cam_id} · {msg.get(CITY, 'Unknown')}, {msg.get(DISTRICT, 'Unknown')}"
        idx = self.live_cam_selector.findData(cam_id)
        if idx == -1:
            self.live_cam_selector.addItem(label, cam_id)
            if self.active_cam_id is None:
                self.active_cam_id = cam_id
        else:
            self.live_cam_selector.setItemText(idx, label)

        if self.active_cam_id == cam_id and not self.in_clip_mode:
            self._render_live_feed(msg)

    def _render_live_feed(self, msg):
        frame = render_telemetry_frame(
            msg.get(PREVIEW_JPG),
            msg.get(DETECTED_BOXES) or [],
            msg.get(CRASH_DIMENTIONS) or [],
            show_boxes=self.show_boxes_chk.isChecked(),
        )
        if frame is not None:
            w = max(500, self.stage_viewport.width() - 12)
            h = max(320, self.stage_viewport.height() - 12)
            self.stage_viewport.setPixmap(bgr_to_pixmap(frame, w, h))

        mode = msg.get(DETECTOR_MODE, "Unknown")
        vcount = int(msg.get(VEHICLE_COUNT, 0))
        ms = msg.get(PROCESSING_MS, 0)
        has_crash = bool(msg.get(CRASH_DIMENTIONS))

        self.detector_badge.setText(f"Engine: {mode}")
        self.veh_badge.setText(f"{vcount} Vehicle{'s' if vcount != 1 else ''}")
        self.latency_badge.setText(f"{ms:.0f} ms")

        for i, pill in enumerate(self.stage_pills):
            if i == 3 and has_crash:
                pill.setStyleSheet(f"background: #7f1d1d; color: #fecaca; border: 1px solid #ef4444; border-radius: 7px; padding: 6px 10px; font-family: {FONT_DISPLAY}; font-size: 13px; font-weight: 700;")
            else:
                pill.setStyleSheet(f"background: #2b2314; color: #fde68a; border: 1px solid #d97706; border-radius: 7px; padding: 6px 10px; font-family: {FONT_DISPLAY}; font-size: 13px; font-weight: 600;")

    def playVideo(self, video):
        if not video:
            QMessageBox.information(
                self,
                "Clip Not Available",
                "No saved crash video clip (.avi) exists on disk for this record yet.",
            )
            return
        self.clip_frames = video
        self.clip_idx = 0
        self.in_clip_mode = True
        self.clip_playing = True
        self.clip_play_btn.setText("Pause")
        self.clip_slider.blockSignals(True)
        self.clip_slider.setRange(0, max(0, len(video) - 1))
        self.clip_slider.setValue(0)
        self.clip_slider.blockSignals(False)
        self.clip_controls.setVisible(True)
        self._show_clip_frame(0)
        self.clip_timer.start()

    def _show_clip_frame(self, idx):
        if not self.clip_frames or idx < 0 or idx >= len(self.clip_frames):
            return
        w = max(500, self.stage_viewport.width() - 12)
        h = max(320, self.stage_viewport.height() - 12)
        self.stage_viewport.setPixmap(bgr_to_pixmap(self.clip_frames[idx], w, h))
        self.clip_frame_lbl.setText(f"{idx + 1} / {len(self.clip_frames)}")

    def _advance_clip_frame(self):
        if not self.clip_playing or not self.clip_frames:
            return
        self.clip_idx = (self.clip_idx + 1) % len(self.clip_frames)
        self.clip_slider.blockSignals(True)
        self.clip_slider.setValue(self.clip_idx)
        self.clip_slider.blockSignals(False)
        self._show_clip_frame(self.clip_idx)

    def _toggle_clip_play(self):
        self.clip_playing = not self.clip_playing
        self.clip_play_btn.setText("Pause" if self.clip_playing else "Play")

    def _scrub_clip(self, idx):
        self.clip_idx = idx
        self._show_clip_frame(idx)

    def _exit_clip_mode(self):
        self.clip_timer.stop()
        self.clip_playing = False
        self.in_clip_mode = False
        self.clip_controls.setVisible(False)
        if self.active_cam_id in self.live_feeds:
            self._render_live_feed(self.live_feeds[self.active_cam_id])
        else:
            self.stage_viewport.clear()
            self.stage_viewport.setText("Waiting for Camera Node stream.\nOpen Camera Node, choose a Demo Clip or video, and click Start Stream.")

    def decode(self, msg):
        func = msg.get(FUNCTION)

        if func == TELEMETRY:
            self._handle_telemetry(msg)
            return

        if func == REP_ZONE_STATS:
            self.zone_stats = msg.get(STATS_LIST) or []
            self._populate_location_combos(msg.get(LOCATIONS_MAP) or {})
            self._rebuild_hotspot_chips(self.zone_stats)
            self.zone_tab.update_stats(self.zone_stats)
            return

        if func == REP_QUERY:
            self.results.clear()
            self.records_by_row = []
            items = msg.get(LIST_OF_CRASHES) or []
            for item in items:
                self.appendToList(item, is_history=True)
            if self.records_by_row:
                self.results.setCurrentRow(0)
                self._update_inspector(self.records_by_row[0], is_live=False)
            else:
                self.feed_count_lbl.setText("0 items")
                self.kpi_alerts.setText("0")
                self.alert_banner.setText("No crashes match the selected City / District / Date filter")
                self.preview_photo.setText("No results")
            return

        if func == NOTIFICATION:
            self.appendToList(msg, is_history=False)
            return

        if func == REP_VIDEO:
            self.playVideo(msg.get(FRAMES) or [])
            return


if __name__ == "__main__":
    app = init_qt_application(sys.argv)
    form = SearchForm()
    form.show()
    sys.exit(app.exec_())

import argparse
import os
import signal
import socket
import subprocess
import sys
import time

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from System.Data.CONSTANTS import CRASHPORT, DETECTPORT, GUIPORT, MASTERPORT, TRACKPORT

BACKEND_SERVICES = [
    ("Master", "RunMaster.py", int(MASTERPORT)),
    ("Detect", "RunDetect.py", int(DETECTPORT)),
    ("Tracker", "RunTracker.py", int(TRACKPORT)),
    ("Crash", "RunCrash.py", int(CRASHPORT)),
]


def is_port_open(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex((host, int(port))) == 0


def spawn_hidden(script_name, log_path=None):
    kwargs = {"cwd": ROOT_DIR}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    log_file = None
    if log_path:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        log_file = open(log_path, "w", encoding="utf-8", buffering=1)
        kwargs["stdout"] = log_file
        kwargs["stderr"] = subprocess.STDOUT
    proc = subprocess.Popen([sys.executable, "-u", script_name], **kwargs)
    return proc, log_file


def terminate_all(procs_and_logs):
    for _, proc, _ in procs_and_logs:
        if proc.poll() is None:
            proc.terminate()
    for _, proc, _ in procs_and_logs:
        if proc.poll() is None:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
    for _, _, lf in procs_and_logs:
        if lf is not None:
            try:
                lf.close()
            except Exception:
                pass


def show_error_dialog(title, message):
    try:
        from PyQt5.QtWidgets import QApplication, QMessageBox

        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, title, message)
    except Exception:
        print(f"{title}: {message}", file=sys.stderr)


def wait_for_backends(procs_and_logs, timeout=30.0, progress_cb=None):
    deadline = time.perf_counter() + timeout
    ready = set()
    while time.perf_counter() < deadline:
        for name, proc, _ in procs_and_logs:
            if proc.poll() is not None:
                raise RuntimeError(f"Service '{name}' exited unexpectedly with code {proc.returncode}. Check logs/.")
        for name, _, port in BACKEND_SERVICES:
            if name not in ready and is_port_open("127.0.0.1", port):
                ready.add(name)
                if progress_cb:
                    progress_cb(len(ready), len(BACKEND_SERVICES), name)
        if len(ready) == len(BACKEND_SERVICES):
            return True
        time.sleep(0.2)
    missing = [name for name, _, _ in BACKEND_SERVICES if name not in ready]
    raise TimeoutError(f"Timed out waiting for services: {', '.join(missing)}")


def main():
    parser = argparse.ArgumentParser(description="VigilRoad One-Click Launcher")
    parser.add_argument("--headless-check", action="store_true", help="Start backends, verify readiness, then exit cleanly.")
    parser.add_argument("--no-camera", action="store_true", help="Launch Control Center GUI without Camera Node.")
    args = parser.parse_args()

    busy_ports = [
        f"{name} ({port})"
        for name, _, port in BACKEND_SERVICES + [("GUI", "RunGui.py", int(GUIPORT))]
        if is_port_open("127.0.0.1", port)
    ]
    if busy_ports:
        msg = (
            "Another VigilRoad instance is already using ports:\n"
            + ", ".join(busy_ports)
            + "\n\nClose the existing processes before launching again."
        )
        show_error_dialog("VigilRoad Already Running", msg)
        sys.exit(1)

    procs_and_logs = []
    splash = None
    app = None

    try:
        for name, script, _ in BACKEND_SERVICES:
            log_path = os.path.join(ROOT_DIR, "logs", f"{name.lower()}.log")
            proc, lf = spawn_hidden(script, log_path=log_path)
            procs_and_logs.append((name, proc, lf))

        if args.headless_check:
            t0 = time.perf_counter()
            wait_for_backends(procs_and_logs, timeout=30.0)
            print(f"VigilRoad headless check OK: all 4 backend services ready in {time.perf_counter() - t0:.2f}s")
            return

        from PyQt5.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget
        from PyQt5.QtGui import QIcon
        from PyQt5.QtCore import Qt
        from System.UITheme import init_qt_application

        app = init_qt_application(sys.argv)
        splash = QWidget()
        splash.setWindowTitle("VigilRoad - Starting")
        splash.setWindowIcon(QIcon(os.path.join(ROOT_DIR, "UI", "icon.png")))
        splash.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        splash.setFixedSize(420, 140)
        splash.setStyleSheet("background-color: #16181c; color: #f3f4f6; font-family: 'Bahnschrift', 'Segoe UI', Arial; font-size: 14px;")
        s_layout = QVBoxLayout(splash)
        s_layout.setContentsMargins(18, 16, 18, 16)
        lbl = QLabel("Starting VigilRoad background services (0/4)...")
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("font-size: 14px; font-weight: 600;")
        bar = QProgressBar()
        bar.setRange(0, len(BACKEND_SERVICES))
        bar.setValue(0)
        bar.setStyleSheet("QProgressBar { border: 1px solid #3a414e; border-radius: 6px; text-align: center; min-height: 24px; font-size: 13px; background: #111317; } QProgressBar::chunk { background-color: #f59e0b; border-radius: 5px; }")
        s_layout.addWidget(lbl)
        s_layout.addWidget(bar)
        splash.show()
        app.processEvents()

        def on_progress(done, total, last_name):
            lbl.setText(f"Service ready: {last_name} ({done}/{total})...")
            bar.setValue(done)
            app.processEvents()

        wait_for_backends(procs_and_logs, timeout=30.0, progress_cb=on_progress)
        splash.close()
        app.quit()

        gui_proc, gui_log = spawn_hidden("RunGui.py", log_path=os.path.join(ROOT_DIR, "logs", "gui.log"))
        procs_and_logs.append(("GUI", gui_proc, gui_log))

        if not args.no_camera:
            cam_proc, cam_log = spawn_hidden("RunCamera.py", log_path=os.path.join(ROOT_DIR, "logs", "camera.log"))
            procs_and_logs.append(("Camera", cam_proc, cam_log))

        while gui_proc.poll() is None:
            time.sleep(0.3)

    except KeyboardInterrupt:
        pass
    except Exception as exc:
        if splash is not None:
            splash.close()
        show_error_dialog("VigilRoad Startup Error", str(exc))
        sys.exit(1)
    finally:
        terminate_all(procs_and_logs)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()

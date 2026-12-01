<!-- PROJECT LOGO -->
<br />

<h1 align="center">VigilRoad</h1>
<p align="center">
  <img src="Images/logo.png" alt="VigilRoad Logo">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/VigilRoad-Real--Time%20Crash%20Intelligence-0284c7?style=for-the-badge" alt="VigilRoad Badge" />
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/Pipeline-ZeroMQ%20%7C%20MOSSE%20%7C%20ViF--SVM-16a34a?style=for-the-badge" alt="Pipeline Badge" />
  <img src="https://img.shields.io/badge/Streams-RTSP%20%7C%20HTTP%20%7C%20Webcam%20%7C%20Local-dc2626?style=for-the-badge" alt="Streams Badge" />
</p>

<p align="center">
  <strong>VigilRoad</strong> is an autonomous, real-time road traffic accident detection and monitoring platform. It ingests live CCTV/IP camera streams, webcams, or local video files through a distributed ZeroMQ pipeline, tracks vehicles using MOSSE correlation filters with track-compensated frame interpolation (TCFI), filters non-colliding traffic via Crash Estimation, verifies collisions using Violent Flow (ViF) optical-flow descriptors and a trained SVM classifier, and delivers instant audio-visual alerts with annotated crash photos and stitched video clips in the <strong>VigilRoad Control Center</strong>.
  <br />
  <br />
  <a href="#project-overview">Project Overview</a>
  ·
  <a href="#system-architecture">System Architecture</a>
  ·
  <a href="#how-to-run-vigilroad">Steps to Run</a>
  ·
  <a href="#how-to-use-vigilroad">How to Use</a>
  ·
  <a href="#testing-features">Testing Features</a>
  ·
  <a href="#configuration">Configuration</a>
</p>

<p align="center">
  <img src="Gif/1517.gif" width="200" height="200" alt="Sample Crash Detection 1" />
  <img src="Gif/1518.gif" width="200" height="200" alt="Sample Crash Detection 2" />
  <img src="Gif/1519.gif" width="200" height="200" alt="Sample Crash Detection 3" />
  <img src="Gif/1529.gif" width="200" height="200" alt="Sample Crash Detection 4" />
  <img src="Gif/1566.gif" width="200" height="200" alt="Sample Crash Detection 5" />
  <img src="Gif/1522.gif" width="200" height="200" alt="Sample Crash Detection 6" />
  <img src="Gif/1528.gif" width="200" height="200" alt="Sample Crash Detection 7" />
  <img src="Gif/1568.gif" width="200" height="200" alt="Sample Crash Detection 8" />
</p>

---

<h2 id="project-overview">Project Overview</h2>

Road fatalities frequently worsen due to delayed emergency response. **VigilRoad** automates roadside CCTV monitoring so operators do not have to watch dozens of camera feeds manually:

1. **Multi-Source Video Ingestion:** Connect local video files (`.mp4`, `.mkv`, `.avi`), live RTSP/HTTP IP camera streams (`rtsp://...`), or local webcams (`0`) via **VigilRoad - Camera Node** (`RunCamera.py`).
2. **4-Stage Real-Time Detection Pipeline:**
   - **Stage 1 — Vehicle Detection (`System/Functions/Detection.py`):** Identifies vehicles at the start of each 30-frame sliding window using pre-computed bounding boxes (`boxes/<stem>.txt`), PyTorch YOLOv3 (`Car_Detection/`), or an automatic OpenCV moving-vehicle contour fallback (`detect_moving_vehicles`) when YOLO weights are not present.
   - **Stage 2 — Vehicle Tracking (`System/Functions/Tracking.py`, `Mosse_Tracker/`):** Follows each detected vehicle across the 30-frame window (`480x360`) using MOSSE adaptive correlation filters (or optional Dlib) with Track-Compensated Frame Interpolation (`Work_Tracker_Interpolation = True`) to skip redundant updates on stationary vehicles and predict future trajectories.
   - **Stage 3 — Crash Estimation (`System/Functions/Crashing.py`):** Evaluates vehicle pairs at checkpoints (`16, 19, 22, 25, 28`) using speed thresholds, projected center proximity, and trajectory deviation (`max_difference / r > 0.5`) to drop normal traffic early and scale across multiple camera feeds.
   - **Stage 4 — ViF + SVM Verification (`VIF/vif.py`, `VIF/HornSchunck.py`):** Computes Horn–Schunck optical flow magnitude differences across tracked regions, builds a 4×4 block Violent Flow (ViF) histogram, and classifies true collisions with `VIF/model-svm1.sav`.
3. **Instant Alerting & Forensic Review:** Confirmed crashes trigger a siren (`UI/siren.mp3`), save an annotated snapshot (`saved_crash_photos/`), record metadata in SQLite (`System/Database/VigilRoad_DB.db`), stitch pre-crash and post-crash frame chunks into an annotated `.avi` clip (`saved_crash_vid/`), and surface a live popup and inspector view inside **VigilRoad - Control Center** (`RunGui.py`).

---

<h2 id="system-architecture">System Architecture</h2>

<p align="center">
  <img src="Images/BlockDiagram.png" width="80%" alt="VigilRoad System Block Diagram" />
</p>

<h3 id="framework-architecture">4-Phase Detection Framework</h3>

<p align="center">
  <img src="Images/framework.png" width="80%" alt="VigilRoad 4-Phase Detection Framework" />
</p>

### Distributed ZeroMQ Services

VigilRoad runs as **6 independent processes** communicating over **ZeroMQ (`pyzmq`)** TCP sockets (configured in `System/Data/CONSTANTS.py`), allowing all nodes to run on one workstation or across separate machines on a network:

| Process / Entry Point | Port | Role & Key Modules | Responsibility |
| --- | --- | --- | --- |
| `RunCamera.py` | Connects to `10000` | PyQt5 Camera Node (`System/CameraNode.py`) | Captures local files, RTSP/HTTP streams, or webcams; resizes frames to `480×360`; streams 30-frame windows (stride 15 frames) with camera ID, city, and district metadata. |
| `RunMaster.py` | `10000` | Master Coordinator & DB (`System/Functions/Master.py`, `System/Database/DatabaseThread.py`, `System/Database/VigilRoad_DB.db`) | Persists incoming chunks to `saved_frames_vid/`, routes batches through the pipeline, logs crashes in `VigilRoad_DB.db`, saves annotated snapshots to `saved_crash_photos/`, stitches crash clips in `saved_crash_vid/`, and pushes alerts/queries to the GUI. |
| `RunDetect.py` | `10002` | Stage 1 — Detection (`System/Functions/Detection.py`, `boxes/yoloFiles.py`, `Car_Detection/`) | Extracts vehicle bounding boxes from `boxes/*.txt`, YOLOv3 (`yolov3.cfg` + `yolov3.weights`), or the moving-vehicle fallback. |
| `RunTracker.py` | `10004` | Stage 2 — Tracking (`System/Functions/Tracking.py`, `Mosse_Tracker/TrackerManager.py`, `Mosse_Tracker/Mosse.py`) | Tracks each vehicle across the 30-frame window with MOSSE + TCFI and estimates future positions. |
| `RunCrash.py` | `10008` | Stages 3 & 4 — Crash Estimation + ViF/SVM (`System/Functions/Crashing.py`, `VIF/vif.py`, `VIF/HornSchunck.py`, `VIF/model-svm1.sav`) | Runs Crash Estimation filtering followed by Horn–Schunck optical flow + ViF/SVM classification, returning bounding coordinates on collision. |
| `RunGui.py` | `10010` | PyQt5 Control Center (`UI/siren.mp3`, `System/Controller/JsonEncoder.py`) | Operator dashboard for live alerts, popup snapshots, siren audio, historical search, and annotated crash clip playback. |

### End-to-End Data Flow
1. **Ingest:** `RunCamera.py` → sends 30-frame windows (`FEED`) to `RunMaster.py` (`10000`).
2. **Stage 1 (Detect):** `RunMaster.py` saves the chunk → forwards (`DETECT`) to `RunDetect.py` (`10002`).
3. **Stage 2 (Track):** `RunDetect.py` → sends frames + boxes (`TRACK`) to `RunTracker.py` (`10004`).
4. **Stages 3 & 4 (Filter + Classify):** `RunTracker.py` → sends trackers (`CRASH`) to `RunCrash.py` (`10008`).
5. **Alert & Review:** `RunCrash.py` → reports collision bounds (`RESULT`) back to `RunMaster.py` (`10000`), which logs to `VigilRoad_DB.db`, writes an annotated alert photo (`saved_crash_photos/`), stitches the crash clip (`saved_crash_vid/`), and pushes a live `NOTIFICATION` to `RunGui.py` (`10010`).

---

<h2 id="how-to-run-vigilroad">Steps to Run VigilRoad</h2>

### 1. Prerequisites & Installation
- **Python:** **3.12** recommended (on Windows, `pygame==2.6.1` ships prebuilt `cp312` wheels; Python 3.14 falls back to a source build that fails without MSYS2/SDL2).
- **Create a Python 3.12 virtual environment and install dependencies** from the project root:
```bash
py -3.12 -m venv .venv
source .venv/Scripts/activate   # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
> **Notes:**
> - `Start_VigilRoad.bat` automatically prefers `.venv\Scripts\pythonw.exe` when `.venv/` exists.
> - `VIF/vif.py` includes a `scikit-learn` compatibility shim so the pre-trained `VIF/model-svm1.sav` loads cleanly on `scikit-learn >= 1.3.0` and Python 3.12+.
> - **Optional YOLOv3 Weights:** If you want PyTorch YOLOv3 inference instead of pre-saved `boxes/*.txt` or the built-in OpenCV motion fallback, place `yolov3.weights` at `Car_Detection/config/yolov3.weights`.

### 2. One-Click Launch (Recommended)
Run the entire VigilRoad stack with a single command or double-click. `run_vigilroad.py` verifies ports `10000`, `10002`, `10004`, `10008`, and `10010` are free, starts the 4 backend services silently (writing logs to `logs/`), displays a startup progress bar, opens **VigilRoad - Control Center** and **VigilRoad - Camera Node**, and terminates all background services automatically when Control Center closes:

- **Windows Double-Click:** Double-click **`Start_VigilRoad.bat`** in the project root (uses `pythonw` so no extra console windows open).
- **Terminal Launch (Windows / macOS / Linux):**
```bash
python run_vigilroad.py
```
- **Useful Launcher Flags:**
  - `python run_vigilroad.py --no-camera` — starts backend services and **VigilRoad - Control Center** without opening Camera Node.
  - `python run_vigilroad.py --headless-check` — starts the 4 backend services, verifies all ZeroMQ ports are listening, and exits cleanly.

<details>
<summary><b>Manual 6-Terminal Launch (For Debugging)</b></summary>

Open 6 terminals in the project root and run one command per terminal in order:
1. `python RunMaster.py` (port `10000`)
2. `python RunDetect.py` (port `10002`)
3. `python RunTracker.py` (port `10004`)
4. `python RunCrash.py` (port `10008`)
5. `python RunGui.py` (port `10010` — **VigilRoad - Control Center**)
6. `python RunCamera.py` (**VigilRoad - Camera Node**)

> If you encounter `zmq.error.ZMQError: Address in use`, an earlier VigilRoad process is still bound to one of ports `10000`, `10002`, `10004`, `10008`, or `10010`. Stop existing Python processes before relaunching.

</details>

---

<h2 id="how-to-use-vigilroad">How to Use VigilRoad</h2>

Place **VigilRoad - Control Center** (`RunGui.py`) and **VigilRoad - Camera Node** (`RunCamera.py`) side by side and ensure audio is unmuted for siren alerts.

### Step 1 — Configure & Stream a Camera Feed (`VigilRoad - Camera Node`)
1. **Select a Video, Demo Clip, or Live Stream:**
   - **Built-in Demo Clips:** Pick a sample directly from the **Demo Clip** dropdown (such as `Gif/1506.gif`, `Gif/1513.gif`, `Gif/1518.gif`, or `Gif/1528.gif`).
   - **Local Video File:** Click **Browse** (supports `.mp4`, `.mkv`, `.avi`, `.gif`) or drag and drop a file into the **Source** field.
   - **Live IP Camera / Webcam:** Enter an RTSP/HTTP stream URL (`rtsp://user:password@192.168.1.50:554/stream1`) or a webcam index (`0`).
   - Click **Preview** to inspect resolution, FPS, and initial detected vehicle boxes inside Camera Node, or **External Window** to open a standalone feed (`press q` to close).
2. **Set Camera & Zone Metadata:**
   - **Cam ID:** Numeric identifier (auto-filled from numeric filename stems such as `1506.gif`, or defaults to `9001`).
   - **City** and **District:** Select or type the road zone. The **Email Trigger** pill in the header immediately displays whether email dispatch is active for that City/District.
3. **Choose Detector Mode:**
   - `Auto (Saved Boxes -> Live Detector)` — uses `boxes/<stem>.txt` when matching a sample ID, otherwise runs live vehicle detection.
   - `Live Vehicle Detector` — uses YOLOv3 if `Car_Detection/config/yolov3.weights` is present, otherwise OpenCV moving-vehicle detection (`detect_moving_vehicles`).
   - `Saved Boxes Only (boxes/*.txt)` — requires a matching `boxes/<stem>.txt` file.
4. **Start Streaming:** Click **Start Stream** to send 30-frame sliding windows into the ZeroMQ pipeline and watch live frame + vehicle box updates inside Camera Node. Click **Stop** at any time to halt streaming.

### Step 2 — Monitor Live Detections, Zones & Crash Alerts (`VigilRoad - Control Center`)
Control Center features a high-contrast dark Operate UI organized into three tabs:

1. **Live Monitor Tab:**
   - **Live Vehicle & Crash Stage:** Displays live frames from active cameras with **tracked vehicle bounding boxes** (`V#ID` + speed, toggleable via **Boxes**), active detector engine badge, vehicle count, processing latency (`ms`), and pipeline stage pills (`1. Detect` → `2. Track (MOSSE)` → `3. Crash Est.` → `4. ViF-SVM`).
   - **City & District Filtering + Quick Zone Chips:** Filter incidents by **City**, **District**, and **Dates**, or click any **Quick Zones** chip (e.g., `Cairo · 14`) to filter immediately. The **Email Trigger** pill shows active recipients for the selected zone (click to configure).
   - **Crash Alerts & History + Snapshot Inspector:** Click any card to inspect its snapshot, **City / District**, **Camera / Frame**, **UTC Timestamp**, and **Crash Box**. Double-click a card or click **Play Clip** to play the `.avi` crash clip inside the **embedded video player** (with Play/Pause, scrubber, and **Back to Live**), click **Open Photo** to view the saved `.jpg`, or click **Email Alert** to manually send an alert email for that record.
   - **Live Popups & Siren:** Confirmed collisions sound `UI/siren.mp3` (toggleable via **Siren**), prepend a `LIVE` card, and optionally open a **VigilRoad Live Alert** dialog (toggleable via **Popup**).

2. **Zone Analytics Tab:**
   - Summarizes **Monitored Zones**, **Top Hotspot**, and **Recorded Crashes** across every `(City, District)` pair with crash-share progress bars and active email dispatch routes.
   - Click **View** on any row to filter **Live Monitor** by that City/District, or **Route** to prefill **Email Alerts** for that zone.

3. **Email Alerts Tab (Automatic Crash Email Trigger):**
   - Enable **Automatically send email alert when a crash is detected** and configure **SMTP Server**, **Port**, security (`STARTTLS`, `SSL`, `Plain`), **Username**, **Password / App Password**, **From Address**, **Global Recipients**, **Per-Cam Cooldown**, and **Attach crash snapshot (.jpg)**.
   - Add **City & District Dispatch Routing** rules (`City` or `City / District` → recipient emails). Matching zone rules combine with Global Recipients on every crash alert.
   - Click **Save Settings** (persisted to gitignored `System/Data/email_config.json`) and **Send Test Email** to verify SMTP delivery, and monitor deliveries in **Recent Email Dispatches**.

---

<h2 id="testing-features">Testing Different Features</h2>

Use the workflows below to test every VigilRoad feature—including testing **without a physical CCTV camera**.

### 1. Automated Feature & Pipeline Test Suite
Run the automated verification suite (covers `EmailNotifier` zone routing, mocked SMTP photo attachment & cooldown, SQLite City/District analytics queries, `Gif/1506.gif` Detection → MOSSE Tracking → Crashing pipeline, and Control Center / Camera Node UI checks):
```bash
python "Unit test/test_vigilroad_features.py"
```

### 2. Testing Without a Physical CCTV Camera
Because `System/CameraNode.py` and `RunCamera.py` pass sources directly to OpenCV (`cv2.VideoCapture`), you can test live streaming using any of these options:

| Test Source | What to Enter in **Source** (`RunCamera.py`) | Notes |
| --- | --- | --- |
| **Built-in Demo Clips** | Select from **Demo Clip** dropdown (`Gif/1506.gif`, `1513.gif`, `1518.gif`, `1528.gif`) | `Gif/1506.gif`, `Gif/1513.gif`, and `Gif/1518.gif` trigger end-to-end crash alerts with `boxes/*.txt`. |
| **Laptop / USB Webcam** | `0` (or `1` for an external webcam) | Click **Preview** to check resolution/FPS, then **Start Stream**. |
| **Phone as Wireless IP Camera** | `http://<phone-ip>:8080/video` or `rtsp://<phone-ip>:8080/h264_ulaw.sdp` | Run an IP camera app on the same Wi-Fi and paste its stream URL. |
| **Direct Web / RTSP / HTTP Stream** | `rtsp://user:pass@ip:port/stream` or direct `.mp4`/`.m3u8`/MJPEG URL | Must be a direct video/stream URL supported by OpenCV/FFmpeg. |
| **Local Video File** | Click **Browse** or drag & drop `.mp4` / `.mkv` / `.avi` / `.gif` | Works with any downloaded traffic or dashcam clip. |

### 3. Testing Detection Modes & Live Vehicle Boxes
In **VigilRoad - Camera Node** (`RunCamera.py`), switch **Detector** to verify each path in `System/Functions/Detection.py`:
- **`Auto (Saved Boxes -> Live Detector)`:** Uses pre-saved bounding boxes (`boxes/<stem>.txt`) when matching a sample ID, and automatically falls back to live detection for webcams, RTSP/HTTP URLs, or custom filenames.
- **`Live Vehicle Detector`:** Forces live vehicle detection on every 30-frame window—uses PyTorch YOLOv3 if `Car_Detection/config/yolov3.weights` exists, otherwise uses OpenCV moving-vehicle contour detection (`detect_moving_vehicles`).
- **`Saved Boxes Only (boxes/*.txt)`:** Requires a matching `boxes/<stem>.txt` file and warns if none exists.
- Watch **Live Monitor** in Control Center to see live vehicle bounding boxes (`V#ID`), vehicle count, detector engine badge, and pipeline latency (`ms`) update in real time.

### 4. Testing Live Alerts, Email Trigger, Snapshots & Embedded Clip Playback
1. Launch both windows with `python run_vigilroad.py` and unmute system audio.
2. Open the **Email Alerts** tab in Control Center, enter your SMTP server/credentials + recipients (and optional **City & District Dispatch Routing** rules), enable **Automatically send email alert when a crash is detected**, click **Save Settings**, and verify with **Send Test Email**.
3. In **Camera Node**, pick `Demo: 1506.gif`, set **City** / **District**, and click **Start Stream**.
4. When a collision is confirmed, verify all outputs:
   - Audio siren plays (`UI/siren.mp3`) and a `LIVE` card prepends to **Crash Alerts & History**.
   - **VigilRoad Live Alert** popup and **Snapshot** inspector show the annotated photo, City/District, crash box, and email dispatch status.
   - Annotated snapshot is saved under `saved_crash_photos/(<camera_id>)_<frame_id>.jpg` and the stitched `.avi` clip plays inside the **embedded player** when clicking **Play Clip**.
   - Alert email (with `.jpg` snapshot attached) appears in **Recent Email Dispatches**.

### 5. Testing Zone Analytics & History Filtering
1. Launch Control Center without Camera Node to browse historical incidents and zones:
   ```bash
   python run_vigilroad.py --no-camera
   ```
2. Open **Zone Analytics** to inspect crash counts and percentages across every `(City, District)`, then click **View** to jump to filtered records or **Route** to assign zone email recipients.
3. On **Live Monitor**, click **Quick Zones** chips or use the **City**, **District**, and **Dates** filters + **Apply** / **Reset**.

### 6. Testing Backend Health & Pipeline via CLI (Headless)
- **Backend ZeroMQ Services Health Check** (verifies `Master`, `Detect`, `Tracker`, and `Crash` bind ports `10000`, `10002`, `10004`, `10008` and shut down cleanly):
  ```bash
  python run_vigilroad.py --headless-check
  ```
- **Pipeline Smoke Test** (verifies `VIF/model-svm1.sav` loading plus `Detection` → `Tracking` → `Crashing` on `Gif/1506.gif`):
  ```bash
  python -c "import cv2; from boxes.yoloFiles import loadFile; from System.Functions.Detection import Detection; from System.Functions.Tracking import Tracking; from System.Functions.Crashing import Crashing; from VIF.vif import VIF; boxes = loadFile('Gif/1506.gif'); cap = cv2.VideoCapture('Gif/1506.gif'); f = [cv2.resize(r[1], (480, 360)) for r in iter(cap.read, (False, None))]; cap.release(); d = Detection(None); t = Tracking(); c = Crashing(VIF()); print('Crash box at frame 45:', c.crash(f[45:75], t.track(f[45:75], d.detect(f[45:75], 480, 360, True, boxes[45], True, True), 480, 360)))"
  ```

---

<h2 id="configuration">Configuration</h2>

Pipeline hyperparameters, network topology, and clip window sizes are configured in `System/Data/CONSTANTS.py`:

<details>
<summary><b>Network & Clip Buffer Constants</b></summary>

- `MASTERIP`, `DETECTIP`, `TRACKIP`, `CRASHIP`, `GUIIP` — set to `"127.0.0.1"` for single-machine runs, or update to host LAN/VPN IPs to distribute nodes across separate machines.
- `MASTERPORT = "10000"`, `DETECTPORT = "10002"`, `TRACKPORT = "10004"`, `CRASHPORT = "10008"`, `GUIPORT = "10010"`.
- `PRE_FRAMES_NO = 2`, `NEXT_FRAMES_NO = 2`, `TOTAL_FRAMES_NO = 5` — controls how many 30-frame chunks before and after a crash are stitched into `saved_crash_vid/`.

</details>

<details>
<summary><b>Detection, Tracking & Crash Module Flags</b></summary>

- `Work_Detect_Files` (`True` by default): enables using pre-saved bounding box files (`boxes/*.txt`) when available in Auto/Pre-saved modes.
- `Work_Tracker_Type_Mosse` (`True` by default): uses the MOSSE correlation tracker (`False` switches to Dlib).
- `Work_Tracker_Interpolation` (`True` by default): enables Track-Compensated Frame Interpolation (TCFI) to skip redundant tracking updates on stopped vehicles.
- `Work_Crash_Estimation_Only` (`False` by default): when `True`, reports crashes using Crash Estimation alone without running the ViF/SVM classifier.

</details>

---

## Project Structure

```text
vigilroad/
├── run_vigilroad.py          # Unified launcher (spawns backends + Control Center + Camera Node)
├── Start_VigilRoad.bat       # Windows one-click launcher
├── RunMaster.py              # Master coordinator & SQLite persistence server
├── RunDetect.py              # Vehicle detection worker node
├── RunTracker.py             # MOSSE + TCFI vehicle tracking worker node
├── RunCrash.py               # Crash Estimation + ViF/SVM classification worker node
├── RunGui.py                 # VigilRoad - Control Center desktop dashboard
├── RunCamera.py              # VigilRoad - Camera Node stream & file client
├── requirements.txt          # Python dependencies
├── System/
│   ├── Alerts/               # SMTP email notifier & City/District dispatch routing
│   ├── UITheme.py            # Shared dark theme tokens & High-DPI Qt setup
│   ├── CameraNode.py         # Frame capture & sliding-window streamer
│   ├── Node.py / NodeType.py # Node runner & enum definitions
│   ├── Data/CONSTANTS.py     # Ports, IPs, clip buffers, and module toggles
│   ├── Connections/          # ZeroMQ REP/REQ sender and receiver threads
│   ├── Controller/           # Message encoder/decoder routing
│   ├── Database/             # VigilRoad_DB.db, SQLite connection & clip stitcher
│   └── Functions/            # Master, Detection, Tracking, Crashing implementations
├── Car_Detection/            # PyTorch YOLOv3 vehicle detector & config
├── Mosse_Tracker/            # MOSSE filter & TrackerManager (with TCFI)
├── VIF/                      # Horn–Schunck optical flow, ViF descriptor & model-svm1.sav
├── boxes/                    # Pre-saved YOLO detection files & loader
├── UI/                       # Icons, logos, siren audio & UI assets
├── Images/                   # Logos & architecture diagrams
├── Gif/                      # Sample crash detection previews
└── Unit test/                # Component unit tests
```

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

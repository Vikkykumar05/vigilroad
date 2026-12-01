<!-- PROJECT LOGO -->
<br />

  <h1 align="center">ARGUS</h1>
<p align="center">
  <img src="Images\logo.png">
</p>

  <p align="center">
An autonomous system based on computer vision techniques that detects road accidents and reports them in real-time as well as allowing the monitoring of accidents using a client server architecture and an interactive GUI.    <br />
    <a href="https://github.com/khaledsabry97/Argus/blob/master/Documents/GP_document.pdf"><strong>Explore Full Documentation »</strong></a>
    <br />
    <br />
    <a href="#IEEE-Research">IEEE Research Paper</a>
    .
    <a href="#ieee-conference-presentation-video">IEEE Presentation</a>
    ·
    <a href="#Demo">View Demo</a>
    ·
    <a href="#System-Architecture">System Architecture</a>
    ·
    <a href="https://github.com/khaledsabry97/Argus/issues">Request Feature</a>
  </p>

<p align="center">
 
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1517.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1518.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1519.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1529.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1566.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1522.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1528.gif?raw=true" width="200" height="200" />
<img src="https://github.com/khaledsabry97/Argus/blob/master/Gif/1568.gif?raw=true" width="200" height="200" />
 </p>

  <h2 id="IEEE-Research">
IEEE Research Paper</h2>


  <p> 
    This paper proposes a framework to detect road accidents in real-time using generic CCTV cameras installed on roads. The framework focuses on how to achieve high performance on congested roads by introducing a new technique called track-compensated frame interpolation (TCFI) for tracking the vehicles, focuses on achieving higher accuracy by introducing a new approach for crash detection called crash estimation algorithm and focuses on how the system will deal with the massive number of CCTV cameras by dropping footages that are highly unlikely to contain an accident at an early stage and implemented the modules based on the pipelining technique. The framework is formed up of four stages; first, vehicles are detected using YOLO neural network, then tracked for several frames using MOSSE tracker, followed by a filtration process based on a new approach of crash estimation; finally, for every vehicle, we process its tracked footage through ViF descriptor then use the output as a feature vector for an SVM model that classifies accidents. The system achieves 93% accuracy with processing time beats all previous systems.
  </p>
  <h4><a href="https://ieeexplore.ieee.org/document/9698968/">
Research Paper On IEEE </h4>
<h5 id="IEEE-Cite">
Citation</h5>

```
K. Sabry and M. Emad, "Road Traffic Accidents Detection Based On Crash Estimation," 2021 17th International Computer Engineering Conference (ICENCO), 2021, pp. 63-68, doi: 10.1109/ICENCO49852.2021.9698968.
  
```

  <h2 id="System-Architecture">
System Architecture
</h2>


<p align="center">
<img src="https://github.com/khaledsabry97/Argus/blob/master/Images/BlockDiagram.png" width="80%">
      </a>
  </p>
 


  <h2 id="Framework-Architecture">
Framework Architecture
</h2>

<p> The framework consists of 4 phases; it starts with a vehicle detection phase using YOLO architecture. The second phase is the vehicle tracking using MOSSE tracker. Then the third phase is a new approach we introduce to detect crash based on crash estimation. Finally, we can consider either what remains after the third phase is a crash or start the fourth phase, crash detection using violent flow descriptor. </p>

<p align="center">
<img src="https://github.com/khaledsabry97/Argus/blob/master/Images/framework.png" width="80%">
      </a>
  </p>





## How to Run Argus

### 1. Prerequisites & Installation
Install the required Python packages from `requirements.txt` (tested on Python 3.12 with `opencv-python`, `PyQt5`, `PyQt5-sip`, `torch`, `numpy`, `scikit-learn`, `scipy`, `pyzmq`, `pygame`, `Pillow`, `matplotlib`, `joblib`, and `threadpoolctl`):
```bash
pip install -r requirements.txt
```
> **Note for Python 3.10+ / newer `scikit-learn`:** `requirements.txt` pins older `numpy==1.17.4` and `scikit-learn==0.22.2.post1` versions. On modern Python (such as 3.12), install current compatible releases (`pip install opencv-python PyQt5 PyQt5-sip torch pyzmq scikit-learn scipy matplotlib pygame Pillow joblib threadpoolctl`). `VIF/vif.py` includes a compatibility shim so the pre-trained `VIF/model-svm1.sav` loads on newer `scikit-learn` versions.

### 2. Start the System Locally
Run all commands from the project root (`RoadAccident/`). Always start the **4 backend services first** (especially `RunMaster.py`, which the GUI queries on startup), wait 2–3 seconds, then launch the **2 client GUIs**.

#### Option A: Windows Command Prompt (`cmd.exe`) — One Copy-Paste Block
Open **Command Prompt (`cmd`)**, `cd` into the project folder, and run:
```bat
start "Argus - Master" cmd /k python RunMaster.py
start "Argus - Detect" cmd /k python RunDetect.py
start "Argus - Tracker" cmd /k python RunTracker.py
start "Argus - Crash" cmd /k python RunCrash.py
timeout /t 3 /nobreak >nul
start "Argus - GUI" cmd /k python RunGui.py
start "Argus - Camera" cmd /k python RunCamera.py
```
To stop everything from CMD when you finish:
```bat
taskkill /FI "WINDOWTITLE eq Argus -*" /T /F
```

#### Option B: Windows PowerShell — One Copy-Paste Block
```powershell
Start-Process python "RunMaster.py"
Start-Process python "RunDetect.py"
Start-Process python "RunTracker.py"
Start-Process python "RunCrash.py"
Start-Sleep -Seconds 3
Start-Process python "RunGui.py"
Start-Process python "RunCamera.py"
```

#### Option C: Single Git Bash Terminal (Windows)
```bash
python RunMaster.py &
python RunDetect.py &
python RunTracker.py &
python RunCrash.py &
sleep 3
python RunGui.py &
python RunCamera.py &
```
To stop all background processes started in the same Git Bash session:
```bash
kill %1 %2 %3 %4 %5 %6
```

#### Option D: 6 Separate Terminals (Manual)
Open 6 terminals in the project root and run one command in each, in this order:
1. `python RunMaster.py` (port `10000`)
2. `python RunDetect.py` (port `10002`)
3. `python RunTracker.py` (port `10004`)
4. `python RunCrash.py` (port `10008`)
5. `python RunGui.py` (port `10010` — **Argus - User Interface**)
6. `python RunCamera.py` (**Argus - Camera Node**)

> If you see `zmq.error.ZMQError: Address in use`, an earlier instance is already running on ports `10000`, `10002`, `10004`, `10008`, or `10010`. Stop those existing Python processes before restarting.

---

## Architecture & Process Details (How to Explain Argus to Anyone)

Argus splits work across **6 independent processes** connected via **ZeroMQ (`pyzmq`)** TCP sockets on `127.0.0.1` (defined in `System/Data/CONSTANTS.py`), so each stage can run on the same laptop or on separate servers.

| Process | Port | Role & Key Files | How to Explain It Simply |
| --- | --- | --- | --- |
| `RunCamera.py` | Connects to `10000` | PyQt5 camera client (`System/CameraNode.py`) | **Simulated CCTV camera:** picks a video, resizes frames to `480×360`, and streams 30-frame clips (sliding every 15 frames) to the Master server. |
| `RunMaster.py` | `10000` | Central coordinator & SQLite storage (`System/Functions/Master.py`, `System/Database/DatabaseThread.py`, `System/Database/Argus_DB.db`) | **Traffic controller & storage:** saves incoming video chunks into `saved_frames_vid/`, forwards batches through the pipeline, records confirmed crashes in `Argus_DB.db`, builds annotated clips in `saved_crash_vid/`, and notifies the GUI. |
| `RunDetect.py` | `10002` | Stage 1 — Vehicle detection (`System/Functions/Detection.py`, `boxes/yoloFiles.py`, `Car_Detection/`) | **Vehicle finder:** identifies cars/vehicles in the first frame of each 30-frame window (reads pre-saved YOLO boxes from `boxes/*.txt` when `Work_Detect_Files = True`, or runs YOLOv3 when enabled). |
| `RunTracker.py` | `10004` | Stage 2 — Multi-object tracking (`System/Functions/Tracking.py`, `Mosse_Tracker/TrackerManager.py`, `Mosse_Tracker/Mosse.py`) | **Motion tracker:** follows each detected vehicle across all 30 frames using MOSSE correlation filters + TCFI (`Work_Tracker_Interpolation = True`) to skip redundant updates on stopped vehicles and estimate future positions. |
| `RunCrash.py` | `10008` | Stages 3 & 4 — Crash Estimation + ViF/SVM (`System/Functions/Crashing.py`, `VIF/vif.py`, `VIF/HornSchunck.py`, `VIF/model-svm1.sav`) | **Accident judge:** first filters out non-colliding vehicles using speed and trajectory deviation (Crash Estimation), then verifies candidate collisions using Horn–Schunck optical flow + Violent Flow (ViF) histograms classified by a trained linear SVM. |
| `RunGui.py` | `10010` | PyQt5 control-room dashboard (`UI/siren.mp3`, `System/Controller/JsonEncoder.py`) | **Operator dashboard:** displays the 10 most recent crashes, filters history by date/time/city/district, sounds a siren and highlights live alerts in green, and plays saved crash clips on double-click. |

### End-to-End Data Flow (30-Second Summary)
1. **Ingest:** `RunCamera.py` → sends 30 frames to `RunMaster.py` (`10000`).
2. **Stage 1 (Detect):** `RunMaster.py` saves the chunk → sends to `RunDetect.py` (`10002`) to get vehicle bounding boxes.
3. **Stage 2 (Track):** `RunDetect.py` → sends frames + boxes to `RunTracker.py` (`10004`) to track vehicles and predict trajectories.
4. **Stages 3 & 4 (Filter + Classify):** `RunTracker.py` → sends trackers to `RunCrash.py` (`10008`) for Crash Estimation + ViF/SVM classification.
5. **Alert & Review:** `RunCrash.py` → reports crash coordinates back to `RunMaster.py` (`10000`), which logs the crash in `Argus_DB.db`, renders the `"Crash!"` clip in `saved_crash_vid/`, and pushes a live alert to `RunGui.py` (`10010`).

---

## How to Showcase the Demo (Step-by-Step)

Place **Argus - User Interface** (`RunGui.py`) and **Argus - Camera Node** (`RunCamera.py`) side by side on your screen and unmute your speakers for the alert siren.

1. **Explore the Monitoring Dashboard (`Argus - User Interface`)**
   - On startup, the dashboard loads the 10 most recent records from `System/Database/Argus_DB.db` (`Recent` button).
   - **Test Search Filtering:** Set **Date From** `01/01/2021`, **Date To** `08/01/2021`, **Time From** `00:00`, **Time To** `23:59`, and optionally **City** `Shibin El Kom`, then click **Search**. Click **Recent** to return to the latest 10 records.
   - *(Note: Pre-populated `2021` sample rows in `Argus_DB.db` do not have saved `.avi` clips in `saved_crash_vid/` yet, so they display placeholder icons until you process a video live below.)*

2. **Load a Sample Camera Video (`Argus - Camera Node`)**
   - Click **Select video** (or drag and drop a file onto the **Select video** button) and choose a crash-triggering `.mp4` inside `videos/`, such as `videos/1528.mp4`, `videos/1566.mp4`, `videos/1533.mp4`, or `videos/1506.mp4`. *(Other sample videos like `1521.mp4`, `1508.mp4`, `1558.mp4`, `1559.mp4`, `1561.mp4`, `1562.mp4`, and `1600.mp4` do not trigger a crash alert under the default thresholds, so they are useful to demonstrate non-crash filtering.)*
   - Click the preview area anytime to preview the raw video (press `q` in the OpenCV window to close the preview).

3. **Run Real-Time Detection & Trigger Live Alert**
   - Click **Process** in **Argus - Camera Node**.
   - A raw video preview opens (`press q` to close it while backend processing continues). Frames stream through `Master` → `Detection` → `Tracking` → `Crashing`.
   - When the collision is detected (around frame `120` in `videos/1528.mp4`), **Argus - User Interface** automatically:
     - Prepends a **green-highlighted row** at the top with a captured crash thumbnail, city/district metadata, and timestamp.
     - Plays the **siren alert** (`UI/siren.mp3`).

4. **Review the Annotated Crash Clip**
   - **Double-click the new green row** in **Argus - User Interface** to open the saved clip from `saved_crash_vid/` with a **red `"Crash!"` bounding box** over the colliding vehicles (press `q` to close playback).
   - Behind the scenes, `DatabaseThread` stitches surrounding frame chunks (`PRE_FRAMES_NO = 2` before and `NEXT_FRAMES_NO = 2` after) so operators see both pre-crash and post-crash context.

### Quick CLI Pipeline Verification (Without GUI)
To verify the detection → MOSSE tracking → crash estimation → ViF/SVM pipeline directly in the terminal on `videos/1528.mp4`:
```bash
python -c "import cv2; from boxes.yoloFiles import loadFile; from System.Functions.Detection import Detection; from System.Functions.Tracking import Tracking; from System.Functions.Crashing import Crashing; from VIF.vif import VIF; boxes = loadFile('videos/1528.mp4'); cap = cv2.VideoCapture('videos/1528.mp4'); all_f = []; [all_f.append(cv2.resize(r[1], (480, 360))) for r in iter(cap.read, (False, None))]; cap.release(); d = Detection(None); t = Tracking(); c = Crashing(VIF()); [print('start', s, 'res:', c.crash(all_f[s:s+30], t.track(all_f[s:s+30], d.detect(all_f[s:s+30], 480, 360, True, boxes[s], True, True), 480, 360))) for s in range(0, len(all_f)-30, 15)]"
```
Expected crash detection output includes `start 120 res: [176, 87, 264, 168]`.

---

## CCTV Camera Support (Live Streams vs. Local Demo)

- **Distributed Design:** `CameraNode` (`System/CameraNode.py`) streams frames over ZeroMQ to `Master` (`MASTERIP:MASTERPORT` in `System/Data/CONSTANTS.py`), so camera clients and backend nodes can run on separate machines on the same network by updating the IP constants (`MASTERIP`, `DETECTIP`, `TRACKIP`, `CRASHIP`, `GUIIP`).
- **Out-of-the-Box Demo Mode:** By default, `RunCamera.py` only reads **numbered local video files** from `videos/` (it parses the filename stem as an integer `camera_id`, opens `videos/<id>.mp4`, and with `Work_Detect_Files = True` reads pre-computed vehicle detections from `boxes/<id>.txt`).
- **What Is Needed for a Live CCTV / RTSP / Webcam Feed:** Live camera streams are **not** plug-and-play in the default demo UI without two updates:
  1. **Video source:** `CameraNode` uses `cv2.VideoCapture(self.file_path)`, which in OpenCV supports RTSP URLs (`"rtsp://user:pass@ip:port/..."`) or webcam indices (`0`), but `RunCamera.py` currently forces a local numbered file path (`'videos/' + str(video_id) + '.mp4'`). You would need to pass the RTSP URL / camera index directly to `CameraNode(..., files=False)` instead of using `RunCamera.py`'s file picker.
  2. **Live vehicle detection:** Set `Work_Detect_Files = False` in `System/Data/CONSTANTS.py`, provide YOLOv3 weights (`yolov3.weights`, not included in this repository), and enable the YOLO model initialization in `System/Functions/Detection.py` / `System/Controller/JsonDecoder.py` so vehicles are detected on live frames instead of read from `boxes/*.txt`.

## How to Configure used modules in Project
As the project has different settings there are hyper-parameter you need to configure to use the module you actually want. Go to file called "Constants.py" in "Argus/System/Data/Constants.py"

 <details>
  <summary><b>In Detection Module</b></summary>
   <ul>
    <li> Work_Detect_Files : True if you want to use already saved vehicles detected in the videos provided in project instead of using YOLO architecture</li>
     </ul>
         </details>
         
 <details>
  <summary><b>In Tracking Module</b></summary>
  <ul>
    <li> Work_Tracker_Type_Mosse : True if you want to use Mosse Tracker instead of Dlib Tracker </li>
    <li> Work_Tracker_Interpolation : True if you want to use track-compensated frame interpolation (TCFI) instead of normal tracking algorithm
 </li>
    </ul>
         </details>
         
         
 <details>
  <summary><b>In Crash Module</b></summary>
   <ul>
    <li> Work_Crash_Estimation_Only : True if you want to use Crash Estimation Module Only, instead of following the Crash Estimation Module with ViF Descripton</li>
     </ul>
         </details>


## IEEE Conference Presentation Video
<p align="center" id="IEEE-Presentation">
   <a href="https://www.youtube.com/watch?v=rm5pcUggZzs">
<img src="https://img.youtube.com/vi/rm5pcUggZzs/maxresdefault.jpg" width="50%">
      </a>
  </p>

## Trailers
#### Trailer 1
The trailer gives a light on the problem so the audience can start thinking about it.
The trailer captures the audience's mind and the audience will ask themselves....
What is ARGUS?
How will it help to save people's lives?
<p align="center">
   <a href="https://www.youtube.com/watch?v=8GmcOIeVAp4">
<img src="https://img.youtube.com/vi/8GmcOIeVAp4/maxresdefault.jpg" width="50%">
      </a>
  </p>
  

#### Trailer 2 (Main Trailer)
The trailer discusses the problem of road crashes and how argus will help to solve this problem
<p align="center">
  
   <a href="https://www.youtube.com/watch?v=nHsk8bgKjX0">
<img src="https://img.youtube.com/vi/nHsk8bgKjX0/maxresdefault.jpg" width="50%">
      </a>
  </p>


  <h2 id="Demo">
Demo
</h2>

#### Explaination
Explaining in Arabic how to test a video in Argus
<p align="center">
   <a href="https://www.youtube.com/watch?v=92DqypG8TKY">
<img src="https://img.youtube.com/vi/92DqypG8TKY/maxresdefault.jpg" width="50%">
      </a>
  </p>
  
#### Output
The video shows a compilation of road crashes which is the output of the system

<p align="center">
   <a href="https://www.youtube.com/watch?v=R74K5aWLSLk">
<img src="https://img.youtube.com/vi/R74K5aWLSLk/maxresdefault.jpg" width="50%">
      </a>
  </p>




  

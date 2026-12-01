import json
import threading
from time import time

import cv2
# from Car_Detection_TF.yolo import YOLO
from System.Controller.JsonEncoder import JsonEncoder
from System.Data.CONSTANTS import *
from System.Functions.Crashing import Crashing
from System.Functions.Detection import Detection
from System.Functions.Master import Master
from System.Functions.Tracking import Tracking
from System.NodeType import NodeType
from VIF.vif import VIF


class JsonDecoder(threading.Thread):

    def __init__(self, type=None, read_file=False, tf=False):
        threading.Thread.__init__(self)
        self.sender_encode = JsonEncoder()
        self.yolo = None
        self.read_file = read_file
        self.tf = tf
        self.table = {}
        self.detection = Detection(self.yolo)
        self.vif = None
        if NodeType.Crashing == type:
            self.vif = VIF()

    def run(self,message):
        self.decode(message)


    def decode(self,msg):
        func = msg[FUNCTION]

        if func == FEED:    #1st step: recieve feed from cctv camera
            camera_id = msg[CAMERA_ID]
            starting_frame_id = msg[STARTING_FRAME_ID]
            frames = msg[FRAMES]
            frame_width = msg[FRAME_WIDTH]
            frame_height = msg[FRAME_HEIGHT]
            read_file = msg[READ_FILE]
            boxes_file = msg[BOXES]
            city =msg[CITY]
            district_no = msg[DISTRICT]

            self.feed(camera_id, starting_frame_id, frames, frame_width, frame_height, read_file, boxes_file,city,district_no)

        elif func == DETECT:    #2nd step: detect cars in the first frame
            camera_id = msg[CAMERA_ID]
            starting_frame_id = msg[STARTING_FRAME_ID]
            frames = msg[FRAMES]
            frame_width = msg[FRAME_WIDTH]
            frame_height = msg[FRAME_HEIGHT]
            read_file = msg[READ_FILE]
            boxes_file = msg[BOXES]
            city =msg[CITY]
            district_no = msg[DISTRICT]

            self.detect(camera_id,starting_frame_id,frames,frame_width,frame_height,read_file,boxes_file,city,district_no)


        elif(func == TRACK):    #3rd step: track given cars in the first frame over the next 29 frames
            camera_id = msg[CAMERA_ID]
            starting_frame_id = msg[STARTING_FRAME_ID]
            frames = msg[FRAMES]
            frame_width = msg[FRAME_WIDTH]
            frame_height = msg[FRAME_HEIGHT]
            boxes = msg[BOXES]
            city =msg[CITY]
            district_no = msg[DISTRICT]
            start_detect_time = msg[START_DETECT_TIME]
            end_detect_time = msg[END_DETECT_TIME]
            detector_mode = msg.get(DETECTOR_MODE, "Unknown")

            self.track(camera_id,starting_frame_id,frames,frame_width,frame_height,boxes,start_detect_time,end_detect_time,city,district_no,detector_mode)

        elif func == CRASH: #4th step: check if any car did a crash or not
            camera_id = msg[CAMERA_ID]
            starting_frame_id = msg[STARTING_FRAME_ID]
            frames = msg[FRAMES]
            trackers = msg[TRACKERS]
            city =msg[CITY]
            district_no = msg[DISTRICT]
            start_detect_time = msg[START_DETECT_TIME]
            end_detect_time = msg[END_DETECT_TIME]
            start_track_time = msg[START_TRACK_TIME]
            end_track_time = msg[END_TRACK_TIME]
            detector_mode = msg.get(DETECTOR_MODE, "Unknown")

            self.crash(camera_id,starting_frame_id,frames,trackers,start_detect_time,end_detect_time,start_track_time,end_track_time,city,district_no,detector_mode)

        elif func == RESULT:    #5th step: send the result to the master to send notification and save accident or send and save none if not an accident
            camera_id = msg[CAMERA_ID]
            starting_frame_id = msg[STARTING_FRAME_ID]
            crash_dimentions = msg[CRASH_DIMENTIONS]
            city =msg[CITY]
            district_no = msg[DISTRICT]
            telemetry = msg.get(TELEMETRY)

            self.result(camera_id,starting_frame_id,crash_dimentions,city,district_no,telemetry)

        elif func == SEARCH:
            start_date = msg[START_DATE]
            end_date = msg[END_DATE]
            start_time = msg[START_TIME]
            end_time = msg[END_TIME]
            city =msg[CITY]
            district = msg[DISTRICT]
            self.query(start_date,end_date,start_time,end_time,city,district)
        elif func == REQ_VIDEO:
            camera_id = msg[CAMERA_ID]
            starting_frame_id = msg[STARTING_FRAME_ID]
            self.reqVideo(camera_id,starting_frame_id)

        elif func == RECENT_CRASHES:
            self.sendRecentCrashes()

        elif func == ZONE_STATS:
            self.sendZoneStats()


    def feed(self,camera_id,starting_frame_id,frames,frame_width,frame_height,read_file,boxes_file,city,district_no):
        master = Master()

        master.saveFrames(camera_id, starting_frame_id, frames, frame_width, frame_height)
        self.sender_encode.detect(camera_id, starting_frame_id, frames, frame_width, frame_height, read_file,
                                  boxes_file,city,district_no)

    def detect(self,camera_id,starting_frame_id,frames,frame_width,frame_height,read_file,boxes_file,city,district_no):
        start_detect_time = time()
        use_file = bool(read_file and boxes_file is not None)
        boxes = self.detection.detect(frames, frame_width, frame_height, read_file, boxes_file, use_file, self.tf)
        detector_mode = getattr(self.detection, "last_mode", "Motion Detector")

        self.printLog("Detect",camera_id,start_detect_time,starting_frame_id+len(frames))
        self.sender_encode.track(camera_id, starting_frame_id, frames, boxes, frame_width, frame_height,start_detect_time,city,district_no,detector_mode=detector_mode)


    def track(self,camera_id,starting_frame_id,frames,frame_width,frame_height,boxes,start_detect_time,end_detect_time,city,district_no,detector_mode="Unknown"):
        start_track_time = time()
        track = Tracking()
        trackers = track.track(frames, boxes, frame_width, frame_height)
        self.printLog("Track",camera_id,start_track_time,starting_frame_id+len(frames))

        self.sender_encode.crash(camera_id, starting_frame_id, frames, trackers, start_detect_time, end_detect_time,start_track_time,city,district_no,detector_mode=detector_mode)


    def crash(self,camera_id,starting_frame_id,frames,trackers,start_detect_time,end_detect_time,start_track_time,end_track_time,city,district_no,detector_mode="Unknown"):
        if self.vif == None:
            self.vif = VIF()

        start_crash_time = time()
        crashing = Crashing(self.vif)
        crash_dimentions = crashing.crash(frames, trackers)
        self.printLog("Crash",camera_id,start_crash_time,starting_frame_id+len(frames))

        tracked_boxes = []
        for tr in trackers:
            try:
                pos = tr.getTrackerPosition()
                try:
                    spd = round(float(tr.getMaxSpeed()), 1)
                except Exception:
                    spd = 0.0
                tracked_boxes.append([int(tr.tracker_id), int(pos[0]), int(pos[1]), int(pos[2]), int(pos[3]), spd])
            except Exception:
                pass
        preview_jpg = None
        if frames:
            sample_frame = frames[min(len(frames) - 1, len(frames) // 2)]
            ok, buf = cv2.imencode(".jpg", sample_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
            if ok:
                preview_jpg = buf.tobytes()

        telemetry = {
            VEHICLE_COUNT: len(tracked_boxes),
            DETECTED_BOXES: tracked_boxes,
            DETECTOR_MODE: detector_mode,
            PROCESSING_MS: round((time() - start_detect_time) * 1000.0, 1),
            PREVIEW_JPG: preview_jpg,
        }

        self.sender_encode.result(camera_id, starting_frame_id, crash_dimentions, start_detect_time, end_detect_time,start_track_time, end_track_time, start_crash_time,city,district_no,telemetry=telemetry)

    def result(self, camera_id, starting_frame_id, crash_dimentions,city,district_no,telemetry=None):
        master = Master()
        master.checkResult(camera_id, starting_frame_id, crash_dimentions,city,district_no,telemetry=telemetry)


    def query(self,start_date,end_date,start_time,end_time,city,district):
         master = Master()
         master.executeQuery(start_date,end_date,start_time,end_time,city,district)

    def reqVideo(self, camera_id, starting_frame_id):
        master = Master()
        master.sendVideoToGUI(camera_id,starting_frame_id)

    def sendRecentCrashes(self):
        master = Master()
        master.sendRecentCrashesToGUI()

    def sendZoneStats(self):
        master = Master()
        master.sendZoneStatsToGUI()


    def printLog(self,Module,camera_id,starting_time,number_of_frames):
        if camera_id not in self.table or self.table[camera_id][0] > number_of_frames:
            self.table[camera_id] = [number_of_frames, 0]
        self.table[camera_id][0] = number_of_frames
        self.table[camera_id][1] += time() - starting_time
        print("AVG "+Module+" Time " + str(camera_id) + " : " + str(
            self.table[camera_id][1] / (number_of_frames) ))
        print("Total "+Module+" Time " + str(camera_id) + " : " + str(self.table[camera_id][1]))
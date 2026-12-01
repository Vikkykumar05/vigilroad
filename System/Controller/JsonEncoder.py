import json
import pickle as pickle
from time import time

from System.Connections.SenderController import SenderController
from System.Data.CONSTANTS import *


class JsonEncoder:

    def __init__(self):
       pass


    def send(self,ip,port,json,use_treading = True, timeout_ms=10000):
        thread = SenderController(ip,port,json, timeout_ms=timeout_ms)
        if use_treading:
            thread.start()
        else:
            thread.run()

    def feed(self,camera_id,starting_frame_id,frames,frame_width,frame_height,read_file,boxes,city,district_no):
        func = FEED
        sendingMsg = {FUNCTION:func,
                      CAMERA_ID:camera_id,
                      STARTING_FRAME_ID:starting_frame_id,
                      FRAMES:frames,
                      FRAME_WIDTH:frame_width,
                      FRAME_HEIGHT:frame_height,
                      READ_FILE:read_file,
                      BOXES:boxes,
                      CITY:city,
                      DISTRICT:district_no}

        self.send(MASTERIP,MASTERPORT,sendingMsg,False)

    def detect(self,camera_id,starting_frame_id,frames,frame_width,frame_height,read_file,boxes_file,city,district_no):
        func = DETECT
        sendingMsg = {FUNCTION:func,
                      CAMERA_ID:camera_id,
                      STARTING_FRAME_ID:starting_frame_id,
                      FRAMES:frames,
                      FRAME_WIDTH:frame_width,
                      FRAME_HEIGHT:frame_height,
                      READ_FILE:read_file,
                      BOXES:boxes_file,
                      CITY:city,
                      DISTRICT: district_no}

        self.send(DETECTIP, DETECTPORT, sendingMsg)

    def track(self,camera_id, starting_frame_id, frames, boxes,frame_width,frame_height,start_detect_time,city,district_no, detector_mode="Unknown"):
        func = TRACK
        sendingMsg = {FUNCTION: func,
                      CAMERA_ID: camera_id,
                      STARTING_FRAME_ID: starting_frame_id,
                      FRAMES: frames,
                      BOXES: boxes,
                      CITY: city,
                      DISTRICT: district_no,
                      DETECTOR_MODE: detector_mode,
                      FRAME_WIDTH:frame_width,
                      FRAME_HEIGHT:frame_height,
                      START_DETECT_TIME:start_detect_time,
                      END_DETECT_TIME:time()}

        self.send(TRACKIP, TRACKPORT, sendingMsg)

    def crash(self,camera_id, starting_frame_id, frames, trackers,start_detect_time,end_detect_time,start_track_time,city,district_no, detector_mode="Unknown"):
        func = CRASH
        sendingMsg = {FUNCTION: func,
                      CAMERA_ID: camera_id,
                      STARTING_FRAME_ID: starting_frame_id,
                      FRAMES: frames,
                      TRACKERS: trackers,
                      CITY: city,
                      DISTRICT: district_no,
                      DETECTOR_MODE: detector_mode,
                      START_DETECT_TIME: start_detect_time,
                      END_DETECT_TIME: end_detect_time,
                      START_TRACK_TIME: start_track_time,
                      END_TRACK_TIME: time()}

        # jsons = json.dumps(sendingMsg)
        self.send(CRASHIP, CRASHPORT, sendingMsg)


    def result(self,camera_id,starting_frame_id,crash_dimentions,start_detect_time,end_detect_time,start_track_time,end_track_time,start_crash_time,city,district_no, telemetry=None):
        func = RESULT
        end_crash_time = time()
        sendingMsg = {FUNCTION: func,
                      CAMERA_ID: camera_id,
                      STARTING_FRAME_ID: starting_frame_id,
                      CRASH_DIMENTIONS: crash_dimentions,
                      CITY: city,
                      DISTRICT: district_no,
                      START_DETECT_TIME:start_detect_time,
                      END_DETECT_TIME:end_detect_time,
                      START_TRACK_TIME:start_track_time,
                      END_TRACK_TIME:end_track_time,
                      START_CRASH_TIME:start_crash_time,
                      END_CRASH_TIME:end_crash_time,
                      TELEMETRY: telemetry}

        self.send(MASTERIP, MASTERPORT, sendingMsg)


    # def feed(self,camera_id,starting_frame_id,frames,frame_width,frame_height,read_file,boxes_file):
    #     func = DETECT
    #     sendingMsg = {FUNCTION:func,
    #                   CAMERA_ID:camera_id,
    #                   STARTING_FRAME_ID:starting_frame_id,
    #                   FRAMES:frames,
    #                   FRAME_WIDTH:frame_width,
    #                   FRAME_HEIGHT:frame_height,
    #                   READ_FILE:read_file,
    #                   BOXES:boxes_file}
    #
    #     self.send(MASTERIP, MASTERPORT, sendingMsg)

    def requestData(self, start_date, end_date, start_time, end_time, city, district):
        func = SEARCH
        sendingMsg = {FUNCTION: func,
                      START_DATE: start_date,
                      END_DATE: end_date,
                      START_TIME: start_time,
                      END_TIME: end_time,
                      CITY: city,
                      DISTRICT: district}

        self.send(MASTERIP, MASTERPORT, sendingMsg)

    def replyQuery(self,list_of_crashes):
        func = REP_QUERY
        sendingMsg = {FUNCTION: func,
                      LIST_OF_CRASHES: list_of_crashes}

        self.send(GUIIP, GUIPORT, sendingMsg) #change the address later
    def requestVideo(self, camera_id, starting_frame_id):
        func = REQ_VIDEO
        sendingMsg = {FUNCTION: func,
                      CAMERA_ID: camera_id,
                      STARTING_FRAME_ID: starting_frame_id}

        self.send(MASTERIP, MASTERPORT, sendingMsg)


    def replyVideo(self,frames):
        func = REP_VIDEO
        sendingMsg = {FUNCTION:func,
                      FRAMES:frames}

        self.send(GUIIP,GUIPORT,sendingMsg)


    def sendNotification(self,camera_id,frame_id,city,district,crash_time,crash_pic,crash_dimensions=None,alert_photo_path=None,email_status=None):
        func = NOTIFICATION
        sendingMsg = {FUNCTION:func,
            CAMERA_ID: camera_id,
            STARTING_FRAME_ID: frame_id,
            CITY: city,
            DISTRICT: district,
            CRASH_TIME: crash_time,
            CRASH_PIC: crash_pic,
            CRASH_DIMENTIONS: crash_dimensions or [],
            ALERT_PHOTO_PATH: alert_photo_path,
            EMAIL_STATUS: email_status,
        }
        self.send(GUIIP, GUIPORT, sendingMsg, timeout_ms=2500) #change the address later

    def sendTelemetry(self, payload):
        msg = dict(payload or {})
        msg[FUNCTION] = TELEMETRY
        self.send(GUIIP, GUIPORT, msg, timeout_ms=1500)

    def getZoneStats(self):
        self.send(MASTERIP, MASTERPORT, {FUNCTION: ZONE_STATS}, timeout_ms=10000)

    def replyZoneStats(self, stats_list, locations_map):
        sendingMsg = {
            FUNCTION: REP_ZONE_STATS,
            STATS_LIST: stats_list,
            LOCATIONS_MAP: locations_map,
        }
        self.send(GUIIP, GUIPORT, sendingMsg, timeout_ms=5000)

    def getRecentCrashes(self,):
        func = RECENT_CRASHES
        sendingMsg = {FUNCTION: func}
        print("send recent crashes")
        self.send(MASTERIP, MASTERPORT, sendingMsg)

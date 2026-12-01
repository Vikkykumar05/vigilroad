import os
import re

import cv2
import numpy as np
from datetime import datetime, timezone

from System.Alerts.EmailNotifier import EmailNotifier
from System.Controller.JsonEncoder import JsonEncoder
from System.Data.CONSTANTS import *
from System.Database.DatabaseConnection import DatabaseConnection


class Master:
    _email_notifier = EmailNotifier()

    def __init__(self):
        self.database = DatabaseConnection()
        self.email_notifier = Master._email_notifier


    def saveFrames(self,camera_id,starting_frame_id,frames,frame_width,frame_height):
        self.write(camera_id,frames,starting_frame_id,frame_width,frame_height,False)
        self.database.insertSavedFramesVid(camera_id,starting_frame_id)



    def write(self,camera_id,frames,starting_frame_id,frame_width,frame_height,is_crash = False ):
        if is_crash:
            folder = "saved_crash_vid"
        else:
            folder = "saved_frames_vid"

        file_path = './'+folder+'/' +"(" + str(camera_id) + ") " + str(starting_frame_id) + '.avi'
        if (not os.path.exists(folder)):
            os.makedirs(folder)
        out = cv2.VideoWriter(file_path, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'), 30, (frame_width, frame_height))

        size = len(frames)
        for i in range(size):
            out.write(frames[i])
        print("camera_id_"+str(camera_id)+"_" + str(starting_frame_id) + folder+" saved!" + str(size))
        out.release()

    def getVideoFrames(self,camera_id,frame_id,is_crash = False):
        folder = "saved_frames_vid"
        if is_crash:
            folder = "saved_crash_vid"

        file_path = './'+folder+'/' + "(" + str(camera_id) + ") " + str(frame_id) + '.avi'
        cap = cv2.VideoCapture(file_path)

        frames = []

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()
        return frames



    def recordCrash(self,camera_id,starting_frame_id,crash_dimensions):

        new_frames = []
        from_no_of_times = PRE_FRAMES_NO

        while from_no_of_times >= 0:
            last_frames = from_no_of_times * 30
            new_frames_id = starting_frame_id - last_frames
            if new_frames_id > 0:
                new_frames.extend(self.getVideoFrames(camera_id,new_frames_id,False))
                if len(new_frames) > 0:
                    frame_width = len(new_frames[0][0])
                    frame_height = len(new_frames[0])

            from_no_of_times -=1

        if len(new_frames) == 0:
            return 0


        xmin = crash_dimensions[0]
        ymin = crash_dimensions[1]
        xmax = crash_dimensions[2]
        ymax = crash_dimensions[3]
        #
        # if len(new_frames) >= 90:
        #     for i in range(len(new_frames) - 90, len(new_frames) - 60, 8):
        #         fill = -1
        #         cv2.rectangle(new_frames[i], (xmin, ymin), (xmax, ymax), (0, 0, 255), fill)
        #         cv2.putText(new_frames[i], "Crash!", (12, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 4)
        if len(new_frames) > 60:
            no_of_frames = 3
        elif len(new_frames) > 30:
            no_of_frames = 2
        else:
            no_of_frames =1

        if len(new_frames) >= 60:
            for i in range(len(new_frames)-60, len(new_frames)-30,6):
                fill = -1
                cv2.rectangle(new_frames[i], (xmin, ymin), (xmax, ymax), (0, 0, 255), fill)
                # cv2.rectangle(new_frames[i], (xmin, ymin), (xmax, ymax), (0, 0, 255), 1)

                cv2.putText(new_frames[i], "Crash!", (12, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 4)
            no_of_frames = 3
        for i in range(len(new_frames)-30,len(new_frames),1):
            if i %2 == 0:
                fill = -1
            else:
                fill = 2
            cv2.rectangle(new_frames[i], (xmin,ymin), (xmax,ymax), (0,0,255),fill)
            # cv2.rectangle(new_frames[i], (xmin,ymin), (xmax,ymax), (0,0,255),1)

            cv2.putText(new_frames[i], "Crash!", (12,  40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,0,255), 4)

        self.write(camera_id, new_frames, starting_frame_id, frame_width, frame_height, True)
        return no_of_frames

    def checkResult(self,camera_id,starting_frame_id,crash_dimentions,city,district_no,telemetry=None):
        if telemetry is not None:
            payload = dict(telemetry)
            payload.update({
                CAMERA_ID: camera_id,
                STARTING_FRAME_ID: starting_frame_id,
                CITY: city,
                DISTRICT: district_no,
                CRASH_DIMENTIONS: crash_dimentions or [],
            })
            JsonEncoder().sendTelemetry(payload)

        if len(crash_dimentions) == 0:
            return
        print("Sending Crash Has occured...")
        no_of_from_no = self.recordCrash(camera_id,starting_frame_id,crash_dimentions)
        self.database.insertCrashFramesVid(camera_id,starting_frame_id,PRE_FRAMES_NO+1,city,district_no)
        self.sendNotification(camera_id,starting_frame_id,city,district_no,crash_dimentions)
        self.sendZoneStatsToGUI()

    def _alertPhotoPath(self, camera_id, starting_frame_id):
        return os.path.join("saved_crash_photos", f"({camera_id})_{starting_frame_id}.jpg")

    def createAlertPhoto(self, camera_id, starting_frame_id, crash_dimensions, city, district_no, timestamp):
        frames = self.getVideoFrames(camera_id, starting_frame_id, False)
        if not frames:
            frames = self.getVideoFrames(camera_id, starting_frame_id, True)
        if not frames:
            return None, None

        frame = frames[min(len(frames) - 1, len(frames) // 2)].copy()
        h, w = frame.shape[:2]

        if crash_dimensions and len(crash_dimensions) == 4:
            xmin, ymin, xmax, ymax = [int(v) for v in crash_dimensions]
            cv2.rectangle(frame, (xmin, ymin), (xmax, ymax), (0, 0, 255), 3)
            label_y = max(24, ymin - 8)
            cv2.rectangle(frame, (xmin, max(0, label_y - 20)), (min(w, xmin + 175), label_y + 4), (0, 0, 220), -1)
            cv2.putText(frame, "CRASH DETECTED", (xmin + 4, label_y - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)

        top_bar = np.zeros((32, w, 3), dtype=np.uint8)
        top_bar[:] = (15, 23, 42)
        cv2.putText(
            top_bar,
            f"VigilRoad ALERT | CAM #{camera_id} | Frame #{starting_frame_id}",
            (10, 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (56, 189, 248),
            1,
            cv2.LINE_AA,
        )

        bot_bar = np.zeros((42, w, 3), dtype=np.uint8)
        bot_bar[:] = (15, 23, 42)
        box_txt = f"Box: {list(map(int, crash_dimensions))}" if crash_dimensions else "Box: N/A"
        cv2.putText(
            bot_bar,
            f"Location: {city}, {district_no}",
            (10, 17),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (248, 250, 252),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            bot_bar,
            f"{box_txt} | {timestamp} UTC",
            (10, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (203, 213, 225),
            1,
            cv2.LINE_AA,
        )

        annotated = np.vstack([top_bar, frame, bot_bar])
        os.makedirs("saved_crash_photos", exist_ok=True)
        photo_path = self._alertPhotoPath(camera_id, starting_frame_id)
        cv2.imwrite(photo_path, annotated)
        return annotated, os.path.abspath(photo_path)

    def sendNotification(self,camera_id,starting_frame_id,city,district_no,crash_dimentions=None):
        jsonEncoder = JsonEncoder()
        now_utc = datetime.now(timezone.utc)
        date = now_utc.strftime("%Y-%m-%d %H:%M:%S")
        crash_pic, photo_path = self.createAlertPhoto(
            camera_id, starting_frame_id, crash_dimentions, city, district_no, date
        )
        if crash_pic is None:
            crash_pic = self.getCrashPhoto(camera_id, starting_frame_id)

        cfg = self.email_notifier.load_config()
        recips, matched_rule = self.email_notifier.resolve_recipients(city, district_no, cfg=cfg)
        if not cfg.get("enabled"):
            email_status = "Email trigger OFF"
        elif not recips:
            email_status = "No zone/global recipients"
        else:
            email_status = f"Queued -> {', '.join(recips[:2])}{'...' if len(recips) > 2 else ''} ({matched_rule})"
            self.email_notifier.notify_crash_async(
                camera_id,
                starting_frame_id,
                city,
                district_no,
                date,
                crash_dimensions=crash_dimentions,
                photo_path=photo_path,
            )

        jsonEncoder.sendNotification(
            camera_id,
            starting_frame_id,
            city,
            district_no,
            date,
            crash_pic,
            crash_dimentions,
            photo_path,
            email_status=email_status,
        )

    def executeQuery(self, start_date, end_date, start_time, end_time, city, district):
        dic_of_query = {}
        start_date_array = re.split(r'[/-]', start_date.strip())
        if len(start_date_array) != 3:
            self.replyQuery([])
            return

        if len(start_date_array[0]) < 2:
            start_date_array[0] = "0" + start_date_array[0]
        if len(start_date_array[1]) < 2:
            start_date_array[1] = "0" + start_date_array[1]

        start_date = start_date_array[2] + "-" + start_date_array[1] + "-" + start_date_array[0]

        end_date_array = re.split(r'[/-]', end_date.strip())
        if len(end_date_array) != 3:
            self.replyQuery([])
            return

        if len(end_date_array[0]) < 2:
            end_date_array[0] = "0" + end_date_array[0]
        if len(end_date_array[1]) < 2:
            end_date_array[1] = "0" + end_date_array[1]

        end_date = end_date_array[2] + "-" + end_date_array[1] + "-" + end_date_array[0]

        start_time_array = start_time.strip().split(":")
        if len(start_time_array[0]) < 2:
            start_time_array[0] = "0" + start_time_array[0]
        if len(start_time_array[1]) < 2:
            start_time_array[1] = "0" + start_time_array[1]

        end_time_array = end_time.strip().split(":")
        if len(end_time_array[0]) < 2:
            end_time_array[0] = "0" + end_time_array[0]
        if len(end_time_array[1]) < 2:
            end_time_array[1] = "0" + end_time_array[1]
        start_time = start_time_array[0] + ":" + start_time_array[1] + ":00"
        end_secs = "59" if end_time_array[0] == "23" and end_time_array[1] == "59" else "00"
        end_time = end_time_array[0] + ":" + end_time_array[1] + ":" + end_secs
        dic_of_query[START_DATE] = start_date
        dic_of_query[END_DATE] = end_date
        dic_of_query[START_TIME] = start_time
        dic_of_query[END_TIME] = end_time

        if city != None :
            dic_of_query[CITY] = city
        if district != None:
            dic_of_query[DISTRICT] = district

        results = self.database.selectCrashFramesList(dic_of_query)
        self.replyQuery(results)

    def replyQuery(self,results):
        list = []
        duplicates = {}
        for crash in results:

            camera_id = crash[0]
            frame_id = crash[1]
            city = crash[2]
            district = crash[3]
            crash_time = crash[4]

            if camera_id in duplicates: #not use it
                continue

            crash_pic = self.getCrashPhoto(camera_id, frame_id)
            photo_path = self._alertPhotoPath(camera_id, frame_id)
            sending_msg = {
                CAMERA_ID: camera_id,
                STARTING_FRAME_ID: frame_id,
                CITY: city,
                DISTRICT: district,
                CRASH_TIME: crash_time,
                CRASH_PIC: crash_pic,
                ALERT_PHOTO_PATH: os.path.abspath(photo_path) if os.path.exists(photo_path) else None,
            }
            list.append(sending_msg)

        jsonEncoder = JsonEncoder()
        jsonEncoder.replyQuery(list)

    def getCrashPhoto(self,camera_id,starting_frame_id):
        photo_path = self._alertPhotoPath(camera_id, starting_frame_id)
        if os.path.exists(photo_path):
            photo = cv2.imread(photo_path)
            if photo is not None:
                return photo

        folder = "saved_crash_vid"
        file_path = './'+folder+'/' + "(" + str(camera_id) + ") " + str(starting_frame_id) + '.avi'
        if not os.path.exists(file_path):
            return None
        cap = cv2.VideoCapture(file_path)
        if cap == None:
            return None

        total_frames = int(cap.get(7)) # 7 = CV_CAP_PROP_FRAME_COUNT
        if total_frames <= 0:
            cap.release()
            return None
        frame_no = min(89, total_frames - 1)
        cap.set(1, frame_no) # 1 = CV_CAP_PROP_POS_FRAMES
        ret, photo = cap.read()
        cap.release()
        return photo if ret else None

    def sendVideoToGUI(self,camera_id,starting_frame_id):
        video_frames = self.getVideoFrames(camera_id,starting_frame_id,True)
        jsonEncoder = JsonEncoder()
        jsonEncoder.replyVideo(video_frames)

    def sendRecentCrashesToGUI(self):
        results = self.database.selectCrashFramesLast10()
        self.replyQuery(results)

    def sendZoneStatsToGUI(self):
        stats = self.database.getCityDistrictStats()
        locations = self.database.getDistinctLocations()
        JsonEncoder().replyZoneStats(stats, locations)





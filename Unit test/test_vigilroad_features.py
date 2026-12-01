import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from System.Alerts.EmailNotifier import EmailNotifier, parse_recipient_list
from System.Data.CONSTANTS import CITY, DISTRICT, START_DATE, END_DATE, START_TIME, END_TIME
from System.Database.DatabaseConnection import DatabaseConnection
from System.Functions.Detection import Detection
from System.Functions.Tracking import Tracking
from System.Functions.Crashing import Crashing
from VIF.vif import VIF
from boxes.yoloFiles import loadFile


class TestEmailNotifier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg_path = os.path.join(self.tmp.name, "email_config.json")
        self.log_path = os.path.join(self.tmp.name, "email_dispatch.json")
        self.notifier = EmailNotifier(config_path=self.cfg_path, log_path=self.log_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_recipient_parsing_and_zone_routing(self):
        self.notifier.save_config({
            "enabled": True,
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "username": "alerts@example.com",
            "default_recipients": ["global@example.com"],
            "zone_routes": {
                "Cairo": ["cairo@example.com"],
                "Cairo / District 1": ["d1@example.com", "cairo@example.com"],
            },
        })
        recips, rule = self.notifier.resolve_recipients("cairo", "district 1")
        self.assertEqual(recips, ["d1@example.com", "cairo@example.com", "global@example.com"])
        self.assertIn("Cairo / District 1", rule)

        recips2, rule2 = self.notifier.resolve_recipients("Alexandria", "Smouha")
        self.assertEqual(recips2, ["global@example.com"])
        self.assertEqual(rule2, "Global Default")

        self.assertEqual(parse_recipient_list("a@x.com; b@x.com, A@x.com"), ["a@x.com", "b@x.com"])

    def test_send_crash_alert_with_attachment_and_cooldown(self):
        photo_path = os.path.join(self.tmp.name, "alert.jpg")
        img = np.zeros((100, 120, 3), dtype=np.uint8)
        cv2.imwrite(photo_path, img)

        self.notifier.save_config({
            "enabled": True,
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "use_tls": True,
            "username": "alerts@example.com",
            "password": "secret",
            "default_recipients": ["ops@example.com"],
            "zone_routes": {"Cairo": ["cairo@example.com"]},
            "attach_photo": True,
            "cooldown_seconds": 60,
        })

        with patch("System.Alerts.EmailNotifier.smtplib.SMTP") as mock_smtp:
            server = MagicMock()
            mock_smtp.return_value.__enter__.return_value = server

            res1 = self.notifier.send_crash_alert(
                camera_id=1506,
                frame_id=45,
                city="Cairo",
                district="District 1",
                crash_time="2026-12-01 10:00:00",
                crash_dimensions=[356, 73, 465, 228],
                photo_path=photo_path,
            )
            self.assertEqual(res1["status"], "sent")
            self.assertEqual(res1["recipients"], ["cairo@example.com", "ops@example.com"])
            server.starttls.assert_called_once()
            server.login.assert_called_once_with("alerts@example.com", "secret")
            server.send_message.assert_called_once()
            sent_msg = server.send_message.call_args[0][0]
            self.assertIn("Cairo, District 1", sent_msg["Subject"])
            attachments = list(sent_msg.iter_attachments())
            self.assertEqual(len(attachments), 1)
            self.assertEqual(attachments[0].get_filename(), "alert.jpg")

            # Second call within cooldown should be suppressed
            res2 = self.notifier.send_crash_alert(
                camera_id=1506,
                frame_id=60,
                city="Cairo",
                district="District 1",
                crash_time="2026-12-01 10:00:05",
            )
            self.assertEqual(res2["status"], "cooldown")

        logs = self.notifier.load_dispatch_log()
        self.assertEqual(len(logs), 2)
        self.assertEqual(logs[0]["status"], "cooldown")
        self.assertEqual(logs[1]["status"], "sent")


class TestDatabaseAndPipeline(unittest.TestCase):
    def test_database_zone_queries(self):
        db = DatabaseConnection()
        stats = db.getCityDistrictStats()
        self.assertGreater(len(stats), 0)
        self.assertEqual(len(stats[0]), 4)

        locs = db.getDistinctLocations()
        self.assertIn("Cairo", locs)

        filtered = db.selectCrashFramesList({
            CITY: "Cairo",
            START_DATE: "2015-01-01",
            END_DATE: "2030-01-01",
            START_TIME: "00:00:00",
            END_TIME: "23:59:59",
        })
        self.assertGreater(len(filtered), 0)
        for row in filtered:
            self.assertIn("cairo", row[2].lower())

    def test_detection_tracking_crash_gif_1506(self):
        gif_path = os.path.join(ROOT_DIR, "Gif", "1506.gif")
        self.assertTrue(os.path.exists(gif_path))
        boxes_all = loadFile(gif_path)
        cap = cv2.VideoCapture(gif_path)
        frames = []
        while cap.isOpened():
            ret, f = cap.read()
            if not ret:
                break
            frames.append(cv2.resize(f, (480, 360)))
        cap.release()
        self.assertGreaterEqual(len(frames), 75)

        det = Detection(None)
        trk = Tracking()
        cr = Crashing(VIF())

        # Saved boxes detection mode
        window = frames[45:75]
        b_saved = det.detect(window, 480, 360, True, boxes_all[45], True, True)
        self.assertEqual(det.last_mode, "Saved Boxes")
        self.assertGreater(len(b_saved), 0)

        # Live motion detector fallback mode
        b_live = det.detect(window, 480, 360, False, None, False, True)
        self.assertEqual(det.last_mode, "Motion Detector")
        self.assertGreater(len(b_live), 0)

        trackers = trk.track(window, b_saved, 480, 360)
        self.assertGreater(len(trackers), 0)
        # Verify MOSSE tracker speed & size helpers do not raise AttributeError
        spd = trackers[0].getMaxSpeed()
        cur_spd = trackers[0].getCurrentSpeed()
        self.assertGreaterEqual(spd, 0.0)
        self.assertGreaterEqual(cur_spd, 0.0)
        crash_box = cr.crash(window, trackers)
        self.assertEqual(len(crash_box), 4)


class TestGuiOffscreen(unittest.TestCase):
    def test_gui_and_camera_offscreen(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from System.UITheme import init_qt_application
        import RunGui
        import RunCamera

        app = init_qt_application([])

        # Test telemetry rendering helper
        blank = np.zeros((360, 480, 3), dtype=np.uint8)
        ok, buf = cv2.imencode(".jpg", blank)
        self.assertTrue(ok)
        rendered = RunGui.render_telemetry_frame(
            buf.tobytes(),
            [[1, 50, 60, 140, 120, 12.5]],
            [40, 50, 160, 140],
            show_boxes=True,
        )
        self.assertIsNotNone(rendered)
        self.assertEqual(rendered.shape, (360, 480, 3))

        # Instantiate Camera Node, preview built-in demo, resize, and test re-upload
        cam = RunCamera.Client()
        cam.show()
        demo_1506 = os.path.join(ROOT_DIR, "Gif", "1506.gif")
        cam.source_input.setText(demo_1506)
        cam.loadVideo(demo_1506)
        self.assertIn("Ready", cam.status_label.text())
        # Verify shrink & grow resizability
        cam.resize(560, 460)
        app.processEvents()
        self.assertLessEqual(cam.width(), 600)
        self.assertLessEqual(cam.height(), 500)
        cam.resize(860, 700)
        app.processEvents()

        # Verify sequential multi-video re-upload & stream sequence isolation
        with patch.object(RunCamera.CameraNode, "start"):
            cam.sendToBk()
            seq1 = cam._stream_seq
            self.assertFalse(cam.process_btn.isEnabled())
            self.assertTrue(cam.stop_btn.isEnabled())
            # Old stream finishes after new stream starts -> must be ignored
            cam.source_input.setText(os.path.join(ROOT_DIR, "Gif", "1513.gif"))
            cam.cam_id_input.setText("1513")
            cam.sendToBk()
            seq2 = cam._stream_seq
            self.assertEqual(seq2, seq1 + 1)
            cam._set_status(seq1, "Stream finished (10 frames processed).")
            self.assertFalse(cam.process_btn.isEnabled())  # seq1 ignored!
            cam._set_status(seq2, "Stream finished (73 frames processed).")
            self.assertTrue(cam.process_btn.isEnabled())   # seq2 enables re-upload!
            self.assertFalse(cam.stop_btn.isEnabled())
        cam.close()

        # Instantiate Control Center & test all interactive controls + resize
        with patch.object(RunGui.JsonEncoder, "getRecentCrashes"), \
             patch.object(RunGui.JsonEncoder, "getZoneStats"), \
             patch.object(RunGui.JsonEncoder, "requestData") as mock_req_data:
            gui = RunGui.SearchForm()
            gui.show()
            gui.resize(860, 560)
            app.processEvents()
            self.assertLessEqual(gui.width(), 900)
            self.assertLessEqual(gui.height(), 600)
            gui.resize(1180, 760)
            app.processEvents()

            gui.decode({
                "FUNCTION": "REP_ZONE_STATS",
                "STATS_LIST": [("Cairo", "District 1", 5, "2026-12-01 10:00:00")],
                "LOCATIONS_MAP": {"Cairo": ["District 1", "Maadi"]},
            })
            gui.decode({
                "FUNCTION": "TELEMETRY",
                "CAMERA_ID": 1506,
                "STARTING_FRAME_ID": 45,
                "CITY": "Cairo",
                "DISTRICT": "District 1",
                "VEHICLE_COUNT": 3,
                "DETECTED_BOXES": [[1, 20, 30, 90, 80, 8.0]],
                "DETECTOR_MODE": "Saved Boxes",
                "PROCESSING_MS": 24.5,
                "PREVIEW_JPG": buf.tobytes(),
                "CRASH_DIMENTIONS": [],
            })
            self.assertEqual(gui.kpi_cams.text(), "1")
            self.assertEqual(gui.kpi_veh.text(), "3")
            gui.show_boxes_chk.setChecked(False)
            gui.show_boxes_chk.setChecked(True)
            gui.auto_popup_chk.setChecked(False)
            gui.siren_chk.setChecked(True)
            gui.decode({
                "FUNCTION": "NOTIFICATION",
                "CAMERA_ID": 1506,
                "STARTING_FRAME_ID": 45,
                "CITY": "Cairo",
                "DISTRICT": "District 1",
                "CRASH_TIME": "2026-12-01 10:00:00",
                "CRASH_PIC": blank,
                "CRASH_DIMENTIONS": [40, 50, 160, 140],
                "ALERT_PHOTO_PATH": None,
                "EMAIL_STATUS": "Email trigger OFF",
            })
            self.assertEqual(gui.results.count(), 1)
            gui._stop_siren()

            # Test Apply & Reset buttons
            gui.search_btn.click()
            self.assertTrue(mock_req_data.called)

            # Test embedded clip player buttons & step
            gui.playVideo([blank, blank, blank])
            self.assertTrue(gui.in_clip_mode)
            gui.clip_play_btn.click()
            self.assertFalse(gui.clip_playing)
            gui._step_clip(1)
            self.assertEqual(gui.clip_idx, 1)
            gui.back_live_btn.click()
            self.assertFalse(gui.in_clip_mode)

            # Test ZoneAnalytics View & Route buttons
            gui.tabs.setCurrentIndex(1)
            act_widget = gui.zone_tab.table.cellWidget(0, 5)
            self.assertIsNotNone(act_widget)
            view_btn = act_widget.findChildren(type(gui.search_btn))[0]
            self.assertEqual(view_btn.text(), "View")
            view_btn.click()
            self.assertEqual(gui.tabs.currentIndex(), 0)

            # Test KPI Email button & Email tab controls
            gui.kpi_email.click()
            self.assertEqual(gui.tabs.currentWidget(), gui.email_tab)
            gui.email_tab.show_pw_btn.click()
            self.assertEqual(gui.email_tab.show_pw_btn.text(), "Hide")
            gui.close()

        app.processEvents()


if __name__ == "__main__":
    unittest.main(verbosity=2)

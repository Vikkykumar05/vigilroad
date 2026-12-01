import json
import os
import smtplib
import threading
import time
from datetime import datetime, timezone
from email.message import EmailMessage

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_CONFIG_PATH = os.path.join(ROOT_DIR, "System", "Data", "email_config.json")
DEFAULT_LOG_PATH = os.path.join(ROOT_DIR, "logs", "email_dispatch.json")

DEFAULT_CITIES = [
    "Cairo", "Alexandria", "Gizah", "Shubra El-Kheima", "Port Said", "Suez",
    "Luxor", "Al-Mansura", "Tanta", "Asyut", "Ismailia", "Fayyum", "Zagazig",
    "Aswan", "Damietta", "Damanhur", "Al-Minya", "Beni Suef", "Qena", "Sohag",
    "Hurghada", "Shibin El Kom", "Banha", "Arish", "Mallawi", "Bilbais",
    "Marsa Matruh", "Desouk", "Qalyub", "Abu Kabir", "Girga", "Akhmim", "Matareya",
]

CITY_DISTRICTS = {
    "Cairo": ["District 1", "Nasr City", "Maadi", "Heliopolis", "Zamalek", "Ring Road East"],
    "Alexandria": ["District 1", "Smouha", "Sidi Gaber", "Montaza", "Corniche Sector"],
    "Gizah": ["District 1", "Dokki", "Mohandessin", "6th of October", "Haram Axis"],
    "Shibin El Kom": ["District 4", "District 7", "District 13", "University Corridor"],
    "Fayyum": ["District 12", "District 26", "Central Ring"],
    "Hurghada": ["District 16", "Marina Road", "Airport Axis"],
}

DEFAULT_EMAIL_CONFIG = {
    "enabled": False,
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "use_tls": True,
    "use_ssl": False,
    "username": "",
    "password": "",
    "from_email": "",
    "default_recipients": [],
    "zone_routes": {},
    "attach_photo": True,
    "cooldown_seconds": 30,
}


def parse_recipient_list(raw):
    """Normalize a comma/semicolon-separated string or list into clean emails."""
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, str):
        items = raw.replace(";", ",").split(",")
    else:
        return []
    seen = set()
    result = []
    for item in items:
        addr = str(item).strip()
        if addr and addr.lower() not in seen:
            seen.add(addr.lower())
            result.append(addr)
    return result


class EmailNotifier:
    """Zone-aware SMTP crash alert dispatcher with cooldown and delivery history."""

    def __init__(self, config_path=None, log_path=None):
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self.log_path = log_path or DEFAULT_LOG_PATH
        self._lock = threading.RLock()
        self._last_sent_by_cam = {}

    def load_config(self):
        cfg = dict(DEFAULT_EMAIL_CONFIG)
        cfg["default_recipients"] = list(DEFAULT_EMAIL_CONFIG["default_recipients"])
        cfg["zone_routes"] = dict(DEFAULT_EMAIL_CONFIG["zone_routes"])
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    cfg.update(loaded)
            except Exception:
                pass
        cfg["default_recipients"] = parse_recipient_list(cfg.get("default_recipients", []))
        raw_routes = cfg.get("zone_routes") or {}
        clean_routes = {}
        if isinstance(raw_routes, dict):
            for zone_key, recips in raw_routes.items():
                key = str(zone_key).strip()
                parsed = parse_recipient_list(recips)
                if key and parsed:
                    clean_routes[key] = parsed
        cfg["zone_routes"] = clean_routes
        cfg["smtp_port"] = int(cfg.get("smtp_port") or 587)
        cfg["cooldown_seconds"] = max(0, int(cfg.get("cooldown_seconds") or 0))
        return cfg

    def save_config(self, config_dict):
        merged = dict(DEFAULT_EMAIL_CONFIG)
        merged.update(config_dict or {})
        merged["default_recipients"] = parse_recipient_list(merged.get("default_recipients", []))
        routes = {}
        for k, v in (merged.get("zone_routes") or {}).items():
            key = str(k).strip()
            vals = parse_recipient_list(v)
            if key and vals:
                routes[key] = vals
        merged["zone_routes"] = routes
        merged["smtp_port"] = int(merged.get("smtp_port") or 587)
        merged["cooldown_seconds"] = max(0, int(merged.get("cooldown_seconds") or 0))

        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2)
        return merged

    def resolve_recipients(self, city=None, district=None, cfg=None):
        """Return (recipients, matched_rule_label) for a City / District pair."""
        cfg = cfg or self.load_config()
        routes = cfg.get("zone_routes") or {}
        routes_ci = {k.lower(): (k, v) for k, v in routes.items()}

        city_clean = (city or "").strip()
        dist_clean = (district or "").strip()
        matched_rules = []
        recipients = []
        seen = set()

        def _extend(addrs, label):
            added = False
            for addr in addrs:
                if addr.lower() not in seen:
                    seen.add(addr.lower())
                    recipients.append(addr)
                    added = True
            if added and label:
                matched_rules.append(label)

        if city_clean and dist_clean:
            exact_key = f"{city_clean} / {dist_clean}".lower()
            if exact_key in routes_ci:
                orig_key, addrs = routes_ci[exact_key]
                _extend(addrs, orig_key)

        if city_clean and city_clean.lower() in routes_ci:
            orig_key, addrs = routes_ci[city_clean.lower()]
            _extend(addrs, orig_key)

        defaults = cfg.get("default_recipients") or []
        if defaults:
            _extend(defaults, "Global Default" if not matched_rules else "+ Global")

        rule_summary = ", ".join(matched_rules) if matched_rules else "No recipients configured"
        return recipients, rule_summary

    def load_dispatch_log(self, limit=40):
        if not os.path.exists(self.log_path):
            return []
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                entries = json.load(f)
            if isinstance(entries, list):
                return entries[:limit]
        except Exception:
            pass
        return []

    def _record_dispatch(self, entry):
        with self._lock:
            entries = self.load_dispatch_log(limit=100)
            entries.insert(0, entry)
            entries = entries[:50]
            try:
                os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
                with open(self.log_path, "w", encoding="utf-8") as f:
                    json.dump(entries, f, indent=2)
            except Exception:
                pass

    def _build_message(
        self,
        cfg,
        recipients,
        camera_id,
        frame_id,
        city,
        district,
        crash_time,
        crash_dimensions,
        matched_rule,
        photo_path=None,
        is_test=False,
    ):
        sender = (cfg.get("from_email") or cfg.get("username") or "").strip()
        if not sender:
            raise ValueError("Sender email (From / Username) is empty.")

        tag = "TEST ALERT" if is_test else "CRASH DETECTED"
        msg = EmailMessage()
        msg["Subject"] = f"[VigilRoad {tag}] {city}, {district} — Cam #{camera_id}"
        msg["From"] = sender
        msg["To"] = ", ".join(recipients)

        box_txt = str(list(crash_dimensions)) if crash_dimensions else "N/A"
        plain = (
            f"VigilRoad Real-Time Crash Alert\n"
            f"Status: {tag}\n"
            f"Zone: {city}, {district}\n"
            f"Dispatch Rule: {matched_rule}\n"
            f"Camera ID: #{camera_id}\n"
            f"Frame #: {frame_id}\n"
            f"Crash Box: {box_txt}\n"
            f"UTC Timestamp: {crash_time}\n"
        )
        html = f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;background:#0f172a;color:#f8fafc;padding:20px;border-radius:10px;">
          <div style="background:{'#0284c7' if is_test else '#dc2626'};color:#fff;padding:10px 14px;border-radius:6px;font-weight:bold;font-size:15px;">
            VigilRoad {tag} &mdash; {city}, {district}
          </div>
          <table style="margin-top:14px;width:100%;border-collapse:collapse;color:#e2e8f0;font-size:13px;">
            <tr><td style="padding:6px 0;color:#94a3b8;">Location Zone</td><td style="padding:6px 0;font-weight:bold;">{city}, {district}</td></tr>
            <tr><td style="padding:6px 0;color:#94a3b8;">Dispatch Rule</td><td style="padding:6px 0;">{matched_rule}</td></tr>
            <tr><td style="padding:6px 0;color:#94a3b8;">Camera / Frame</td><td style="padding:6px 0;">Cam #{camera_id} &middot; Frame #{frame_id}</td></tr>
            <tr><td style="padding:6px 0;color:#94a3b8;">Crash Bounding Box</td><td style="padding:6px 0;">{box_txt}</td></tr>
            <tr><td style="padding:6px 0;color:#94a3b8;">UTC Time</td><td style="padding:6px 0;">{crash_time}</td></tr>
          </table>
        </div>
        """
        msg.set_content(plain)
        msg.add_alternative(html, subtype="html")

        if cfg.get("attach_photo", True) and photo_path and os.path.exists(photo_path):
            with open(photo_path, "rb") as img_f:
                img_data = img_f.read()
            msg.add_attachment(
                img_data,
                maintype="image",
                subtype="jpeg",
                filename=os.path.basename(photo_path),
            )
        return msg

    def _deliver_smtp(self, cfg, msg):
        host = (cfg.get("smtp_host") or "").strip()
        port = int(cfg.get("smtp_port") or 587)
        username = (cfg.get("username") or "").strip()
        password = cfg.get("password") or ""
        if not host:
            raise ValueError("SMTP host is not configured.")

        if cfg.get("use_ssl"):
            with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                if username and password:
                    server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                if cfg.get("use_tls", True):
                    server.starttls()
                    server.ehlo()
                if username and password:
                    server.login(username, password)
                server.send_message(msg)

    def send_crash_alert(
        self,
        camera_id,
        frame_id,
        city,
        district,
        crash_time,
        crash_dimensions=None,
        photo_path=None,
        force=False,
        is_test=False,
    ):
        """Synchronously evaluate config/cooldown/zone routes and send email alert."""
        cfg = self.load_config()
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        if not force and not cfg.get("enabled", False):
            return {"status": "disabled", "detail": "Email alerts are disabled in settings."}

        recipients, matched_rule = self.resolve_recipients(city, district, cfg=cfg)
        if not recipients:
            entry = {
                "time": now_str,
                "camera_id": camera_id,
                "zone": f"{city}, {district}",
                "recipients": [],
                "status": "skipped",
                "detail": "No global or zone recipients configured",
            }
            self._record_dispatch(entry)
            return entry

        cooldown = cfg.get("cooldown_seconds", 30)
        if not force and cooldown > 0:
            suppressed = False
            with self._lock:
                last_ts = self._last_sent_by_cam.get(int(camera_id), 0.0)
                now_mono = time.monotonic()
                if now_mono - last_ts < cooldown:
                    suppressed = True
                else:
                    self._last_sent_by_cam[int(camera_id)] = now_mono
            if suppressed:
                entry = {
                    "time": now_str,
                    "camera_id": camera_id,
                    "zone": f"{city}, {district}",
                    "recipients": recipients,
                    "status": "cooldown",
                    "detail": f"Suppressed by {cooldown}s per-camera cooldown",
                }
                self._record_dispatch(entry)
                return entry

        try:
            msg = self._build_message(
                cfg,
                recipients,
                camera_id,
                frame_id,
                city,
                district,
                crash_time,
                crash_dimensions,
                matched_rule,
                photo_path=photo_path,
                is_test=is_test,
            )
            self._deliver_smtp(cfg, msg)
            entry = {
                "time": now_str,
                "camera_id": camera_id,
                "zone": f"{city}, {district}",
                "recipients": recipients,
                "status": "sent",
                "detail": f"Delivered via {matched_rule}",
            }
        except Exception as exc:
            entry = {
                "time": now_str,
                "camera_id": camera_id,
                "zone": f"{city}, {district}",
                "recipients": recipients,
                "status": "failed",
                "detail": str(exc),
            }

        self._record_dispatch(entry)
        return entry

    def notify_crash_async(
        self,
        camera_id,
        frame_id,
        city,
        district,
        crash_time,
        crash_dimensions=None,
        photo_path=None,
        on_complete=None,
    ):
        """Dispatch crash alert email in a background daemon thread."""
        def _worker():
            res = self.send_crash_alert(
                camera_id,
                frame_id,
                city,
                district,
                crash_time,
                crash_dimensions=crash_dimensions,
                photo_path=photo_path,
            )
            if on_complete is not None:
                try:
                    on_complete(res)
                except Exception:
                    pass

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        return t

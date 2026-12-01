import os
import sqlite3

from System.Data.CONSTANTS import *


class DatabaseConnection:
    def __init__(self):
        self.conn = None
        self.cursor = None

    def connect(self):
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        db_path = os.path.join(BASE_DIR, "VigilRoad_DB.db")
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()

    def close(self):
        self.conn.close()
    def execute(self, query, params=()):
        self.connect()
        self.cursor.execute(query, params)
        self.conn.commit()
        self.close()

    def insertSavedFramesVid(self, camera_id, starting_frame_id):
        query = "INSERT INTO SavedFrames (camera_id,frame_id) VALUES(?,?)"
        self.execute(query, (int(camera_id), int(starting_frame_id)))

    def insertCrashFramesVid(self, camera_id, starting_frame_id, from_no, city, district_no):
        if from_no > 5:
            print("helllo")
        query = "INSERT INTO CrashFrames (camera_id,frame_id,from_no,city,district,crash_time) VALUES(?,?,?,?,?,datetime('now'))"
        self.execute(query, (int(camera_id), int(starting_frame_id), int(from_no), str(city), str(district_no)))

    def updateCrashFramesVid(self, camera_id, starting_frame_id, from_no):
        if from_no > 5:
            print("helllo")
        query = "Update CrashFrames set from_no = ? Where camera_id = ? and frame_id = ?"
        self.execute(query, (int(from_no), int(camera_id), int(starting_frame_id)))

    def deleteCrashFramesVid(self):
        query = "DELETE FROM CrashFrames Where from_no >=5"
        self.execute(query)

    def deleteSavedFramesVid(self,camera_id,starting_frame_id):
        query = "DELETE FROM SavedFrames Where camera_id = "+str(camera_id)+" and frame_id = "+str(starting_frame_id)
        self.execute(query)


    def selectCrashFrames(self):
        self.connect()

        query = "SELECT * from CrashFrames Where from_no < 5"
        result = self.cursor.execute(query).fetchall()
        self.conn.close()
        return result

    def selectSavedFrames(self,camera_id,starting_frame_id):
        self.connect()

        query = "SELECT frame_id from SavedFrames Where camera_id = "+str(camera_id)+" and frame_id > "+str(starting_frame_id) +" ORDER BY frame_id ASC"
        result = self.cursor.execute(query).fetchall()
        self.conn.close()
        return result

    def selectCrashFramesList(self, dic):
        self.connect()
        clauses = []
        params = []
        if CITY in dic and dic[CITY]:
            clauses.append("LOWER(city) LIKE LOWER(?)")
            params.append(f"%{dic[CITY].strip()}%")
        if DISTRICT in dic and dic[DISTRICT]:
            clauses.append("LOWER(district) LIKE LOWER(?)")
            params.append(f"%{dic[DISTRICT].strip()}%")
        if START_DATE in dic:
            clauses.append("crash_time BETWEEN ? AND ?")
            params.append(f"{dic[START_DATE]} {dic[START_TIME]}")
            params.append(f"{dic[END_DATE]} {dic[END_TIME]}")
        where = " AND ".join(clauses) if clauses else "1=1"

        query = f"SELECT camera_id,frame_id,city,district,crash_time from CrashFrames Where {where} ORDER BY crash_time DESC"
        result = self.cursor.execute(query, params).fetchall()
        self.conn.close()
        return result

    def selectCrashFramesLast10(self):
        return self.selectRecentCrashes(limit=25)

    def selectRecentCrashes(self, limit=25, city=None, district=None):
        self.connect()
        clauses = []
        params = []
        if city:
            clauses.append("LOWER(city) = LOWER(?)")
            params.append(city.strip())
        if district:
            clauses.append("LOWER(district) = LOWER(?)")
            params.append(district.strip())
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        query = (
            f"SELECT camera_id,frame_id,city,district,crash_time "
            f"FROM CrashFrames {where} ORDER BY crash_time DESC LIMIT ?"
        )
        params.append(int(limit))
        result = self.cursor.execute(query, params).fetchall()
        self.conn.close()
        return result

    def getCityDistrictStats(self):
        """Return [(city, district, count, last_crash_time), ...] ordered by count desc."""
        self.connect()
        query = (
            "SELECT COALESCE(NULLIF(TRIM(city), ''), 'Unknown') AS c, "
            "COALESCE(NULLIF(TRIM(district), ''), 'Unknown') AS d, "
            "COUNT(*) AS cnt, MAX(crash_time) AS last_ts "
            "FROM CrashFrames GROUP BY c, d ORDER BY cnt DESC, last_ts DESC"
        )
        result = self.cursor.execute(query).fetchall()
        self.conn.close()
        return result

    def getDistinctLocations(self):
        """Return {city: [district, ...]} discovered in CrashFrames."""
        self.connect()
        rows = self.cursor.execute(
            "SELECT DISTINCT COALESCE(NULLIF(TRIM(city), ''), 'Unknown'), "
            "COALESCE(NULLIF(TRIM(district), ''), 'Unknown') "
            "FROM CrashFrames ORDER BY 1, 2"
        ).fetchall()
        self.conn.close()
        locations = {}
        for city, district in rows:
            locations.setdefault(city, [])
            if district not in locations[city]:
                locations[city].append(district)
        return locations















# DatabaseConnection().insertSavedFramesVid(1,10)

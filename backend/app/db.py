import json
import random
import sqlite3
from datetime import datetime

from .config import DEFAULT_SETTINGS, TYPES

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings(id INTEGER PRIMARY KEY, machine_id TEXT, ts TEXT, source TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS ix_readings ON readings(machine_id, id);
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, machine_id TEXT, machine_type TEXT, cause TEXT,
  status TEXT, created TEXT, closed TEXT, action TEXT, decided_by TEXT, rule_id INTEGER, avoided REAL DEFAULT 0, data TEXT);
CREATE TABLE IF NOT EXISTS rules(id INTEGER PRIMARY KEY, machine_type TEXT, cause TEXT, action TEXT, active INTEGER,
  base_hourly REAL, created_by TEXT, updated TEXT, UNIQUE(machine_type, cause));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts TEXT, who TEXT, text TEXT, rule_id INTEGER);
CREATE TABLE IF NOT EXISTS repairs(id INTEGER PRIMARY KEY, machine_type TEXT, cause TEXT, hours REAL, failed INTEGER, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), data TEXT);
"""

# (ortanca onarım/bekleme saati, devam edilince arızaya dönme oranı) - örnek geçmiş
HISTORY = {"air_leak": (0.8, 0.02), "worn_tool": (0.75, 0.05), "idle": (0.8, 0.0), "unknown": (1.5, 0.08)}


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Database:
    def __init__(self, path):
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        self._seed()

    def run(self, sql, *args):
        cur = self.con.execute(sql, args)
        self.con.commit()
        return cur.lastrowid

    def all(self, sql, *args):
        return [dict(r) for r in self.con.execute(sql, args)]

    def one(self, sql, *args):
        row = self.con.execute(sql, args).fetchone()
        return dict(row) if row else None

    def _seed(self):
        if not self.one("SELECT 1 FROM settings"):
            self.run("INSERT INTO settings VALUES(1,?)", json.dumps(DEFAULT_SETTINGS))
        # Artık kullanılmayan makine tiplerinin kuralları silinir, yeni tiplere örnek geçmiş eklenir.
        self.run(f"DELETE FROM rules WHERE machine_type NOT IN ({','.join('?' * len(TYPES))})", *TYPES)
        rng = random.Random(3)
        for mtype in TYPES:
            if not self.one("SELECT 1 FROM repairs WHERE machine_type=?", mtype):
                for cause, (median, fail) in HISTORY.items():
                    failures = round(40 * fail)
                    for i in range(40):
                        self.con.execute("INSERT INTO repairs VALUES(NULL,?,?,?,?,1)",
                                         (mtype, cause, round(median * rng.lognormvariate(0, 0.25), 3), int(i < failures)))
            self.con.commit()

    def settings(self):
        data = json.loads(self.one("SELECT data FROM settings")["data"])
        # Eski veritabanlarında bulunmayan alanlar varsayılanla tamamlanır.
        data["types"] = {mtype: {**values, **data["types"].get(mtype, {})}
                         for mtype, values in DEFAULT_SETTINGS["types"].items()}
        return data

    def save_settings(self, data):
        self.run("UPDATE settings SET data=?", json.dumps(data))

    def event(self, who, text, rule_id=None):
        self.run("INSERT INTO events VALUES(NULL,?,?,?,?)", now(), who, text, rule_id)

    def repair_estimate(self, mtype, cause):
        rows = self.all("SELECT hours, failed FROM repairs WHERE machine_type=? AND cause=? ORDER BY hours", mtype, cause)
        hours = [r["hours"] for r in rows]

        def q(p):
            return hours[min(len(hours) - 1, int(p * len(hours)))]

        return dict(mid=q(0.5), low=q(0.2), high=q(0.8), count=len(rows),
                    failure_rate=sum(r["failed"] for r in rows) / len(rows))

    def add_readings(self, rows):
        self.con.executemany("INSERT INTO readings VALUES(NULL,?,?,?,?)", rows)
        self.con.commit()

    def prune(self, keep=20000):
        self.run("DELETE FROM readings WHERE id < (SELECT MAX(id) FROM readings) - ?", keep)

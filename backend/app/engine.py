"""Canlı döngü: ölç, değerlendir, uyar, kararı uygula, kuralı tekrarla."""
import json
import random
import time
from collections import deque

from . import loss
from .config import (ACTIONS, ALERT_AFTER, FAULTS, KWH_PER_M3_AIR, MACHINES, RULE_LIMIT,
                     SHIFT_MINUTES, SIM_MINUTES_PER_TICK, TYPES, WINDOW, cause_label)
from .db import now
from .efficiency import TypeModel, features
from .simulator import SimMachine

EXTERNAL_TIMEOUT = 15  # saniye; gerçek cihaz bu kadar susarsa simülatöre dönülür


class EngineError(ValueError):
    """Kullanıcıya gösterilebilecek hata."""


class Machine:
    def __init__(self, info, seed):
        self.info = dict(info)
        self.id, self.type = info["id"], info["type"]
        self.sim = SimMachine(self.type, seed)
        self.history = deque(maxlen=120)
        self.external_at = None
        self.alert = None
        self.until = None  # duran makinenin döneceği simülasyon dakikası
        self.last = None
        self.reset()

    def reset(self):
        self.window = deque(maxlen=WINDOW)
        self.bad = deque(maxlen=60)  # sapma boyunca gelen ölçümler
        self.streak = self.good = 0
        self.features, self.deviations = None, []

    @property
    def external(self):
        return self.external_at is not None and time.monotonic() - self.external_at < EXTERNAL_TIMEOUT


class Engine:
    def __init__(self, db, seed=None, models=None):
        self.db = db
        self.rng = random.Random(seed)
        self.models = models or {t: TypeModel(t) for t in TYPES}
        self.machines = {m["id"]: Machine(m, None if seed is None else seed + i)
                         for i, m in enumerate(MACHINES)}
        for mid, name in db.settings().get("names", {}).items():
            if mid in self.machines:
                self.machines[mid].info["name"] = name
        self.minute = 0
        self.planned = SHIFT_MINUTES
        self.paused = False
        # Simülasyon sıfırdan başladığı için önceki çalışmadan kalan açık uyarılar kapanır.
        db.run("UPDATE alerts SET status='closed', closed=? WHERE status IN ('pending','active')", now())

    # --- canlı döngü -----------------------------------------------------
    def tick(self):
        if self.paused:
            return
        self.minute += SIM_MINUTES_PER_TICK
        self.planned -= SIM_MINUTES_PER_TICK
        if self.planned <= 0:
            self._planned_stop()
        rows = []
        for m in self.machines.values():
            if not m.external:
                rows.append(self._accept(m, m.sim.read(), "simulation"))
        self.db.add_readings(rows)
        if self.minute % 1000 == 0:
            self.db.prune()

    def ingest(self, machine_id, reading):
        """Gerçek retrofit cihazından gelen ölçüm."""
        m = self.machine(machine_id)
        if not m.external:
            if m.alert:
                self._finish(m, "closed", "Veri kaynağı gerçek cihaza geçti")
            m.sim.clear()
            m.sim.state, m.until = "running", None
            m.reset()
        m.external_at = time.monotonic()
        self.db.add_readings([self._accept(m, reading, "device")])

    def _accept(self, m, reading, source):
        m.last = reading
        self._process(m, reading)
        f = m.features or {}
        m.history.append(dict(minute=self.minute, power=reading["power_kw"], air=reading["air_m3h"],
                              temp=reading["temp_c"], vibration=reading["vibration_mms"],
                              kwh_per_part=f.get("kwh_per_part"), scrap_rate=f.get("scrap_rate"),
                              idle_ratio=f.get("idle_ratio")))
        return (m.id, now(), source, json.dumps(reading))

    def _process(self, m, reading):
        if m.sim.state != "running":
            if m.until is not None and self.minute >= m.until:
                self._finish(m, "resolved", "Sorun giderildi, makine üretime döndü")
            return
        m.window.append(reading)
        if len(m.window) < WINDOW:
            return
        model = self.models[m.type]
        m.features = features(m.window)
        m.deviations = model.deviations(m.features)
        if not m.deviations:
            m.streak, m.good = 0, m.good + 1
            m.bad.clear()
            if m.alert and m.good >= WINDOW:
                self._finish(m, "resolved", "Değerler optimum aralığa döndü")
            return
        m.good = 0
        m.streak += 1
        m.bad.append(reading)
        if m.alert is None:
            if m.streak >= ALERT_AFTER:
                self._open(m)
            return
        self._refresh(m)
        a = m.alert
        if a["status"] == "active" and a["action"] == "continue" \
                and a["loss"]["hourly"] > RULE_LIMIT * max(a["decided_hourly"], 1):
            a.update(status="pending", action=None, rule_id=None,
                     note="Kayıp, karar verildiği andaki düzeyi belirgin aştı. Yeniden karar gerekli.")
            self._save(a)
            self.db.event("Sistem", f"{m.info['name']}: kayıp arttı, karar yeniden soruluyor")

    def _planned_stop(self):
        self.planned = SHIFT_MINUTES
        for m in self.machines.values():
            if m.alert:
                self._finish(m, "closed", "Planlı duruşta giderildi")
            elif not m.external:
                m.sim.clear()
                m.reset()
        self.db.event("Sistem", "Planlı duruş yapıldı, yeni vardiya başladı")

    # --- uyarı -----------------------------------------------------------
    def _open(self, m):
        recent = list(m.bad)[-WINDOW:]
        f = features(recent)
        model = self.models[m.type]
        cause, confidence = model.diagnose(f)
        a = dict(machine_id=m.id, machine=m.info["name"], type=m.type, type_label=TYPES[m.type]["label"],
                 cause=cause, cause_label=cause_label(m.type, cause), confidence=confidence,
                 signals=model.deviations(f), status="pending", action=None, decided_by=None,
                 rule_id=None, note=None, created=now(), opened_minute=self.minute,
                 external=m.external)
        a["id"] = self.db.run("INSERT INTO alerts(machine_id,machine_type,cause,status,created,data) VALUES(?,?,?,?,?,'{}')",
                              m.id, m.type, cause, "pending", a["created"])
        m.alert = a
        self._refresh(m)
        self._save(a)
        self.db.event("Sistem", f"{m.info['name']}: {a['cause_label']}")

        rule = self.db.one("SELECT * FROM rules WHERE machine_type=? AND cause=? AND active=1", m.type, cause)
        if rule is None:
            return
        if a["loss"]["hourly"] > RULE_LIMIT * max(rule["base_hourly"], 1):
            a["note"] = f"Kural #{rule['id']} var ama kayıp, kuraldaki düzeyi belirgin aşıyor. Yeniden karar gerekli."
            self._save(a)
            return
        if a["recommendation"] and rule["action"] != a["recommendation"]:
            a["note"] = f"Kural uygulandı, ancak güncel hesap \"{ACTIONS[a['recommendation']]}\" öneriyor."
        self._apply(m, rule["action"], f"Kural #{rule['id']}", rule["id"])

    def _refresh(self, m):
        """Kaybı güncel ölçümler, fiyatlar ve planlı duruşa kalan süreyle hesaplar."""
        a, model, t = m.alert, self.models[m.type], TYPES[m.type]
        f = features(m.bad)
        s = self.db.settings()
        price = s["types"][m.type]
        normal = {k: r["mean"] for k, r in model.ranges().items()}
        repair = self.db.repair_estimate(m.type, a["cause"])
        hours_left = self.planned / 60
        idle = a["cause"] == "idle"
        if idle:
            # Üretim zaten yok: israf, beklemedeki tüketimin üstünde kalan kısımdır.
            excess = f["power"] - t["standby_power"] + f["air"] * KWH_PER_M3_AIR
            waited = (self.minute - a["opened_minute"]) / 60
            hours_left = min(hours_left, max(repair["mid"] - waited, 0.1))
            scrap = 0.0
        else:
            excess = f["power"] - normal["power"] + (f["air"] - normal["air"]) * KWH_PER_M3_AIR
            scrap = (f["scrap_rate"] - normal["scrap_rate"]) / 100 * f["parts_h"]
        risk = repair["failure_rate"] * min(self.planned / SHIFT_MINUTES, 1)
        a["loss"] = loss.compare(
            excess_kwh_h=max(excess, 0), energy_price=s["energy_price"],
            excess_scrap_h=max(scrap, 0), part_cost=price["part_cost"], hours_left=hours_left,
            failure_prob=0 if idle else risk, failure_cost=price["failure_cost"],
            repair_h=repair["mid"], repair_low_h=repair["low"], repair_high_h=repair["high"],
            parts_h=f["parts_h"], profit=price["profit"], restart_cost=price["wake_cost" if idle else "restart_cost"],
            unit=t["unit"])
        a["history_count"] = repair["count"]
        if a["cause"] == "unknown":
            a["recommendation"] = None
        elif a["loss"]["cheaper"] == "continue":
            a["recommendation"] = "continue"
        else:
            a["recommendation"] = "hold" if idle else "stop"

    def _save(self, a):
        self.db.run("UPDATE alerts SET status=?, closed=?, action=?, decided_by=?, rule_id=?, avoided=?, data=? WHERE id=?",
                    a["status"], a.get("closed"), a["action"], a["decided_by"], a["rule_id"],
                    a.get("avoided", 0), json.dumps(a, ensure_ascii=False), a["id"])

    # --- karar -----------------------------------------------------------
    def machine(self, machine_id):
        if machine_id not in self.machines:
            raise EngineError("Makine bulunamadı")
        return self.machines[machine_id]

    def rename(self, machine_id, name):
        m = self.machine(machine_id)
        name = name.strip()
        if not name:
            raise EngineError("Makine adı boş olamaz")
        settings = self.db.settings()
        settings.setdefault("names", {})[machine_id] = name
        self.db.save_settings(settings)
        m.info["name"] = name
        if m.alert:
            m.alert["machine"] = name
            self._save(m.alert)

    def _by_alert(self, alert_id):
        for m in self.machines.values():
            if m.alert and m.alert["id"] == alert_id:
                return m
        raise EngineError("Bu uyarı artık açık değil")

    def decide(self, alert_id, action, by, make_rule=False):
        m = self._by_alert(alert_id)
        a = m.alert
        if a["status"] != "pending":
            raise EngineError("Bu uyarı için karar zaten verilmiş")
        if make_rule and a["cause"] == "unknown":
            raise EngineError("Nedeni belirsiz bir sorun kurala dönüştürülemez")
        a["note"] = None
        rule_id = self._make_rule(a, action, by) if make_rule else None
        self._apply(m, action, by, rule_id)

    def _apply(self, m, action, by, rule_id):
        a = m.alert
        a.update(status="active", action=action, decided_by=by, rule_id=rule_id,
                 decided_at=now(), decided_hourly=a["loss"]["hourly"])
        go, stop = a["loss"]["cont"]["total"], a["loss"]["stop"]["total"]
        a["avoided"] = round(max(0, stop - go if action == "continue" else go - stop), 2)
        if action != "continue":
            if m.external:
                a["note"] = "Gerçek makineye komut gönderilmez. Kararı operatör elle uygulamalı."
            else:
                hours = a["loss"]["cont"]["hours"] if a["cause"] == "idle" else \
                    a["loss"]["stop"]["hours"] * self.rng.uniform(0.85, 1.15)
                m.sim.state = "stopped" if action == "stop" else "standby"
                # Bekletmek tek başına arızayı gidermez: operatör "giderildi" diyene kadar sürer.
                waits = action == "hold" and a["cause"] != "idle"
                m.until = None if waits else self.minute + hours * 60
                m.stopped_at = self.minute
        self._save(a)
        self.db.event(by, f"{m.info['name']}: {a['cause_label']} → {ACTIONS[action]}", rule_id)

    def resolve(self, alert_id, by):
        m = self._by_alert(alert_id)
        if m.alert["status"] != "active":
            raise EngineError("Önce karar verilmeli")
        self._finish(m, "resolved", "Sorun giderildi olarak işaretlendi", by)

    def _finish(self, m, status, text, by="Sistem"):
        a = m.alert
        if m.sim.state == "stopped" and a["action"] == "stop":
            # Gerçekleşen süre geçmişe eklenir, sonraki tahmin buna göre değişir.
            hours = max((self.minute - m.stopped_at) / 60, 0.05)
            self.db.run("INSERT INTO repairs VALUES(NULL,?,?,?,0,0)", m.type, a["cause"], hours)
        a.update(status=status, closed=now(), result=text)
        self._save(a)
        self.db.event(by, f"{m.info['name']}: {text}")
        m.sim.clear()
        m.sim.state, m.until, m.alert = "running", None, None
        m.reset()

    # --- kurallar --------------------------------------------------------
    def _make_rule(self, a, action, by):
        self.db.run("""INSERT INTO rules(machine_type,cause,action,active,base_hourly,created_by,updated) VALUES(?,?,?,1,?,?,?)
            ON CONFLICT(machine_type,cause) DO UPDATE SET action=excluded.action, active=1,
            base_hourly=excluded.base_hourly, created_by=excluded.created_by, updated=excluded.updated""",
                    a["type"], a["cause"], action, a["loss"]["hourly"], by, now())
        rule = self.db.one("SELECT id FROM rules WHERE machine_type=? AND cause=?", a["type"], a["cause"])
        self.db.event(by, f"Kural #{rule['id']}: {a['type_label']} + {a['cause_label']} → {ACTIONS[action]}", rule["id"])
        return rule["id"]

    def rules(self):
        rows = self.db.all("SELECT * FROM rules ORDER BY updated DESC")
        for r in rows:
            r["active"] = bool(r["active"])
            r["type_label"] = TYPES[r["machine_type"]]["label"]
            r["cause_label"] = cause_label(r["machine_type"], r["cause"])
            r["log"] = self.db.all("SELECT ts, who, text FROM events WHERE rule_id=? ORDER BY id DESC LIMIT 10", r["id"])
            r["applied"] = self.db.one("SELECT COUNT(*) n FROM events WHERE who=?", f"Kural #{r['id']}")["n"]
        return rows

    def update_rule(self, rule_id, by, action=None, active=None):
        rule = self.db.one("SELECT * FROM rules WHERE id=?", rule_id)
        if not rule:
            raise EngineError("Kural bulunamadı")
        action = action or rule["action"]
        active = rule["active"] if active is None else int(active)
        self.db.run("UPDATE rules SET action=?, active=?, updated=? WHERE id=?", action, active, now(), rule_id)
        self.db.event(by, f"Kural #{rule_id}: {ACTIONS[action]}, {'açık' if active else 'kapalı'}", rule_id)

    # --- simülasyon ve görünüm -------------------------------------------
    def inject(self, machine_id, fault, severity=1.0):
        m = self.machine(machine_id)
        if m.external:
            raise EngineError("Gerçek cihaza bağlı makinede sorun simüle edilemez")
        if m.alert or m.sim.fault or m.sim.state != "running":
            raise EngineError("Bu makinede zaten devam eden bir durum var")
        m.sim.inject(fault, severity)
        self.db.event("Simülasyon", f"{m.info['name']}: {FAULTS[fault]} başlatıldı")

    def restart(self):
        """Demoyu sıfırdan başlatır. Fiyatlar ve makine adları korunur."""
        for table in ("readings", "alerts", "rules", "events"):
            self.db.run(f"DELETE FROM {table}")
        self.db.run("DELETE FROM repairs WHERE synthetic=0")
        self.minute, self.planned, self.paused = 0, SHIFT_MINUTES, False
        for m in self.machines.values():
            m.sim.clear()
            m.sim.state, m.until, m.alert = "running", None, None
            m.history.clear()
            m.reset()

    def status(self, m):
        if m.sim.state != "running":
            return m.sim.state
        if m.alert:
            return "alert" if m.alert["status"] == "pending" else "watch"
        if m.features is None:
            return "learning"
        return "deviation" if m.deviations else "optimal"

    def snapshot(self):
        out = []
        for m in self.machines.values():
            out.append(dict(m.info, type_label=TYPES[m.type]["label"], unit=TYPES[m.type]["unit"], status=self.status(m),
                            source="device" if m.external else "simulation", last=m.last,
                            features=m.features, point=m.history[-1] if m.history else None,
                            remaining_min=None if m.until is None else max(0, round(m.until - self.minute)),
                            alert=m.alert))
        return dict(minute=self.minute, planned_min=self.planned, paused=self.paused, machines=out)

    def report(self):
        s = self.db.one("""SELECT COUNT(*) total, COALESCE(SUM(avoided),0) avoided, COALESCE(SUM(action IS NOT NULL),0) decided,
            COALESCE(SUM(rule_id IS NOT NULL AND decided_by LIKE 'Kural #%'),0) by_rule,
            COALESCE(SUM(status='pending'),0) pending FROM alerts""")
        rows = self.db.all("SELECT * FROM alerts ORDER BY id DESC LIMIT 50")
        for r in rows:
            d = json.loads(r.pop("data"))
            r.update(machine=d.get("machine"), cause_label=d.get("cause_label"), result=d.get("result"))
        return dict(summary=s, alerts=rows, events=self.db.all("SELECT ts, who, text FROM events ORDER BY id DESC LIMIT 40"))

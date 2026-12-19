"""Retrofit cihazı takılmış makineleri taklit eder."""
import random

from .config import SIM_MINUTES_PER_TICK, TYPES


class SimMachine:
    def __init__(self, machine_type, seed=None):
        self.p = TYPES[machine_type]
        self.rng = random.Random(seed)
        self.fault = None
        self.severity = 1.0
        self.state = "running"  # running | stopped | standby
        self._parts = self.rng.random()
        self._scrap = self.rng.random()

    def inject(self, fault, severity=1.0):
        self.fault, self.severity = fault, severity

    def clear(self):
        self.fault, self.severity = None, 1.0

    def _noise(self, value, pct):
        return max(0.0, value * (1 + self.rng.gauss(0, pct)))

    def read(self):
        """ESP32'nin de gönderebileceği biçimde tek bir ölçüm üretir."""
        p, s = self.p, self.severity
        power, air, temp, vib = p["power"], p["air"], p["temp"], p["vibration"]
        rate, scrap = p["parts_h"], p["scrap"]

        if self.state != "running":
            power = p["standby_power"] if self.state == "standby" else 0.0
            air = rate = scrap = vib = 0.0
        elif self.fault == "air_leak":
            air += p["leak_air"] * s
        elif self.fault == "worn_tool":
            power *= 1 + 0.22 * s
            vib += 2.4 * s
            scrap += p["worn_scrap"] * s
        elif self.fault == "idle":
            power, rate, scrap = p["idle_power"], 0.0, 0.0
            air, vib = air * 0.3, vib * 0.5
        elif self.fault == "overheat":
            temp *= 1 + 0.35 * s
            power *= 1 + 0.08 * s

        # Sayaçlar tam sayı üretir; kalan kesir bir sonraki ölçüme taşınır.
        self._parts += self._noise(rate, 0.05) * SIM_MINUTES_PER_TICK / 60
        parts = int(self._parts)
        self._parts -= parts
        self._scrap += parts * self._noise(scrap, 0.15)
        scrapped = min(parts, int(self._scrap))
        self._scrap -= scrapped

        return dict(
            power_kw=round(self._noise(power, 0.03), 3),
            air_m3h=round(self._noise(air, 0.04), 3),
            temp_c=round(self._noise(temp, 0.01), 2),
            vibration_mms=round(self._noise(vib, 0.05), 3),
            parts=parts,
            scrap=scrapped,
            interval_min=SIM_MINUTES_PER_TICK,
        )

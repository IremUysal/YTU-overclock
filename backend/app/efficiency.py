"""Ölçümlerden göstergeleri çıkarır, optimum aralığı ve neden modelini öğrenir."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import LocalOutlierFactor

from .config import FEATURES, MIN_CONFIDENCE, WINDOW, feature_label
from .simulator import SimMachine

KEYS = list(FEATURES)
KNOWN = ["air_leak", "worn_tool", "idle"]


def features(readings):
    minutes = sum(r["interval_min"] for r in readings)
    hours = minutes / 60
    parts = sum(r["parts"] for r in readings)
    energy = sum(r["power_kw"] * r["interval_min"] / 60 for r in readings)

    def avg(key):
        return sum(r[key] * r["interval_min"] for r in readings) / minutes

    idle = sum(r["interval_min"] for r in readings if r["parts"] == 0 and r["power_kw"] > 0)
    return dict(
        power=avg("power_kw"), air=avg("air_m3h"), temp=avg("temp_c"),
        vibration=avg("vibration_mms"),
        kwh_per_part=energy / max(parts, 1),
        scrap_rate=100 * sum(r["scrap"] for r in readings) / max(parts, 1),
        idle_ratio=100 * idle / minutes,
        parts_h=parts / hours,
    )


def _vector(f):
    return np.array([f[k] for k in KEYS])


def _simulate(machine_type, fault, runs, length, seed):
    """Bir durum için örnek çalışma verisi üretir ve pencere göstergelerini döndürür."""
    rng = np.random.default_rng(seed)
    rows = []
    for run in range(runs):
        sim = SimMachine(machine_type, seed=seed * 1000 + run)
        if fault:
            sim.inject(fault, float(rng.uniform(0.5, 1.9)))
        data = [sim.read() for _ in range(length)]
        rows += [features(data[i:i + WINDOW]) for i in range(0, length - WINDOW + 1, 3)]
    return rows


class TypeModel:
    """Bir makine tipinin optimum aralığı ve neden tahmin modeli."""

    def __init__(self, machine_type, seed=7):
        self.type = machine_type
        normal = _simulate(machine_type, None, 12, 90, seed)
        x = np.array([_vector(f) for f in normal])
        self.mean, self.std = x.mean(0), x.std(0)
        self.parts_h = float(np.mean([f["parts_h"] for f in normal]))
        margin = np.maximum(4 * self.std, 0.06 * np.abs(self.mean))
        margin[KEYS.index("idle_ratio")] = 10
        self.high = self.mean + margin
        self.low = np.maximum(self.mean - margin, 0)
        self.scale = margin

        xs, ys = [], []
        for i, cause in enumerate(KNOWN):
            for f in _simulate(machine_type, cause, 30, 36, seed + 10 + i):
                xs.append(self._scaled(f))
                ys.append(cause)
        xs = np.array(xs)
        self.classifier = RandomForestClassifier(n_estimators=80, random_state=seed).fit(xs, ys)
        # Eğitimde görülmemiş sorunları ayırır; model o zaman "bilmiyorum" der.
        self.novelty = LocalOutlierFactor(n_neighbors=20, novelty=True).fit(xs)
        self.novelty_limit = np.quantile(self.novelty.score_samples(xs), 0.002) * 1.6

    def _scaled(self, f):
        return (_vector(f) - self.mean) / self.scale

    def ranges(self):
        return {k: dict(low=float(self.low[i]), high=float(self.high[i]), mean=float(self.mean[i]))
                for i, k in enumerate(KEYS)}

    def deviations(self, f):
        """Optimum aralığın üstündeki göstergeler, en büyük sapma önce."""
        out = []
        for i, k in enumerate(KEYS):
            if f[k] > self.high[i]:
                out.append(dict(key=k, label=feature_label(self.type, k), unit=FEATURES[k][1], value=round(f[k], 3),
                                normal=round(float(self.mean[i]), 3),
                                score=float((f[k] - self.mean[i]) / self.scale[i])))
        return sorted(out, key=lambda d: -d["score"])

    def diagnose(self, f):
        x = self._scaled(f).reshape(1, -1)
        probs = self.classifier.predict_proba(x)[0]
        best = int(probs.argmax())
        confidence = float(probs[best])
        unfamiliar = self.novelty.score_samples(x)[0] < self.novelty_limit
        if unfamiliar or confidence < MIN_CONFIDENCE:
            return "unknown", None
        return str(self.classifier.classes_[best]), round(confidence, 2)

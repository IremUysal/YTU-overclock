"""Makine tipleri, sorun tanımları ve varsayılan fiyatlar.

Buradaki bütün sayılar demo için seçilmiş örnek değerlerdir, ölçüm değildir.
"""

TICK_SECONDS = 1.0        # gerçek zamanda iki ölçüm arası
SIM_MINUTES_PER_TICK = 2  # her ölçüm simülasyonda 2 dakikayı temsil eder
SHIFT_MINUTES = 8 * 60    # planlı duruşlar arası süre
WINDOW = 12               # verimlilik bu kadar ölçümün ortalamasıyla değerlendirilir
ALERT_AFTER = 12          # sapma üst üste bu kadar ölçüm sürerse uyarı açılır
RULE_LIMIT = 1.5          # kayıp, kuraldaki düzeyin bu katını aşarsa yeniden sorulur
MIN_CONFIDENCE = 0.6      # altında "neden belirsiz" denir
KWH_PER_M3_AIR = 0.11     # 1 m3 basınçlı hava için yaklaşık elektrik

TYPES = {
    # Kumaş 20 m/dk ilerler. Isıtma buhar veya gazla yapılır, kit yalnızca elektriği ölçer.
    "finishing": dict(
        label="Apre makinesi", unit="metre", worn_label="Aşınmış silindir",
        power=55.0, idle_power=32.0, standby_power=8.0,
        air=30.0, leak_air=45.0, temp=165.0, vibration=2.0,
        parts_h=1200.0, scrap=0.01, worn_scrap=0.015,
    ),
    "injection": dict(
        label="Plastik enjeksiyon", unit="parça", worn_label="Aşınmış kalıp",
        power=35.0, idle_power=20.0, standby_power=8.0,
        air=18.0, leak_air=35.0, temp=215.0, vibration=1.4,
        parts_h=360.0, scrap=0.025, worn_scrap=0.06,
    ),
    "conveyor": dict(
        label="Konveyör", unit="parça", worn_label="Aşınmış rulman",
        power=3.0, idle_power=2.6, standby_power=0.1,
        air=4.0, leak_air=12.0, temp=35.0, vibration=1.0,
        parts_h=600.0, scrap=0.004, worn_scrap=0.012,
    ),
}

MACHINES = [
    dict(id="apre-1", name="Apre 1", type="finishing", mode="Manuel"),
    dict(id="apre-2", name="Apre 2", type="finishing", mode="Yarı otomatik"),
    dict(id="enjeksiyon-1", name="Enjeksiyon 1", type="injection", mode="Yarı otomatik"),
    dict(id="konveyor-1", name="Konveyör 1", type="conveyor", mode="Manuel"),
]

CAUSES = {
    "air_leak": "Basınçlı hava kaçağı",
    "worn_tool": "Aşınmış parça",
    "idle": "Boşta çalışma",
    "unknown": "Neden belirsiz, kontrol gerekli",
}

# Arayüzden tetiklenebilen sorunlar. "overheat" modele bilerek öğretilmez:
# sistemin bilmediği bir durumda tahmin uydurmadığını göstermek içindir.
FAULTS = {
    "air_leak": "Hava kaçağı",
    "worn_tool": "Aşınmış parça",
    "idle": "Boşta çalışma",
    "overheat": "Tanımadığı bir sorun",
}

FEATURES = {
    "power": ("Güç", "kW"),
    "air": ("Basınçlı hava", "m³/saat"),
    "temp": ("Sıcaklık", "°C"),
    "vibration": ("Titreşim", "mm/s"),
    "kwh_per_part": ("Parça başına enerji", "kWh"),
    "scrap_rate": ("Fire oranı", "%"),
    "idle_ratio": ("Boşta geçen süre", "%"),
}

# Elektrik: EPDK, 4 Nisan 2026, alçak gerilim sanayi, enerji + dağıtım, vergiler hariç.
# Diğer tutarlar küçük bir atölye için varsayımdır; fabrikanın kendi değerleriyle değiştirilmelidir.
# part_cost ve profit, makinenin birimi (parça veya metre) başınadır
# profit: satış fiyatı - malzeme (üretim durunca kaybedilen tutar)
# restart_cost: onarım sonrası ayar ve ilk üretim firesi
# wake_cost: beklemeden dönüşün elektriği (aprede fanlar için yaklaşık 3 kWh)
DEFAULT_SETTINGS = {
    "energy_price": 4.81,  # TL/kWh
    "types": {
        "finishing": dict(part_cost=60.0, profit=5.0, restart_cost=1500.0, wake_cost=15.0, failure_cost=80000.0),
        "injection": dict(part_cost=30.0, profit=12.0, restart_cost=1500.0, wake_cost=40.0, failure_cost=120000.0),
        "conveyor": dict(part_cost=20.0, profit=4.0, restart_cost=100.0, wake_cost=1.0, failure_cost=25000.0),
    },
}

ACTIONS = {"continue": "Devam et", "stop": "Durdur", "hold": "Beklet"}


def cause_label(machine_type, cause):
    return TYPES[machine_type]["worn_label"] if cause == "worn_tool" else CAUSES[cause]


def feature_label(machine_type, key):
    if key == "kwh_per_part":
        return f"{TYPES[machine_type]['unit'].capitalize()} başına enerji"
    return FEATURES[key][0]

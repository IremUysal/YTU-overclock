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
    "hydraulic_press": dict(
        label="Hidrolik pres", power=22.0, idle_power=12.0, standby_power=2.0,
        air=30.0, leak_air=45.0, temp=48.0, vibration=2.0,
        parts_h=300.0, scrap=0.02, worn_scrap=0.06,
    ),
    "injection": dict(
        label="Plastik enjeksiyon", power=35.0, idle_power=20.0, standby_power=8.0,
        air=18.0, leak_air=35.0, temp=215.0, vibration=1.4,
        parts_h=360.0, scrap=0.025, worn_scrap=0.06,
    ),
    "conveyor": dict(
        label="Konveyör", power=3.0, idle_power=2.6, standby_power=0.1,
        air=4.0, leak_air=12.0, temp=35.0, vibration=1.0,
        parts_h=600.0, scrap=0.004, worn_scrap=0.012,
    ),
}

MACHINES = [
    dict(id="pres-1", name="Pres 1", type="hydraulic_press", mode="Manuel"),
    dict(id="pres-2", name="Pres 2", type="hydraulic_press", mode="Yarı otomatik"),
    dict(id="enjeksiyon-1", name="Enjeksiyon 1", type="injection", mode="Yarı otomatik"),
    dict(id="konveyor-1", name="Konveyör 1", type="conveyor", mode="Manuel"),
]

CAUSES = {
    "air_leak": "Basınçlı hava kaçağı",
    "worn_tool": "Aşınmış takım",
    "idle": "Boşta çalışma",
    "unknown": "Neden belirsiz, kontrol gerekli",
}

# Arayüzden tetiklenebilen sorunlar. "overheat" modele bilerek öğretilmez:
# sistemin bilmediği bir durumda tahmin uydurmadığını göstermek içindir.
FAULTS = {
    "air_leak": "Hava kaçağı",
    "worn_tool": "Aşınmış takım",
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
# profit: satış fiyatı - malzeme (üretim durunca kaybedilen tutar)
# restart_cost: onarım sonrası ayar ve ilk parça firesi, wake_cost: beklemeden dönüş
DEFAULT_SETTINGS = {
    "energy_price": 4.81,  # TL/kWh
    "types": {
        "hydraulic_press": dict(part_cost=60.0, profit=20.0, restart_cost=600.0, wake_cost=5.0, failure_cost=80000.0),
        "injection": dict(part_cost=30.0, profit=12.0, restart_cost=1500.0, wake_cost=40.0, failure_cost=120000.0),
        "conveyor": dict(part_cost=20.0, profit=4.0, restart_cost=100.0, wake_cost=1.0, failure_cost=25000.0),
    },
}

ACTIONS = {"continue": "Devam et", "stop": "Durdur", "hold": "Beklet"}

"""Rapor ekranındaki "Gerçek veri bulgusu" kartının sayılarını yeniden üretir.

Veri: CNC Mill Tool Wear, University of Michigan SMART Lab (Kaggle: shasun).
Veri depoya eklenmedi. ZIP'i açıp klasörünü ver:
    python research/cnc_bulgusu.py KLASOR
"""
import csv
import sys
from pathlib import Path

folder = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
files = sorted(folder.glob("experiment_*.csv"))
if not files:
    sys.exit(f"{folder} içinde experiment_*.csv bulunamadı")

power = {True: [], False: []}  # kesim yapıyor mu -> mil gücü (kW)
total = 0
for path in files:
    with open(path, newline=None) as f:
        for row in csv.DictReader(f):
            total += 1
            # Veri setinin README'sinde hatalı ölçüm belirtisi sayılan satırlar
            if float(row["M1_CURRENT_FEEDRATE"]) == 50 or round(float(row["X1_ActualPosition"])) == 198:
                continue
            power[row["Machining_Process"].startswith("Layer")].append(float(row["S1_OutputPower"]))

used = len(power[True]) + len(power[False])
print(f"{len(files)} deney, {total} satır, kullanılan {used}")
print(f"Kesim yapılmayan süre: %{100 * len(power[False]) / used:.1f}")
for cutting, label in ((True, "Kesim yaparken"), (False, "Kesim yapmazken")):
    print(f"{label} ortalama mil gücü: {sum(power[cutting]) / len(power[cutting]):.3f} kW")

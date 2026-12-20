"""Devam et / durdur seçeneklerinin kaybını açık formülle hesaplar.

Yapay zekâ burada rakam üretmez. Yalnızca girdilerin bir kısmı (onarım süresi,
arıza olasılığı) geçmiş kayıtlardan tahmin edilir.

Varsayım: "devam" seçilirse onarım planlı duruşta, üretim kaybı olmadan yapılır.
"""


def tr(value, digits=1):
    """Türkçe ondalık virgülü."""
    return f"{value:.{digits}f}".replace(".", ",")


def price(value):
    return f"{value:g}".replace(".", ",")


def hourly_loss(excess_kwh_h, energy_price, excess_scrap_h, part_cost):
    return excess_kwh_h * energy_price + excess_scrap_h * part_cost


def compare(*, excess_kwh_h, energy_price, excess_scrap_h, part_cost, hours_left,
            failure_prob=0.0, failure_cost=0.0, repair_h, parts_h, profit, restart_cost,
            repair_low_h=None, repair_high_h=None, unit="parça"):
    energy = excess_kwh_h * energy_price * hours_left
    scrap = excess_scrap_h * part_cost * hours_left
    risk = failure_prob * failure_cost
    production = repair_h * parts_h * profit
    go, stop = energy + scrap + risk, production + restart_cost
    low = repair_h if repair_low_h is None else repair_low_h
    high = repair_h if repair_high_h is None else repair_high_h
    return dict(
        hourly=round(hourly_loss(excess_kwh_h, energy_price, excess_scrap_h, part_cost), 2),
        cont=dict(total=round(go, 2), hours=round(hours_left, 2), items=[
            dict(label="Fazla enerji", tl=round(energy, 2),
                 formula=f"{tr(excess_kwh_h)} kWh/saat × {price(energy_price)} TL × {tr(hours_left)} saat"),
            dict(label="Fazla fire", tl=round(scrap, 2),
                 formula=f"{tr(excess_scrap_h)} {unit}/saat × {price(part_cost)} TL × {tr(hours_left)} saat"),
            dict(label="Arıza riski", tl=round(risk, 2),
                 formula=f"%{tr(failure_prob * 100)} × {tr(failure_cost, 0)} TL"),
        ]),
        stop=dict(total=round(stop, 2), hours=round(repair_h, 2),
                  low_h=round(low, 2), high_h=round(high, 2),
                  low=round(low * parts_h * profit + restart_cost, 2),
                  high=round(high * parts_h * profit + restart_cost, 2), items=[
            dict(label="Yapılamayan üretim", tl=round(production, 2),
                 formula=f"{tr(repair_h, 2)} saat × {parts_h:.0f} {unit} × {price(profit)} TL"),
            dict(label="Yeniden başlatma", tl=round(restart_cost, 2), formula="Ayarlar'daki sabit tutar"),
        ]),
        cheaper="stop" if stop < go else "continue",
        difference=round(abs(go - stop), 2),
    )

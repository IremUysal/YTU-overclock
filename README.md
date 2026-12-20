# Overclock

KOBİ'lerdeki manuel ve yarı otomatik makinelere takılan retrofit cihazının verisini izler. Makine optimum aralığın dışına çıkınca olası nedeni bulur, **devam etmenin ve durdurmanın tahmini kaybını** karşılaştırır ve karar vericiye sorar. Karar istenirse kurala dönüşür ve aynı tipteki bütün makinelere uygulanır.

> Bu sürümde donanım yoktur. Makineler, geçmiş kayıtlar ve başlangıç fiyatları **simülasyondur**.

## Çalıştırma

Tek gereken Python 3.9+. Derlenmiş arayüz depoda hazır, Node.js gerekmez.

```bash
bash start.sh     # macOS / Linux
start.bat         # Windows
```

Sonra http://localhost:8000 adresini aç. İlk kurulum internet ister, sonrası çevrimdışı çalışır.

**Telefondan açmak için** bilgisayar ve telefon aynı ağda olmalı. `HOST=0.0.0.0 ./start.sh` ile başlat, telefonda `http://BILGISAYAR_IP:8000` adresine git. Uygulamada giriş ekranı yoktur, bu yüzden yalnızca güvendiğin ağda kullan.

## 2 dakikalık demo

1. **Canlı:** Dört makine "Sorun yok" gösterir. Demo panelinden planlı duruşa kalan süreyi 6 saat yap.
2. Apre 1 için **Aşınmış parça** başlat. Yaklaşık 15 saniye sonra uyarı gelir.
3. **Uyarılar:** Nedeni ve iki kayıp tahminini göster, "Hesabı göster" ile formülü aç.
4. "Bu kararı kural yap" seçeneğini işaretle ve **Durdur**'a bas.
5. Aynı sorunu Apre 2'de başlat. Sistem kuralı kendisi uygular.
6. Enjeksiyon 1'de **Tanımadığı bir sorun** başlat. Sistem neden uydurmaz, kontrol ister.
7. **Rapor:** Önlenen tahmini kaybı ve karar geçmişini göster.

Simülasyonda 1 saniye 2 dakikadır. Anlatırken **Duraklat** düğmesini kullanabilirsin. Her provadan sonra **Simülasyonu sıfırla** ile temiz başla.

## Nasıl çalışır?

| Adım | Yöntem | Dosya |
|---|---|---|
| Ölçüm | Simülatör veya gerçek cihaz | `backend/app/simulator.py` |
| Optimum aralık | Makine tipinin normal verisinden öğrenilir | `backend/app/efficiency.py` |
| Neden tahmini | Random Forest, tanımadığı durum için Local Outlier Factor | `backend/app/efficiency.py` |
| Onarım süresi, arıza olasılığı | Geçmiş kayıtların ortancası ve oranı | `backend/app/db.py` |
| Kayıp hesabı | Açık formül, yapay zekâ rakam üretmez | `backend/app/loss.py` |
| Uyarı, karar, kural | Durum makinesi | `backend/app/engine.py` |
| Arayüz | React, WebSocket | `frontend/src` |

```
DEVAM = (fazla enerji × enerji fiyatı + fazla fire × parça maliyeti) × planlı duruşa kalan saat
        + arıza olasılığı × arıza maliyeti
DUR   = onarım süresi × parça/saat × parça başı kâr + yeniden başlatma maliyeti
```

"Devam" seçeneği, onarımın planlı duruşta üretim kaybı olmadan yapılacağını varsayar. Boşta çalışmada süre, planlı duruş yerine tahmini beklemedir.

**Başlangıç değerleri:** Elektrik 4,81 TL/kWh, EPDK'nın 4 Nisan 2026 alçak gerilim sanayi tarifesidir (enerji ve dağıtım, vergiler hariç). Üretim hızı, parça maliyeti, kazanç, başlatma ve arıza tutarları küçük bir atölye için **varsayımdır**. Ayarlar ekranından değiştirilebilir. Rapordaki aylık ve yıllık etki, girilen makine sayısı, sorun sıklığı ve yanlış karar oranına bağlı bir senaryodur.

**Makineler:** İki apre makinesi (kumaş, metre), bir plastik enjeksiyon ve bir konveyör (parça). Apre hızı 20 m/dk alındı. Aprede ısıtma buhar veya gazla yapılır; bu sürüm yalnızca elektriği hesaplar, ısı kaybını hesaplamaz.

**Kuralın sınırları:** Kural yalnızca aynı makine tipi ve aynı sorunda geçerlidir. Kayıp, kuraldaki düzeyin 1,5 katını aşarsa sistem yeniden sorar. Nedeni belirsiz sorun kurala dönüşemez.

## Kişiselleştirme

Ayarlar ekranından adını, işletme adını, rengi, açık veya koyu görünümü ve makine adlarını değiştirebilirsin. Makine adları sunucuda, diğerleri o tarayıcıda saklanır.

## Gerçek cihaz bağlamak

Sunucuyu `DEVICE_KEY` ile başlat, cihazdan (örneğin ESP32) ölçüm gönder:

```bash
curl -X POST http://localhost:8000/api/machines/apre-1/readings \
  -H "X-Device-Key: $DEVICE_KEY" -H "Content-Type: application/json" \
  -d '{"power_kw":55.2,"air_m3h":30,"temp_c":165,"vibration_mms":2.0,"parts":40,"scrap":0,"interval_min":2}'
```

`parts` ve `scrap`, son ölçümden beri sayılan parça (aprede metre) miktarıdır; `interval_min` o sürenin dakikasıdır. Veri geldikçe o makinede simülasyon durur. Sistem **gerçek makineye durdurma komutu göndermez**, kararı operatör uygular. Gerçek makinede optimum aralığın o makinenin kendi verisiyle yeniden öğrenilmesi gerekir.

## Arayüzü değiştirmek

Node.js 20.19+ (veya 22.12+) gerekir. `frontend/src` içinde değişiklik yaptıktan sonra yeniden derle:

```bash
cd frontend && npm ci && npm run build
```

## Testler

```bash
cd backend && ../.venv/bin/python -m pytest
```

## Gerçek veri bulgusu

Rapor ekranındaki kart, [CNC Mill Tool Wear](https://www.kaggle.com/datasets/shasun/tool-wear-detection-in-cnc-mill) verisinden hesaplandı (Michigan Üniversitesi SMART Lab, 18 deney). Tezgâh sürenin %27,5'inde kesim yapmıyordu, mil motoru ise neredeyse aynı gücü çekti (0,174 ve 0,176 kW). Veri laboratuvardandır ve bu sürenin bir kısmı zorunlu harekettir.

Veri depoda yoktur. Sayıları yeniden üretmek için ZIP'i açıp çalıştır: `python research/cnc_bulgusu.py KLASOR`

Aynı veride aşınmış takım tespitini de denedik. Satırlar karışık bölününce doğruluk %99 çıktı, ama model görmediği deneylerde güvenilir sonuç vermedi. Bu yüzden uygulamadaki model simülasyon verisiyle eğitilir ve gerçek saha başarısı iddia edilmez.

## Sınırlamalar

- Modeller sentetik veriyle eğitildi, gerçek fabrikadaki doğruluğu bilinmiyor.
- "Önlenen tahmini kayıp", seçilen kararın diğer seçeneğe göre farkıdır, ölçülmüş tasarruf değildir.
- Kullanıcı girişi ve yetkilendirme yoktur.

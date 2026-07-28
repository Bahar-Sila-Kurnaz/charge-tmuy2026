# CHARGE — TÜRKSAT TMUY 2026 SİGMA Görevi — Yazılım Tasarım Dokümanı

Takım No: **782777**
Kapsam: Uçuş yazılımı (SpeedyBee F405 V3 / ArduPilot) + Yer istasyonu yazılımı + IoT istasyonu (Arduino Nano)
Not: Bu doküman görev listesindeki her madde tamamlandıkça güncellenir; QR hazırlığı için referans olarak kullanılır.

## 0.1 KARAR KAYDI — Takım arkadaşının "Yazılım Sistem Planı" ile karşılaştırma (27 Temmuz 2026)

Takım arkadaşımızın ayrı bir Claude oturumuyla hazırladığı doküman incelendi. Ortak/uyumlu noktalar: failsafe eşiği (16m/s+10sn), video zinciri (RPi Cam→Zero2W TV-out→VTX→OTG→OpenCV), LoRa modülleri, Arduino'nun salt köprü olması. Farklılıklar ve kararlar:

1. **Mimari (Pi Zero 2W var mı yok mu) — KARARIMIZ: KORUNDU.** Diğer plan, F405'in stok ArduCopter ile doğrudan LoRa'ya bağlanıp özel kod olmadan çalışmasını öngörüyor ("Lua yok, kendi kod yazmıyoruz"). Bu, stok ArduCopter'ın MAVLink üretmesiyle şartnamenin istediği özel CSV telemetri formatı arasındaki farkı açıklamıyor ve en kritik olarak **BONUS-2 S2D-IoT görevini** (Md.37: uydu kodu SD'ye kaydedip IoT istasyonuna yönlendirecek) karşılayamıyor — bu aktif bir aktarma işlemi, salt parametreyle yapılamaz. Bizim Pi Zero 2W + Python (MAVLink köprüsü) çözümümüz bu boşluğu dolduruyor ve zaten çalışan/test edilmiş kodumuz var. Devam ediyoruz.
2. **ARAS hane sayısı — KESİNLEŞTİ: 4 hane.** Diğer plan şartnamedeki "5 haneli" ifadesini harfiyen alıp kendi kurguladığı 5 kategoriyi (güç/sensör/haberleşme/failsafe/faz) kullanmış; bunlar şartnamede geçmiyor. Madde 2.2'nin kendi 4 maddesi (Hız/GPS/Ayrılma/Acil Paraşüt) ve örnekleri (`<0000>`,`<0100>`,`<0001>`) 4 haneli — bizim uygulamamız zaten buna uygun, değişiklik gerekmedi.
3. **BONUS-1 tanımı — düzeltme notu.** Diğer plan BONUS-1'i "GPS hedefine güdümlü hassas iniş" sanmış; şartname Md.36 aslında "Konum Koruma" yani 200m'de 10 sn sabit kalma (hedefe gitme değil). Bizim uygulamamız zaten doğru tanımla yazıldı.
4. **CRC alanı eklenmiyor.** Diğer plan pakete bir CRC alanı öneriyor. Reddedildi: (a) LoRa modülleri (SX1262/E22) RF katmanında zaten kendi CRC'sini yapıyor, (b) şartname Md.2.4 paket alan listesi kapalı/sabit — ekstra alan eklemek format uyumsuzluğu / %2 kesinti riski yaratır. Bozuk veriye karşı zaten validasyon var (bkz. 1.5).
5. **Baud rate — KESİNLEŞTİ: 9600.** Diğer plan net bir değer vermemiş (9600/57600 örnek). Yazılım tarafı tek elden yönetildiği için ekibe danışmadan karar verildi: 9600 (SoftwareSerial güvenilirliği + E22 fabrika varsayılanı + paket boyutumuz için fazlasıyla yeterli bant genişliği — detay bkz. 1.6). `yer_istasyonu.py` ve `iot_istasyonu.ino` güncellendi.
6. **Alınan iyi fikirler:** repo yapısı önerisi (flight/gcs/iot/shared/docs/logs) makul, ekip GitHub'a taşınırken kullanılabilir. Video thread ayrımı uyarısı haklıydı — yer_istasyonu.py'de düzeltildi (bkz. v1.5 not defteri).

## 0. MİMARİ REVİZYON (önemli — elektronik ekiple paylaşılmalı)

ArduPilot geliştiricileri, F4-serisi kartlarda (SpeedyBee F405 V3 dahil) Lua scripting'in kaynak yetersizliğinden dolayı pratikte çalışmadığını belirtiyor (bkz. discuss.ardupilot.org, Nisan 2024 konusu). Bu yüzden anten referans dokümanındaki "ArduPilot/ARAS/sensörler F405 üzerinde" planı revize edildi:

- **F405 V3**: Standart, değiştirilmemiş ArduPilot Copter firmware çalışır. Sadece uçuş stabilizasyonu/motor kontrolü (native, scripting gerekmiyor). MAVLink üzerinden companion computer'a (Pi) veri/komut alışverişi yapar.
- **Raspberry Pi Zero 2W**: Artık sadece video değil, SİGMA'ya özel TÜM mantığın (ARAS, telemetri paketleme, LoRa haberleşme, komut işleme, SD log, ayrılma/paraşüt karar mantığı) yürütüldüğü ana beyin. Python ile yazılır.
- **Donanım etkisi (elektronik ekiple konuşulmalı):** E22-900T22S LoRa modülünün UART'ı artık F405'e değil, **Pi Zero 2W'nin UART pinlerine** bağlanmalı. Ayrıca ayrılma servosu (MG90S) ve varsa acil paraşüt aktüatörü Pi'den GPIO/PWM ile veya F405 üzerinden MAVLink DO_SET_SERVO komutuyla sürülebilir — bu ayrıntı Task #8/#9'da netleştirilecek.

## 2. Geliştirme Ortamları — DEVAM EDİYOR

Sıra: (1) Yer istasyonu Python/PyQt6 [donanım gerektirmiyor, önce bu], (2) Pi Zero 2W Python ortamı, (3) F405/ArduPilot (Mission Planner), (4) Arduino IDE (IoT Nano + yer istasyonu USB-seri köprü).

---

## 1. Telemetri / Komut Protokolü — TAMAMLANDI

### 1.1 RF Katmanı
- 3 LoRa modülü (uydu: E22-900T22S / yer istasyonu: E22-900T22D / IoT istasyonu: MRTK-Q868-40 üzerindeki modül) **aynı kanal, aynı baud rate, transparan (broadcast) modda** çalışacak.
- Fixed-point/adresli mod KULLANILMIYOR — UART'a yazılan byte'lar doğrudan karşı taraf UART'ında okunur, ekstra adres/kanal header'ı yok.
- **Baud rate: 9600 8N1 — KESİNLEŞTİ (27 Temmuz 2026).** Sebep: yer istasyonu ve IoT istasyonundaki Arduino köprüleri muhtemelen SoftwareSerial kullanacak (donanımsal UART USB'ye ayrılmış); SoftwareSerial 115200'de AVR'de (16MHz Nano/Uno) güvenilir değil, bit kaybı riski var. 9600 hem SoftwareSerial için güvenli hem E22 modüllerinin fabrika varsayılanı hem de paket boyutumuz (~200 byte, 1 Hz) için fazlasıyla yeterli — gerçek darboğaz zaten LoRa'nın hava veri hızı, UART hızı değil. `yer_istasyonu.py` ve `iot_istasyonu.ino` zaten bu değerde.
- Üç düğüm de aynı RF alanında birbirinin trafiğini duyar; yönlendirme tamamen yazılım (satır prefix'i) seviyesinde yapılır.

### 1.2 Telemetri Paketi (uydu → yer istasyonu, 1 Hz)

```
<PAKET_NO>,<STATU>,<HATA_KODU>,<TARIH_SAAT>,<BASINC>,<YUKSEKLIK>,<INIS_HIZI>,<SICAKLIK>,<PIL_GERILIMI>,<LAT>,<LON>,<GPS_ALT>,<PITCH>,<ROLL>,<YAW>,<RHRHRH>,<TAKIM_NO>\n
```

Örnek:
```
142,4,0000,25.07.2026 14:32:07,101325,873.4,9.2,18.6,7.41,39.925018,32.836956,880.2,-2.3,1.1,15.7,2R0G1B,782777
```

| Alan | Tip / Format | Birim |
|---|---|---|
| PAKET_NO | int, 1'den başlar, artan | - |
| STATU | int, 0-5 (0:Uçuşa Hazır, 1:Yükselme, 2:Model Uydu İniş, 3:Ayrılma, 4:Görev Yükü İniş, 5:Kurtarma) | - |
| HATA_KODU | 4 haneli 0/1 string (iniş hızı, konum, ayrılma, acil paraşüt) | - |
| TARIH_SAAT | `GG/AA/YYYY SS:DD:SS` (nokta değil eğik çizgi — şartname metniyle birebir) | - |
| BASINC | int | Pa |
| YUKSEKLIK | float, 1 ondalık | m |
| INIS_HIZI | float, 2 ondalık | m/s |
| SICAKLIK | float, 1 ondalık | °C |
| PIL_GERILIMI | float, 2 ondalık | V |
| LAT / LON | float, 6 ondalık | derece |
| GPS_ALT | float, 1 ondalık | m |
| PITCH / ROLL / YAW | float, 1 ondalık | derece |
| RHRHRH | 6 karakter (Bonus-2 aktif), boş olabilir | - |
| TAKIM_NO | 782777 (sabit) | - |

### 1.3 Komut Paketleri (yer istasyonu → uydu)

```
CMD,ZERO\n              -> yükseklik referansını 0 m olarak ayarla (Uçuş Günü Planı Md.4.4/4)
CMD,SEP\n                -> manuel ayrılma komutu
CMD,PARA\n               -> manuel acil paraşüt komutu
CMD,S2D,<KOD>\n           -> S2D-IoT şifresi, format [0-2]R[0-2]G[0-2]B, örn: CMD,S2D,2R0G1B
```
(Not: "IOT" değil "S2D" adı kullanılıyor — yer istasyonu kodunda ve şartnamenin kendi "S2D-IOT" adlandırmasıyla tutarlı olsun diye.)

### 1.4 IoT'ye Aktarım (uydu → IoT istasyonu)

```
S2D,<KOD>\n
```

### 1.5 Parser Mantığı (her düğümde)
- Satır rakamla başlıyor → telemetri paketi
- `CMD,` ile başlıyor → komut (sadece uydu işler)
- `S2D,` ile başlıyor (CMD öneki olmadan) → IoT relay (sadece IoT istasyonu işler)
- Diğer düğümler kendini ilgilendirmeyen satırları yok sayar.

### 1.7 Yer İstasyonu Yazılımı — Durum Notu
Bahar'ın önceden hazırladığı yer istasyonu kodu incelendi (PyQt6, tek sayfa, ARAS paneli, gerçek zamanlı grafikler, 2D duruş göstergesi, CSV loglama, video kayıt, komut merkezi — Görev #15-21'in büyük kısmını zaten karşılıyor). Bulunan ve düzeltilen sorunlar:
- Komut string formatı yukarıdaki protokolle hizalandı (virgül + `\n`).
- Kamera artık sabit index 0 değil, seçilebilir (yarışma laptopunda dahili webcam ile OTG video alıcısının karışma riski vardı).
- BAUD_RATE=9600 — KESİNLEŞTİ, LoRa modülleri konfigüre edilirken bu değer kullanılacak (bkz. 1.6).

### 1.6 Açık Nokta / Yapılacak
- [ ] **BLOKE — fiziksel donanım bekleniyor.** LoRa modüllerinin konfigürasyonu (kanal, baud, transparan mod) fiziksel erişim gerektirir: M0/M1 pinleri konfigürasyon moduna alınıp (M0=LOW, M1=HIGH), modül 9600 8N1 UART ile bilgisayara bağlanır, ardından register-write komut çerçevesi (klasik metin "AT" komutu değil, ikili/binary frame) gönderilir. Modüller elde olmadan bu adım yapılamaz. Modüller elinize geçtiğinde: ya EBYTE'ın resmi "RF Setting Assistant" GUI aracı ile ya da Arduino/Python üzerinden xreef'in EByte_LoRa_E22_Series kütüphanesiyle yapılabilir.

---

## 2. Geliştirme Ortamları — DEVAM EDİYOR

## 3-14. Uçuş Yazılımı — DEVAM EDİYOR (ucus_yazilimi.py)

Pi Zero 2W'de çalışacak, şu an mock sensör/LoRa katmanlarıyla test edilebilir durumda:
- #4 Telemetri paketleme — TAMAMLANDI
- #5 Paket no/zaman kalıcılığı (ucus_durum.json) — TAMAMLANDI, test edildi (restart sonrası devam ediyor)
- #6 ARAS (artık otoriter kaynak burası) — TAMAMLANDI
- #7 SD log — TAMAMLANDI
- #8 Ayrılma tetikleme (otonom 1000m±10m + CMD,SEP) — mantık TAMAM, MG90S servo donanım kodu bekliyor
- #9 Acil paraşüt (16m/s>10sn, 100m üzeri zorunlu, CMD,PARA) — mantık TAMAM, motor durdurma/tetikleyici donanım kodu bekliyor
- #11 BONUS-1 tespiti — mantık TAMAM; fiili hover uygulaması ArduPilot flight mode'da (#10) olacak
- #12 BONUS-2 S2D iletimi (+ RHRHRH telemetri alanına yansıması) — TAMAMLANDI, test edildi
- `LoRaBaglantisi` artık gerçek pyserial destekliyor (`LORA_PORT=None` iken otomatik MOCK). Gerçek port ile (socat pty üzerinden simüle edilerek) gönderim, alım ve parçalı/bölünmüş satır birleştirme test edildi, hepsi geçti. Donanım gelince tek yapılacak: `LORA_PORT`'u gerçek port adıyla doldurmak.
- #14 İniş sonrası davranış (60 sn telemetri + buzzer) — TAMAMLANDI, test edildi
  - Not: şartname madde 27 "en az 10 sn", sf.7 anlatımı "1 dk sonunda otomatik sonlandırılacak" diyor; çelişkili değil, 60 sn olarak sabitlendi (10 sn'lik minimumu zaten kapsıyor).
- #3 Sensör bench test, #10 SİGMA iniş kontrolü, #13 Video pipeline — donanım (Pi/F405/kamera) bekliyor

## 15-21. Yer İstasyonu Yazılımı — BEKLEMEDE

## 22. IoT İstasyonu (Arduino Nano) — DEVAM EDİYOR (iot_istasyonu.ino)

SoftwareSerial (D2/D3) üzerinden LoRa'dan "S2D,<kod>" satırını okuyor, doğruluyor,
Robo90 röle kartını (RELE_KIRMIZI/YESIL/MAVI_PIN = 5/6/7, varsayılan aktif-LOW)
millis() tabanlı non-blocking flashing dahil sürüyor. Bu ortamda Arduino
derleyicisi olmadığı için elle gözden geçirildi, gerçek donanımda test
edilmedi. Açık noktalar:
- [ ] Röle kartının aktif-LOW/aktif-HIGH olduğu doğrulanmalı (RELE_AKTIF_LOW sabiti).
- [ ] LoRa modülünün gerçek UART pinleri/baud rate'i (LORA_BAUD=9600) donanım
      konfigürasyonuyla eşleştirilmeli.
- [x] Arduino IDE'de "Doğrula" ile derleme kontrolü — TAMAMLANDI (28 Temmuz 2026), hatasız geçti. Flash: 5806/30720 byte (%18), RAM: 347/2048 byte (%16) — rahat.
- [ ] Gerçek donanımda (Nano + LoRa modül + Robo90) yükleyip test etmek — donanım bekliyor.

## Donanım Hazırlık Checklist (27 Temmuz 2026 itibariyle açık kalan)

| Donanım | Bloke ettiği görev(ler) |
|---|---|
| Takım PCB'si (S modülü buna lehimlenecek) | #25 (S modülü), dolayısıyla tam #23 |
| Raspberry Pi Zero 2W (fiziksel kart) | #3, #13, #8/#9/#11'in donanım kısmı, #23 |
| SpeedyBee F405 V3 + 4x motor/ESC | #10, #8/#9'un motor durdurma kısmı, #23 |
| Sensörler (QMC5883L, MS5611, SAM-M8Q, SHT31, INA226) | #3 |
| MG90S servo | #8'in donanım kısmı |
| RPi Camera V2 + RushFPV Max Solo VTX + Cherry 2 anten | #13 |
| Foxeer Lollipop 4 + EWRF OTG alıcı | Yer istasyonu tarafı gerçek video testi |
| Arduino Nano + Robo90 + LED + MRTK-Q868-40 anten + IoT LoRa modülü | #22'nin donanım testi |
| Buzzer, pil, UBEC, kablolar, montaj | #23 |
| (E22-900T22D — ZATEN ELDE, PCB gerekmiyor) | İstenirse şimdi tek başına konfigüre edilebilir |

## 23-24. Entegrasyon ve Test — BEKLEMEDE

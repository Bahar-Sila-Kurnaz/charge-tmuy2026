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

### 1.6 LoRa Modül Konfigürasyonu — E22-900T22D (D modülü) TAMAMLANDI (29 Temmuz 2026)

D modülü (elde zaten mevcut olan, PCB gerektirmeyen taraf) USB-TTL adaptör + Ebyte'ın resmi RF_Setting(E22-E9X(SL)) V3.5 yazılımıyla okundu ve doğrulandı. Okunan/kesinleşen değerler:

| Parametre | Değer | Not |
|---|---|---|
| Baud Rate | 9600bps | zaten fabrika varsayılanı, bizim kararımızla (bkz. 1.1) birebir uyuşuyor |
| Parity | 8N1 | standart, değiştirilmedi |
| Air Rate | 2.4Kbps | fabrika varsayılanı, paket boyutumuz için yeterli |
| Packet Size | 240 Bytes | değiştirilmedi |
| Tran Mode | Normal (=Transparent/broadcast) | fixed-point DEĞİL — bizim istediğimiz mod |
| **Channel** | **18** | **ÖNEMLİ: S modülü (E22-900T22S) PCB'ye lehimlenip konfigüre edilirken AYNI kanal (18) kullanılmalı, yoksa iki modül birbirini duyamaz.** |
| Addres / NET ID / Key | 0 / 0 / 0 | transparan modda kullanılmıyor, dokunulmadı |

Sonuç: D modülü ek bir değişiklik yapılmadan zaten istediğimiz konfigürasyona sahipti; "Set Param" ile yazma+"Get" ile doğrulama döngüsü yapıldı, değerler stabil. S modülü geldiğinde tek yapılacak: aynı RF_Setting yazılımıyla Channel=18, Baud=9600, Tran Mode=Normal olacak şekilde ayarlamak.

---

## 2. Geliştirme Ortamları — DEVAM EDİYOR

## 3-14. Uçuş Yazılımı — DEVAM EDİYOR (ucus_yazilimi.py)

Pi Zero 2W'de çalışacak, şu an mock sensör/LoRa katmanlarıyla test edilebilir durumda:
- #4 Telemetri paketleme — TAMAMLANDI
- #5 Paket no/zaman kalıcılığı (ucus_durum.json) — TAMAMLANDI, test edildi (restart sonrası devam ediyor)
- #6 ARAS (artık otoriter kaynak burası) — TAMAMLANDI
- #7 SD log — TAMAMLANDI
- #8 Ayrılma tetikleme (otonom 1000m±10m + CMD,SEP) — **TAMAMLANDI (30 Temmuz 2026)**. `MavlinkBaglantisi.servo_ayarla()` ile MAV_CMD_DO_SET_SERVO kanal 6'ya PWM gönderiyor (1100=kilitli, 1900=serbest). Görev başında servo kilitli konuma alınıyor. Sahte MAVLink cihazı (socat pty + pymavlink) ile uçtan uca test edildi, komut doğru parametrelerle FC'ye ulaştı. Kalan: servonun fiziksel olarak M6 pedine lehimlenmesi.
- #9 Acil paraşüt (16m/s>10sn, 100m üzeri zorunlu, CMD,PARA) — **TAMAMLANDI (30 Temmuz 2026)**. `MavlinkBaglantisi.parasutu_ac()` ile MAV_CMD_DO_PARACHUTE(param1=2) gönderiyor; CHUTE_OPTIONS bit1=0 sayesinde FC önce disarm edip sonra bırakıyor, ayrı motor durdurma komutu gerekmiyor. Aynı testte doğrulandı. Kalan: paraşüt mekanizmasının fiziksel yapımı + CHUTE_SERVO_ON/OFF ayarı.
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
| ~~Raspberry Pi Zero 2W~~ → **Pi Zero W v1.1** | ✅ ELDE (4 Ağustos 2026). Kart değişti, bkz. Bölüm 27. Kalan: OS kurulumu + microSD kart. Hâlâ bloke ettikleri: #3b, #13, #23 |
| microSD kart (Pi için, en az 8 GB) | Pi'nin işletim sistemi — Pi'yi kullanılabilir kılan ilk şart |
| USB OTG adaptörü (micro-USB erkek → USB-A dişi) | F405'in Pi'ye USB ile bağlanması (bkz. 27.3) |
| ~~SpeedyBee F405 V3 + 4x motor/ESC~~ | ✅ ELDE — tezgah kurulumu TAMAMLANDI (30 Temmuz 2026, bkz. Bölüm 26). #10'un gerçek uçuş kısmı hâlâ pervane/çerçeve/RC/şarjlı pil bekliyor. |
| microSD kart (F405 için) | FC dataflash logları → #10 PID tuning, titreşim analizi |
| Pervaneler + monte çerçeve + RC verici/alıcı seti | #10'un gerçek uçuş testi |
| **SAM-M8Q (GPS) — BLOKE** | Elde ama **çıplak modül** (kastellasyon pedli, jumper takılamaz) → takım PCB'sine lehimlenmesi şart. E22-900T22S ile aynı durumda. #3a'nın GPS kısmını ve dolayısıyla #10/#11'in konum bağımlı kısımlarını bloke ediyor. |
| ~~QMC5883L (pusula)~~ | ✅ ELDE ve KULLANILABİLİR — GY-271/HW-246 breakout kartı, pinleri hazır (VCC/GND/SCL/SDA/DRDY). F405'in SDA/SCL/3V3/G pedlerine lehimlenip kalibre edilebilir. |
| MS5611, SHT31, INA226 | #3 (MS5611 opsiyonel: F405'te dahili SPL06 barometre var) |
| MG90S servo | #8'in donanım kısmı |
| ~~RPi Camera V2~~ | ✅ ELDE (Camera Module V2.1 / IMX219, 4 Ağustos 2026) — **ama kablosu Pi Zero'ya uymuyor**, aşağıya bak |
| **15 pin → 22 pin kamera kablosu ("Pi Zero kamera kablosu")** | #13 — Pi Zero serisi 22 pinli 0.5 mm aralıklı dar CSI konnektörü kullanıyor; kameranın standart 15 pinli 1 mm kablosu fiziksel olarak oturmuyor. Ucuz bir parça ama olmadan kamera hiç bağlanamaz. |
| RushFPV Max Solo VTX + Cherry 2 anten | #13 |
| Foxeer Lollipop 4 + EWRF OTG alıcı | Yer istasyonu tarafı gerçek video testi |
| ~~Arduino Nano + Robo90 + LED + MRTK-Q868-40 anten + IoT LoRa modülü~~ | ✅ Parçalar tamam (6 Ağustos 2026): 2 adet Arduino Nano V3.0 elde, röle kartı **4 Way 5V Relay Module** (kodda "Robo90" diye geçiyor, pin ataması aynı kalabilir — aktif-LOW doğrulanacak), MRTK-Q868-40 anten ve E22-900T22D-V2 modülü elde. Kalan: LED'ler ve montaj/test. |
| Buzzer, pil, UBEC, kablolar, montaj | #23 |
| ~~(E22-900T22D — ZATEN ELDE, PCB gerekmiyor)~~ | ✅ TAMAMLANDI (29 Temmuz 2026) — Channel=18, Baud=9600, Tran Mode=Normal olarak konfigüre edildi |

## 26. F405 V3 TEZGAH KURULUMU — TAMAMLANDI (30 Temmuz 2026)

SpeedyBee F405 V3 + 4 motor/ESC eldeydi, pervanesiz tezgah kurulumu yapıldı. Firmware yüklendi, parametreler girildi, motorlar test edildi. **Doğrulanmış parametre dosyası: `flight/params/charge_v1.0_dogrulanmis.param`** — bu artık geçerli sürüm; `charge_v0.1_taslak.param` tarihsel referans olarak kalıyor, KULLANILMAMALI (içinde yanlış FRAME_TYPE ve pil eşikleri var).

### 26.1 İlk firmware yükleme — DFU zorunluydu (kritik prosedür notu)

Board fabrikadan **Betaflight** ile geliyor. Mission Planner'ın normal "SETUP > Install Firmware" akışı bu durumda ÇALIŞMIYOR ("ERROR: No Response from board" / "Force Bootloader → Connection failed"), çünkü board'da henüz ArduPilot bootloader'ı yok. Resmi ArduPilot dokümanının belirttiği yol izlendi:

1. `arducopter_with_bl.hex` indirildi (https://firmware.ardupilot.org/Copter/stable/speedybeef4v3/ — **`with_bl` olan sürüm şart**, normal `.apj` işe yaramaz).
2. Board BOOT butonuna basılı tutularak USB'ye takıldı (DFU modu).
3. STM32CubeProgrammer ile `.hex` yazıldı.
4. Sonrasında board Aygıt Yöneticisi'nde **"ArduPilot (COMx)"** olarak göründü, Mission Planner normal şekilde bağlandı.

Bundan SONRAKİ firmware güncellemeleri normal Mission Planner akışıyla (`.apj`) yapılabilir; DFU sadece ilk geçiş için gerekliydi. İkinci bir board alınırsa aynı prosedür tekrarlanacak.

### 26.2 Düzeltilen/kesinleşen parametreler

| Parametre | Taslaktaki (yanlış) | Doğrulanmış | Gerekçe |
|---|---|---|---|
| FRAME_TYPE | 1 (X) | **12 (BetaFlightX)** | Resmi ArduPilot SpeedyBee F405 V3 dokümanı: Betaflight'tan gelen kartlarda M1-M4 zaten BetaFlightX düzeninde kablolu. Boot mesajı "Frame: QUAD/BF_X" ile doğrulandı. |
| MOT_PWM_TYPE | (yazılmamıştı) | **6 (DShot600)** | Stack'in BLHeli_S ESC'si normal PWM ile hiç yanıt vermedi; DShot600'e geçince motorlar döndü. **Bu değişiklik board yeniden başlatılmadan devreye girmiyor** — boot mesajında `RCOut: DS600:1-4 PWM:5-8` görülmesi doğrulama kriteri. |
| BATT_LOW_VOLT | 6.6 | **21.0** | Pil 6S (22.2V nominal, 5000mAh 35C). Hücre başı 3.5V. |
| BATT_CRT_VOLT | 6.2 | **19.8** | Hücre başı 3.3V. |
| CHUTE_TYPE | (belirsiz) | **10 (servo)** | MG90S servolar elde; paraşüt servo ile açılacak. |
| SERVO5_FUNCTION | — | **27** | Çıkış 5 = paraşüt bırakma servosu. |
| SERVO6_FUNCTION | — | **0 (Disabled)** | Çıkış 6 = ayrılma servosu. Disabled olması ŞART: ArduPilot'ta MAV_CMD_DO_SET_SERVO ancak function=0 (veya RCPassThru/RCINx) olan çıkışları sürebiliyor. Pi Zero 2W ayrılmayı bu kanal üzerinden tetikleyecek. |

Çıkış bölüşümü nihai hali: **1-4 → motorlar (DShot600, group1)**, **5-8 → servolar (normal PWM, group2)**, 9 → NeoPixel. Aynı grup içindeki kanallar aynı protokolü kullanmak zorunda olduğu için bu ayrım şart.

### 26.3 Yapılan testler

- **Accel kalibrasyonu** — yapıldı ("Calibration successful"). Not: "trim over maximum of 10 degrees" uyarısı çıktı, board tam düz olmayan bir yüzeydeydi; çerçeve monte edildikten sonra tekrarlanmalı.
- **Motor testi (pervanesiz, throttle %15, 6S pil bağlı)** — GEÇTİ:
  - Dört motorun hepsi yanıt verdi, her buton farklı bir motoru döndürdü (ölü/çift motor yok).
  - A ve C aynı yönde (CCW), B ve D aynı yönde (CW), çapraz çiftler doğru → standart quad X dönüş şeması sağlanıyor.
  - Throttle %5 ile motorlar dönmüyor, %15 gerekiyor (pervanesiz). Mission Planner'ın Throttle/Duration alanları her bağlantıda 5/2'ye sıfırlanır, parametre değil — her testte elle girilmeli.

### 26.4 Açık kalan uyarılar (bilinçli, engelleyici değil)

- `PreArm: Compass 1 not healthy` → harici pusula (QMC5883L) henüz bağlı değil. Board'un dahili pusulası YOK (resmi doküman teyit ediyor), I2C SDA/SCL pedlerine harici pusula bağlanacak. Sensörler gelince çözülecek (#3).
- `PreArm: RC not found` → RC alıcı yok. Gerçek uçuş testi (#10) için manuel müdahale imkanı adına bir RC verici/alıcı seti gerekli.
- `Failed to create log directory /APM/LOGS : ENOSPC` → board'da microSD kart yok. **Bir microSD kart takılmalı** — şartnamenin SD log şartı Pi tarafında karşılanıyor ama FC'nin dataflash logları PID tuning (#10) ve titreşim analizi için gerekli.
- `CHUTE_SERVO_ON` / `CHUTE_SERVO_OFF` → varsayılanda bırakıldı; paraşüt bırakma mekanizması fiziksel olarak yapıldığında, Mission Planner'ın Servo/Relay sekmesinden PWM değeri elle gezdirilip mekanizmayı güvenilir açan değer bulunarak ayarlanacak.
- Servoların fiziksel hareket testi yapılamadı: board'un 5V servo beslemesi pilden geliyor, USB'den değil — şarjlı pil gerektiriyor.

### 26.6 Ayrılma servosu fiziksel testi — GEÇTİ (4 Ağustos 2026)

MG90S servo F405'in M6 / 5V / G pedlerine lehimlendi. Mission Planner'ın
Servo/Relay sekmesinden kanal 6'ya Low (1100) ve High (1900) gönderildi;
servo iki konum arasında hareket etti. Böylece **yazılım → MAVLink → F405 →
servo** zincirinin tamamı fiziksel olarak doğrulanmış oldu (#8'in donanım
kısmı tamam).

PWM aralığı kararı: **1100–1900 (≈90°) korundu.** Gerekçe: (a) mandal/pim
serbest bırakma mekanizmaları için 90° fazlasıyla yeterli, (b) ArduPilot'un
varsayılan güvenli aralığı, servo mekanik sınırına dayanmıyor, (c) aralığı
genişletmek servonun uç noktada zorlanıp yanma riskini doğurur — 1000 m'de
yaşanabilecek en kötü arıza türü. Şartnamede servo açısıyla ilgili bir kural
yok; nihai değerler mekanik ekip ayrılma mandalını yaptığında, servo mandala
takılıp gözle doğrulanarak kesinleşecek. Kodda `AYRILMA_SERVO_KAPALI_PWM=1100`
ve `AYRILMA_SERVO_ACIK_PWM=1900` bu kararla uyumlu.

### 26.7 Paraşüt servosu fiziksel testi — masa aşaması GEÇTİ (4 Ağustos 2026)

İkinci MG90S servo F405'in M5 / 5V / G pedlerine lehimlendi. Test yöntemi:
`SERVO5_FUNCTION` geçici olarak 0 (Disabled) yapılıp Servo/Relay sekmesinden
Low/High ile servonun hareket ettiği doğrulandı, ardından 27 (Parachute)
değerine geri alındı. Son durumda Servo Output ekranında 5. satır
Function = **Parachute**, Position = **1100** (`CHUTE_SERVO_OFF`, tutma
konumu) olarak görülüyor — paraşüt sistemi kanalı devralmış ve güvenli
konumda tutuyor.

**Beklenen davranış notu:** `SERVO5_FUNCTION=27` iken kanal manuel Low/High
komutlarına YANIT VERMEZ. Bu bir arıza değil, ArduPilot'un paraşütün
yanlışlıkla açılmasını engelleyen tasarımı. Test ederken bu yüzden geçici
olarak 0'a alınıp sonra geri verilmeli.

**Gerçek bırakma testi masada YAPILAMAZ.** ArduCopter, DO_PARACHUTE komutunu
ancak (a) araç havadayken (`ap.land_complete` false) ve (b) irtifa
`CHUTE_ALT_MIN`=100 m üzerindeyken uygular. Bu kısıt şartnamenin "100 metrenin
üzerinde açılmalı" şartını karşılayan güvenlik mekanizmasının ta kendisi; test
uğruna devre dışı bırakılmadı. Fiili bırakma FRR/uçuş testinde doğrulanacak.

Kalan: mekanik ekipten paraşüt bırakma mekanizması → servo mekanizmaya takılıp
hangi PWM'in tuttuğu/bıraktığı gözle belirlenecek → `CHUTE_SERVO_ON` /
`CHUTE_SERVO_OFF` kesinleştirilecek.

### 26.5 Görev #10'un durumu

Tezgah tarafı bitti ama **gerçek uçuş testi + PID tuning hâlâ bekliyor**. Eksikler: pervaneler, monte edilmiş çerçeve, RC verici/alıcı seti, şarjlı pil, güvenli/açık uçuş alanı. PID kazançları (ATC_*/PSC_*) bilinçli olarak hâlâ girilmedi — varsayılanlarla ilk hover yapılıp oradan ince ayara geçilecek.

## 27. DONANIM DEĞİŞİKLİĞİ: Pi Zero 2W → Pi Zero W (4 Ağustos 2026)

Companion computer olarak **Pi Zero 2W yerine Pi Zero W v1.1** kullanılacak
(eldeki kart bu; arka yüz baskısı "Raspberry Pi Zero W V1.1 © Raspberry Pi
2017" ile doğrulandı). Bölüm 0'daki mimari revizyonda geçen "Pi Zero 2W"
ifadeleri bu bölümle geçersiz kılınmıştır.

### 27.1 Fark

| | Pi Zero W (yeni) | Pi Zero 2W (eski plan) |
|---|---|---|
| İşlemci | BCM2835, **tek çekirdek ARM11 (ARMv6)**, 1 GHz | BCM2710A1, dört çekirdek Cortex-A53 (ARMv8), 1 GHz |
| Göreli performans | **~5 kat yavaş** | referans |
| RAM | 512 MB DDR | 512 MB LPDDR2 |
| Kamera (CSI) | var | var |
| Kompozit video (TV pedi) | var | var |
| Kablosuz | 802.11n 2.4 GHz + BT 4.1 | aynı sınıf |

### 27.2 Etki analizi — mimari KORUNUYOR

- **Uçuş yazılımı (`ucus_yazilimi.py`): etkilenmiyor.** İş yükü 1 Hz'de bir
  telemetri paketi üretmek ve birkaç MAVLink mesajı ayrıştırmak; tek çekirdek
  ARMv6 için bile önemsiz. Kod mantığında hiçbir değişiklik yapılmadı.
- **İşletim sistemi: 32-bit ZORUNLU.** ARMv6, 64-bit Raspberry Pi OS
  imajlarını çalıştıramaz. Kurulumda **Raspberry Pi OS (Legacy/Lite, 32-bit
  armhf)** seçilmeli. Yanlış imaj yazılırsa kart hiç açılmaz — bu, Pi kurulum
  adımının en kritik detayı.
- **Python paketleri:** `pyserial` ve `pymavlink` armhf'te sorunsuz kurulur
  (piwheels üzerinden hazır tekerlek var). ARMv6'da derlenmesi zahmetli olan
  `numpy`/`opencv` gibi paketlere Pi tarafında İHTİYAÇ YOK — görüntü işleme
  yer istasyonunda yapılıyor, Pi'de video analog olarak geçiyor.
- **Video hattı (#13): tek gerçek risk alanı.** Kamera → kompozit TV çıkışı →
  VTX zinciri Zero W'de de donanımsal olarak mümkün (CSI konnektörü ve TV
  pedi mevcut). Ancak güncel Raspberry Pi OS sürümleri libcamera'ya geçti ve
  ARMv6'da performans marjı dar. Kamera geldiğinde bu hat erkenden test
  edilmeli; sorun çıkarsa eski (legacy) kamera yığınına sahip bir OS sürümüne
  düşmek çözüm olacak.

### 27.3 Yeni bağlantı şeması (kesinleşti)

Pi Zero W'de tek donanımsal UART var ama iki seri hat gerekiyor. Karar:

| Bağlantı | Yol | Cihaz adı |
|---|---|---|
| LoRa (E22-900T22S) | Pi donanımsal UART (GPIO14/15) | `/dev/serial0` |
| F405 (MAVLink) | Pi USB OTG portu → F405 USB-C | `/dev/ttyACM0` |

Gerekçe: F405'i USB ile bağlamak ayrı bir USB-TTL adaptörü ihtiyacını ortadan
kaldırıyor ve seviye uyumu derdi kalmıyor. Uyarı: Zero W'de tek OTG portu var;
F405 oraya bağlanınca başka bir USB aygıtı eklemek için hub gerekir.

Ek kurulum notu: `raspi-config`'den **seri konsol kapatılmalı, seri donanım
açık bırakılmalı** — aksi halde `/dev/serial0` Linux'un login konsolu
tarafından işgal edilir ve LoRa çalışmaz.

### 27.4 Bu değişiklikle eklenen eksik parçalar

- **microSD kart (Pi için, ≥8 GB)** — Pi'nin işletim sistemi. Bu olmadan Pi
  hiçbir işe yaramaz, en öncelikli eksik.
- **USB OTG adaptörü** (micro-USB erkek → USB-A dişi) — F405 bağlantısı için.

`ucus_yazilimi.py` v1.3 ile port önerileri ve donanım notları bu şemaya göre
güncellendi.

## 28. DÜĞÜM DAĞILIMI KESİNLEŞTİ — Arkış Anten Seti (6 Ağustos 2026)

Malzeme listesinde görünmeyen ama elde olan bir set ortaya çıktı ve
haberleşme mimarisinin donanım tarafını kesinleştirdi:

**Arkış 868/915 MHz Yagi-Uda Anten Seti** içeriği:
- Yagi-Uda **yönlü** anten, 7 dBi, alüminyum tutma saplı
- E22-900T22D LoRa modülü
- Arduino Nano
- LoRa–Nano haberleşmesi için monte edilmiş devre kartı
- Koaksiyel kablo + USB kablo

### 28.1 Karar: bu set YER İSTASYONU olacak

Gerekçe: Yagi-Uda yönlü bir antendir ve 7 dBi kazanç sağlar; tutma sapı
elde tutulup uyduya doğrultulmak üzere tasarlandığını gösteriyor. Menzil
açısından omni antene göre belirgin avantaj. Uyduya yönlü anten konulamaz
(uydu serbestçe dönüyor, yönelim garanti edilemez), IoT istasyonunun ise
yüksek kazanca ihtiyacı yok (yakın mesafe).

### 28.2 Nihai düğüm dağılımı

| Düğüm | LoRa modülü | Anten | Köprü / bağlantı |
|---|---|---|---|
| **Uydu (görev yükü)** | E22-900T22S (PCB'ye lehimlenecek) | MRTK-Q868-ML spring helical 2.15 dBi (hafif, esnek) | Pi Zero W UART'ına doğrudan |
| **Yer istasyonu** | E22-900T22D (**Arkış setinden**) | **Yagi-Uda 7 dBi yönlü (Arkış)** | **Arduino Nano** → USB → dizüstü |
| **IoT istasyonu** | E22-900T22D-V2 (rfmarket'ten alınan) | MRTK-Q868-40 SMA 90° 2.15 dBi | Arduino Nano (ikinci kart, elde) |

Üç modül de aynı konfigürasyonda olmalı: **Channel 18, 9600 8N1,
Transparent mod** (bkz. Bölüm 1.6). Arkış setinden çıkan modül de bu
ayarlarla konfigüre edilecek — henüz yapılmadı.

### 28.3 Yeni yazılım bileşeni: `yer_istasyonu_kopru.ino`

Yer istasyonu artık USB-TTL adaptörüyle değil, Arduino Nano üzerinden
LoRa'ya bağlanıyor. Nano'nun şeffaf köprü görevi görmesi için sketch
yazıldı: LoRa'dan gelen byte'ları USB'ye, USB'den geleni LoRa'ya aktarır.
Veriyi yorumlamaz — protokolün tamamı `yer_istasyonu.py` ile
`ucus_yazilimi.py` arasında konuşulur, köprü sadece kabloyu uzatır.

`yer_istasyonu.py` tarafında **değişiklik gerekmedi**: zaten 9600 baud'da
ve bir COM portuna bağlanıyor; artık o port USB-TTL yerine Nano'nun portu.

**Baud rate kararı doğrulandı.** 9600'ü seçerken gerekçelerimden biri
"yer istasyonu köprüsü muhtemelen Arduino + SoftwareSerial olacak, 115200
AVR'de güvenilir değil" idi (Bölüm 0.1 madde 5). Donanım tam olarak öyle
çıktı.

**Açık nokta:** Arkış'ın hazır kartı LoRa'yı Nano'nun hangi pinlerine
bağlamış, bilinmiyor. İki senaryo sketch içinde belgelendi:
- **D2/D3 (SoftwareSerial)** → sketch olduğu gibi kullanılır (en olası)
- **D0/D1 (donanımsal UART)** → sketch'e hiç gerek yok, Nano pasif
  USB-seri dönüştürücü gibi davranır; ama o düzende kod yüklerken LoRa
  bağlantısı kesilmeli

Test sırası: önce hiç kod yüklemeden `yer_istasyonu.py` ile bağlanmayı
dene (D0/D1 senaryosu). Çalışıyorsa iş bitti; çalışmıyorsa sketch yüklenir.

### 28.4 Yer istasyonu video zinciri — değişti

Anten referans belgesindeki **EWRF OTG alıcı** satın alınmamış; onun
yerine **Skyzone RD40** alınmış. RD40 videoyu alıyor ama çıkışı analog
A/V (2.5 mm jak), USB değil — yani dizüstüne doğrudan bağlanamıyor.

Yeni zincir:
```
Cherry 2 (uydu) → 5.8 GHz → alıcı anten → RD40 (12V besleme)
    → A/V kablo → UTV007 USB yakalama kartı → dizüstü → yer_istasyonu.py
```

RD40'ın avantajı: **diversity** (çift antenli) alıcı, sinyal kesilmelerine
EWRF'ten daha dayanıklı. Dezavantajı: harici 7-24V besleme gerekiyor ve
araya bir USB yakalama kartı girmesi şart.

`yer_istasyonu.py` tarafında değişiklik gerekmedi — kamera indeksi seçme
özelliği zaten var, yakalama kartı Windows'a UVC kamera olarak görüneceği
için listede çıkacak. **UTV007 yonga setli** bir kart seçilmesi bu yüzden
kritik (sürücüsüz tanınması gerekiyor); sipariş edildi.

### 28.5 Bu bilgiyle güncellenen eksik parça listesi

Arkış seti iki kritik boşluğu kapattı (Arduino Nano + üçüncü LoRa modülü).
Kalan gerçek eksikler:

| Eksik | Bloke ettiği |
|---|---|
| **RC verici/alıcı seti** | #10 uçuş testi. ArduPilot RC olmadan arm etmiyor ("PreArm: RC not found"); ayrıca manuel müdahale imkanı olmadan uçmak ciddi güvenlik riski. |
| **5.8 GHz alıcı anten** (Foxeer Lollipop 4 veya muadili) | RD40 antensiz çalışmaz → video hattının yer tarafı |
| **RD40 için 12V güç kaynağı** | Aynı |
| **2.5 mm AV → RCA kablo** | Aynı (RD40 kutusunda olabilir, kontrol edilecek) |
| **Buzzer, UBEC 5V, güç anahtarı** | Kütle listesinde var, satın alma listesinde yok — #14 (buzzer) ve #23 |
| **Takım PCB'si** | #25 (E22-900T22S), #3a'nın GPS kısmı (SAM-M8Q çıplak modül) |

## 29. PI ZERO W ÜZERİNDE İLK ÇALIŞTIRMA (8 Ağustos 2026)

Uçuş yazılımı ilk kez gerçek donanımda (Pi Zero W) çalıştırıldı.

### 29.1 Kurulum

- `pyserial` ve `pymavlink` kuruldu. **Not:** `pymavlink`'i pip ile kurmadan
  önce `python3-lxml` ve `python3-future` paketleri apt'ten kurulmalı; aksi
  halde pip bunları ARMv6'da kaynaktan derlemeye çalışır ve çok uzun sürer
  veya başarısız olur.
- Yazılım `/home/charge/charge/` altına kopyalandı.
- **systemd servisi** yazıldı (`/etc/systemd/system/charge.service`):
  `Restart=always`, konsol çıktısı `ucus_konsol.log`'a yönlendirildi.
  Reboot testi yapıldı — servis açılışta kendiliğinden başladı.

### 29.2 Doğrulanan davranışlar

| Davranış | Sonuç |
|---|---|
| 1 Hz telemetri üretimi | ✅ |
| Uydu statüsü geçişleri (0→1→2→3→4→5) | ✅ |
| Otonom ayrılma (1000 m ± 10 m) | ✅ 1005 m'de tetiklendi |
| GY iniş hızı 8-10 m/s bandı (ARAS hız biti) | ✅ |
| İniş sonrası buzzer | ✅ |
| SD log yazımı | ✅ |
| Paket no kalıcılığı (yeniden başlatma sonrası) | ✅ 209 → 210, reboot sonrası da korundu |
| Açılışta otomatik başlama | ✅ |

### 29.3 BULUNAN KRİTİK HATA — acil paraşüt tırmanışta açılıyordu

İlk mock çalıştırmasında acil paraşüt **330 metrede, tırmanış sırasında**
tetiklendi (paket 20, hız −29.64 m/s).

**Kök neden:** `_acil_parasut_kontrol()` fonksiyonu `abs(inis_hizi) > 16`
karşılaştırması yapıyordu. Konvansiyonumuzda tırmanış negatif hız demek
(−30 m/s); mutlak değeri 30 olduğu için eşiği aşıyor, 10 saniye koşulu da
dolunca paraşüt açılıyordu.

**Neden ciddi:** Şartname Md.10 "iniş hızının 16 m/s'yi aşması" diyor —
yükselme hızından bahsetmiyor. Gerçek uçuşta taşıyıcı yükselirken paraşüt
açılırdı; görev orada biterdi. Tezgah testleriyle yakalanamazdı çünkü
tırmanış fazı ancak mock profil düzeltildikten sonra (bkz. v1.2) gerçekten
simüle edilir hale gelmişti.

**Düzeltme (v1.4):** `abs()` kaldırıldı, işaretli karşılaştırmaya geçildi:
`inis_hizi > ACIL_PARASUT_HIZ_ESIK`. Üç senaryoyla doğrulandı —
(a) normal uçuş profilinde hiç tetiklenmiyor, (b) 20 m/s gerçek alçalmada
tetikleniyor, (c) 30 m/s yükselmede tetiklenmiyor.

**Çıkarılan ders:** İşaret konvansiyonu tanımlandıktan sonra `abs()` kullanan
her karşılaştırma tek tek gözden geçirilmeli. `_bonus1_kontrol` ve
`aras_hesapla` içindeki `abs()` kullanımları kontrol edildi; oralarda sorun
yok (biri sıfıra yakınlık, diğeri sadece alçalma fazında değerlendiriliyor).

## 23-24. Entegrasyon ve Test — BEKLEMEDE

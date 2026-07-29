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
| ~~(E22-900T22D — ZATEN ELDE, PCB gerekmiyor)~~ | ✅ TAMAMLANDI (29 Temmuz 2026) — Channel=18, Baud=9600, Tran Mode=Normal olarak konfigüre edildi |

## 23-24. Entegrasyon ve Test — BEKLEMEDE
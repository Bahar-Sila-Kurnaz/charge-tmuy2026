# CHARGE — TÜRKSAT Model Uydu Yarışması 2026 — SİGMA Kategorisi

**Takım No:** 782777
**Kategori:** SİGMA (aktif iniş kontrollü payload)

## Özet

Bu depo, Takım CHARGE'ın yer istasyonu ve uçuş yazılımı (bu depodaki tüm
yazılım) kısımlarını içerir. Mimari kısaca:

1. **Uçuş kontrolcüsü:** SpeedyBee F405 V3, ArduCopter firmware'i ile çalışır.
   PID, EKF3 sensör füzyonu, motor kontrolü ve paraşüt failsafe'in donanımsal
   tetikleyicisi burada.
2. **Companion computer:** Raspberry Pi Zero 2W, MAVLink üzerinden F405'e
   bağlanır. Şartnamenin istediği tam telemetri paket formatını üretir, ARAS
   (4 haneli hata kodu) hesaplar, SD karta loglar, LoRa üzerinden yer
   istasyonuna gönderir, komutları (ZERO/SEP/PARA/S2D) alır işler.
   ArduPilot'ın Lua scripting desteği F4 serisi kartlarda pratik değil
   (bkz. `docs/CHARGE_yazilim_tasarim_dokumani.md` Bölüm 0) — bu yüzden
   mantığın tamamı Pi üzerinde Python ile yazıldı.
3. **Yer istasyonu:** PyQt6 tabanlı masaüstü uygulaması. Telemetriyi LoRa
   üzerinden okur, CSV'ye loglar, video akışını gösterir/kaydeder, komut
   panelinden ZERO/SEP/PARA/S2D komutlarını gönderir.
4. **IoT İstasyonu:** Ayrı bir Arduino Nano + LoRa modülü, Bonus-2 görevi
   için S2D komutunu alıp üç renkli LED rölesini uzaktan kontrol eder.

Tüm protokol detayları, karar gerekçeleri (ARAS hane sayısı, baud rate,
LoRa RF modu, paraşüt tetikleme mimarisi vb.) `docs/CHARGE_yazilim_tasarim_dokumani.md`
dosyasında kayıtlıdır — bu depodaki TEK doğru kaynak budur.

## Klasör Yapısı

```
charge-tmuy2026/
├── flight/                  # Uçuş yazılımı (Raspberry Pi Zero 2W)
│   ├── ucus_yazilimi.py     # Ana companion computer kodu (mock modda çalışır)
│   └── params/
│       └── charge_v0.1_taslak.param   # ArduCopter parametre taslağı ([DOĞRULA] etiketli satırlara dikkat)
├── gcs/                     # Yer istasyonu (Ground Control Station)
│   └── yer_istasyonu.py     # PyQt6 masaüstü uygulaması
├── iot/                     # Bonus-2: IoT İstasyonu
│   └── iot_istasyonu.ino    # Arduino Nano sketch (derleme testi geçti: flash %18, RAM %16)
├── shared/                  # (gelecekte) ortak protokol sabitleri için ayrılmış, şu an boş
├── docs/                    # Tasarım dokümanı + test senaryoları
│   ├── CHARGE_yazilim_tasarim_dokumani.md
│   └── CHARGE_QR_FRR_test_senaryolari.md
└── logs/                    # (gelecekte) uçuş/test logları için ayrılmış, şu an boş
```

## Donanım Durumu

Şu an fiziksel olarak elde bulunanlar: E22-900T22D ve E22-900T22S (LoRa
modülleri). S modülü takım PCB'sine lehimlenecek, PCB henüz hazır değil.
Geri kalan donanım (Pi Zero 2W, F405, sensörler, Arduino Nano, servo vb.)
henüz elde yok.

Hangi görevin hangi donanımı beklediğinin tam listesi:
`docs/CHARGE_yazilim_tasarim_dokumani.md` → "Donanım Hazırlık Checklist"
bölümünde.

## Kurulum / Çalıştırma (mock modda, donanımsız)

```bash
# Yer istasyonu (PyQt6 gerekir)
pip install PyQt6 pyserial opencv-python
python gcs/yer_istasyonu.py

# Uçuş yazılımı (mock modda, gerçek pyserial/LoRa yoksa da çalışır)
python flight/ucus_yazilimi.py
```

IoT Arduino sketch'i Arduino IDE ile açılıp Nano'ya yüklenir
(`iot/iot_istasyonu.ino`).

## Git'e Aktarma

Bu klasör henüz bir git deposu değil. Kendi bilgisayarınızda şu adımları
izleyin:

```bash
cd charge-tmuy2026
git init
git add .
git commit -m "İlk commit: yer istasyonu + uçuş yazılımı + IoT istasyonu iskeleti"
git branch -M main
git remote add origin <GITHUB_REPO_URL>
git push -u origin main
```

`<GITHUB_REPO_URL>` kısmına GitHub'da oluşturduğunuz (boş) deponun
URL'sini yazın (örn. `https://github.com/kullaniciadi/charge-tmuy2026.git`).
Depoyu GitHub'da henüz oluşturmadıysanız: GitHub'da sağ üstten "New
repository" → isim `charge-tmuy2026` → "Create repository" (README/gitignore
eklemeden, çünkü bunlar zaten bu klasörde var).

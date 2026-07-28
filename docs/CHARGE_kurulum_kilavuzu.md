# CHARGE — Donanımsız Yapılabilecek Son İki Kurulum

Bu belge, bugün donanımsız tamamlanması gereken görev listesindeki son iki
maddeyi kapsar: Mission Planner kurulumu ve E22-900T22D'nin tekil (standalone)
konfigürasyonu. İkisi de kendi bilgisayarında yapılacak adımlar, ben
tarafımdan uygulanamaz.

## 1. Mission Planner Kurulumu (ArduPilot Yer Kontrol Yazılımı)

Mission Planner, F405 kartına ArduCopter firmware yüklemek, parametreleri
(`flight/params/charge_v0.1_taslak.param`) yüklemek, motor testini yapmak ve
uçuş sırasında/sonrasında log analiz etmek için kullanılacak. Bu, senin
yazdığın `yer_istasyonu.py`'nin YERİNE geçen bir şey değil — o telemetri/komut
arayüzün; Mission Planner ise ArduCopter'ın kendi konfigürasyon aracı. İkisi
birlikte, farklı işler için kullanılacak.

**Kurulum adımları (Windows):**

1. Resmi indirme sayfası: https://ardupilot.org/planner/ (sol üstte "Download
   Mission Planner" bağlantısı var). Üçüncü parti sitelerden indirme.
2. İndirilen `.msi` dosyasına sağ tık → "Yönetici olarak çalıştır".
3. Kurulum sihirbazını takip et. Sistemde eksik olan .NET Framework
   sürümünü kurulum otomatik tespit edip indirmeni isteyecek — ister.
4. Kurulum sırasında donanım sürücülerini (USB-seri, STM32 vb.) kurmasına
   izin ver — F405'i USB ile bağladığında Windows'un tanıması için gerekli.
5. Varsayılan kurulum klasörünü (`C:\Program Files (x86)\Mission Planner`)
   değiştirmene gerek yok.
6. Kurulum bitince masaüstündeki simgeden aç. Henüz F405 elinde olmadığı
   için "Connect" yapmana gerek yok — sadece programın açıldığını, arayüzü
   gördüğünü doğrulaman yeterli.

**F405 elimize geçince yapılacaklar (şimdilik NOT, aksiyon gerekmez):**
CONFIG > Install Firmware'den ArduCopter (Quad) yüklenecek → CONFIG > Full
Parameter List > "Load from file" ile bizim `.param` dosyamız yüklenecek →
Motor Test ekranıyla motor sırası/yönü doğrulanacak.

## 2. E22-900T22D Standalone Konfigürasyonu (RF_Setting Yazılımı)

Bu adım, elindeki E22-900T22D modülünü (S modülü değil — o PCB'ye
lehimlenecek, D modülü zaten USB-TTL adaptörle direkt bağlanabiliyor) LoRa
parametrelerimizle (bkz. `docs/CHARGE_yazilim_tasarim_dokumani.md` Bölüm 1.6:
9600 baud, transparent/broadcast mod) fabrika ayarlarından bizim ayarlarımıza
geçirmek için.

**Gerekenler:** USB-TTL (CP2102/CH340 gibi) adaptör + jumper kablolar (senin
zaten belirttiğin gibi elinde var), E22-900T22D modülü.

**Yazılım indirme:**
- Resmi RF_Setting yazılımı: https://www.ebyte.com/en/data-download.html?id=579
  (Ebyte'ın kendi sitesi — "RF_Setting" veya "USR Setting" adıyla geçebilir,
  E22-900T22 serisi sayfasında bulunur).
- Alternatif/yedek: modülü tanıyan cross-platform bir açık kaynak araç da var
  (https://github.com/mosvov/ebyte-modules-setting) ama önce resmi aracı dene.

**Kablolama (D modülü, USB-TTL adaptörüne):**

| E22-900T22D pini | USB-TTL adaptör pini |
|---|---|
| VCC | 3.3V veya 5V (modülün etiketine bak, çoğu 3.3-5.5V aralığında) |
| GND | GND |
| RXD | TXD (adaptörün TX'i) |
| TXD | RXD (adaptörün RX'i) |
| M0   | GND (konfigürasyon moduna almak için M0=0) |
| M1   | 3.3V/VCC (konfigürasyon moduna almak için M1=1) |

M0=0, M1=1 kombinasyonu modülü "Config Mode"a alır — bu modda RF_Setting
yazılımı modülle konuşabilir. (AUX pini bu adımda bağlanmasa da olur, ama
bağlarsan modülün hazır olup olmadığını görebilirsin.)

**Yazılımda ayarlanacak değerler:**
- Baud rate (UART): **9600** (bkz. tasarım dokümanı Bölüm 1.6 — SoftwareSerial
  güvenilirliği + fabrika varsayılanıyla uyum)
- Air rate: fabrika varsayılanı (2.4kbps veya modülün önerdiği orta değer)
  yeterli, paketlerimiz küçük (~200 byte, 1 Hz)
- Address / Channel: her iki modülde (yer istasyonu tarafı + uçuş tarafı)
  AYNI channel'da olmalı; addressing kullanmıyoruz (transparent/broadcast
  mod), bu yüzden ADDH/ADDL varsayılan (0/0) bırakılabilir
- Transmission mode: **Transparent** (fixed-point DEĞİL)

**Doğrulama:** Ayarları kaydettikten sonra yazılımın "Read" ile modülden
geri okuyup yazdığın değerlerle eşleştiğini kontrol et. Bu, modülün
gerçekten yeni ayarları aldığını garantiler.

**Not:** Bu adımı D modülü için tek başına yapabilirsin. S modülü PCB'ye
lehimlendikten sonra AYNI ayarlarla (özellikle aynı channel, aynı baud)
konfigüre edilmesi gerekecek — bu, PCB hazır olunca yapılacak ayrı bir görev
olarak `docs/CHARGE_yazilim_tasarim_dokumani.md`'deki donanım checklist'inde
zaten kayıtlı.

---

Bu iki adımı tamamladığında, bugün için planlanan donanımsız görevlerin
tamamı (yazılım tarafı + repo yapısı + bu iki kurulum) bitmiş olacak.
Sıradaki adımlar donanım bekliyor (Pi Zero 2W, F405+motorlar, PCB vb.) —
donanım geldiğinde devam ederiz.

Kaynaklar:
- [Mission Planner Kurulum Dokümantasyonu](https://ardupilot.org/planner/docs/mission-planner-installation.html)
- [Mission Planner Ana Sayfa](https://ardupilot.org/planner/)
- [Ebyte E22 Serisi Veri/Yazılım İndirme Sayfası](https://www.ebyte.com/en/data-download.html?id=579)

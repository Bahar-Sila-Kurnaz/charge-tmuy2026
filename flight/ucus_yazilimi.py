"""
CHARGE — TÜRKSAT TMUY 2026 SİGMA — UÇUŞ YAZILIMI (Raspberry Pi Zero W)
═══════════════════════════════════════════════════════════════════════
Bu dosya Pi Zero W üzerinde çalışacak ana görev yazılımıdır.

DONANIM DEĞİŞİKLİĞİ (4 Ağustos 2026): Companion computer olarak Pi Zero 2W
yerine **Pi Zero W v1.1** kullanılacak (eldeki kart bu). Tek çekirdek ARMv6
(BCM2835), Zero 2W'ye göre ~5 kat yavaş. Bu yazılım için sorun değil —
1 Hz döngü ve birkaç MAVLink mesajının ayrıştırılması çok hafif iş. Etkisi
olan yerler işletim sistemi ve video hattı; detay için tasarım dokümanı
Bölüm 27'ye bak.

MOCK / GERÇEK MOD: Donanım (Pi, LoRa modülü, sensörler) elde olmadığında
dosya olduğu gibi çalışır — LoRa ve MAVLink katmanları otomatik olarak
sahte (mock) moda düşer. Donanım gelince yapılacak TEK şey aşağıdaki
KONFİGÜRASYON bölümünde LORA_PORT ve MAVLINK_PORT değerlerini gerçek
port adlarıyla doldurmak; mantığın hiçbir yeri değişmeyecek.

DEĞİŞİKLİK NOTLARI
──────────────────
v1.0  İlk sürüm — mock sensör/LoRa, ARAS, telemetri paketleme, kalıcılık.
v1.1  LoRaBaglantisi gerçek pyserial desteği (socat pty ile test edildi).
v1.2  (30 Temmuz 2026) F405 tezgah kurulumu sonrası:
      - MavlinkBaglantisi eklendi: pymavlink ile F405'e bağlanır, ayrılma
        servosunu (MAV_CMD_DO_SET_SERVO, kanal 6) ve acil paraşütü
        (MAV_CMD_DO_PARACHUTE param1=2) gerçek komutlarla tetikler.
        Her ikisi de Mission Planner üzerinde fiziksel olarak doğrulandı.
      - MavlinkSensorKaynagi eklendi: gerçek modda ATTITUDE /
        GLOBAL_POSITION_INT / VFR_HUD / SYS_STATUS / SCALED_PRESSURE
        mesajlarından telemetri üretir.
      - İNİŞ HIZI İŞARET KONVANSİYONU netleştirildi (aşağıdaki nota bak).
      - HATA DÜZELTMESİ: mock uçuş profili 1000 m'ye hiç ulaşmıyordu ve
        alçalışta da negatif hız üretiyordu; bu yüzden otonom ayrılma
        (#8) mock testlerde HİÇ tetiklenmiyordu. Profil gerçekçi hale
        getirildi (1200 m'ye tırmanış → 13 m/s model uydu alçalışı →
        1000±10 m'de ayrılma → 9 m/s görev yükü alçalışı → iniş).
      - Mock pil gerilimi 6S pakete göre düzeltildi (8.4V → 25.2V-21V).
      - GPS_ALT alanı artık gerçek GPS irtifası (önceden bağıl yükseklik
        tekrar ediliyordu).
v1.4  (8 Ağustos 2026) **KRİTİK HATA DÜZELTMESİ** — acil paraşüt
      kontrolü `abs(inis_hizi)` kullanıyordu; tırmanışta hız -30 m/s
      olduğu için mutlak değeri 16 m/s eşiğini aşıyor ve paraşüt
      HAVALANIRKEN açılıyordu. Pi üzerinde yapılan ilk mock testte
      330 metrede tetiklendi (paket 20). Artık işaretli karşılaştırma
      yapılıyor: sadece gerçekten ALÇALIRKEN tetikleniyor.
v1.3  (4 Ağustos 2026) Companion computer Pi Zero 2W → **Pi Zero W v1.1**
      olarak değişti. Kod mantığı DEĞİŞMEDİ (iş yükü zaten çok hafif);
      güncellenen tek şey port önerileri ve donanım notları. Yeni bağlantı
      şeması: F405 → Pi'nin USB OTG portu (/dev/ttyACM0), LoRa → Pi'nin
      donanımsal UART'ı (/dev/serial0). Gerekçe: Pi'de tek donanımsal UART
      var, iki seri hat gerekiyor; F405'i USB ile bağlamak ekstra USB-TTL
      adaptörü ihtiyacını ortadan kaldırıyor.

İNİŞ HIZI İŞARET KONVANSİYONU (tüm dosya boyunca geçerli)
─────────────────────────────────────────────────────────
inis_hizi > 0  →  ALÇALIYOR (şartnamedeki "iniş hızı" ile aynı anlam)
inis_hizi < 0  →  YÜKSELİYOR
inis_hizi = 0  →  sabit irtifa
MAVLink'in VFR_HUD.climb alanı yukarı yönü pozitif verdiği için gerçek
modda işareti TERS ÇEVİRİYORUZ. Durum makinesi bu konvansiyona dayanıyor.

Protokol kaynağı: CHARGE_yazilim_tasarim_dokumani.md — Bölüm 1 ve 26.
═══════════════════════════════════════════════════════════════════════
"""

import json
import os
import random
import re
import time
from datetime import datetime

try:
    import serial
    SERIAL_OK = True
except ImportError:
    SERIAL_OK = False
    print("[!] pyserial bulunamadı — LoRa bağlantısı MOCK modda kalacak "
          "(pip install pyserial --break-system-packages).")

try:
    from pymavlink import mavutil
    MAVLINK_OK = True
except ImportError:
    MAVLINK_OK = False
    print("[!] pymavlink bulunamadı — F405 bağlantısı MOCK modda kalacak "
          "(pip install pymavlink --break-system-packages).")

# ═══════════════════════════════════════════════════════════════════
#  KONFİGÜRASYON
# ═══════════════════════════════════════════════════════════════════
TAKIM_NO = "782777"
GONDERME_HZ = 1.0                     # şartname: 1 Hz zorunlu
SD_LOG_YOLU = "UCUS_TLM_LOG.csv"       # uydu üzerindeki SD kart yolu (mock: yerel dosya)
DURUM_DOSYASI = "ucus_durum.json"      # paket no + zaman kalıcılığı için

# ═══ BAĞLANTI ŞEMASI (Pi Zero W, 4 Ağustos 2026'da kesinleşti) ═══════
# Pi Zero W'de TEK donanımsal UART var ama İKİ seri hat gerekiyor
# (LoRa + F405). Çözüm:
#   LoRa  → Pi'nin donanımsal UART'ı (GPIO14/15)  → /dev/serial0
#   F405  → Pi'nin USB OTG portu (micro-USB "USB") → /dev/ttyACM0
# F405'i USB ile bağlamak ekstra USB-TTL adaptörü gereksinimini ortadan
# kaldırıyor. DİKKAT: Zero W'de tek OTG portu var; F405 oraya bağlanınca
# başka USB aygıtı eklemek için hub gerekir.
# ────────────────────────────────────────────────────────────────────

# ── LoRa (E22-900T22S) UART ayarları — bkz. tasarım dokümanı 1.6 ────
# LORA_PORT = None bırakılırsa otomatik MOCK mod.
# Pi'de donanımsal UART: "/dev/serial0"
# (raspi-config'den seri konsol KAPATILMALI, seri donanım AÇIK kalmalı —
#  aksi halde bu port Linux'un login konsolu tarafından işgal edilir.)
LORA_PORT = None
LORA_BAUD = 9600   # KESİNLEŞTİ — yer_istasyonu.py ve iot_istasyonu.ino ile aynı

# ── F405 (ArduCopter) MAVLink ayarları — bkz. tasarım dokümanı 26 ───
# MAVLINK_PORT = None bırakılırsa otomatik MOCK mod.
# Pi'de USB OTG üzerinden F405: "/dev/ttyACM0"
# (Geliştirme sırasında Windows'tan bağlanılıyorsa "COM5" gibi.)
MAVLINK_PORT = None
MAVLINK_BAUD = 57600      # ArduPilot telemetri portu varsayılanı
# NOT: USB (ttyACM) bağlantısında baud rate aslında önemsizdir — sanal
# seri port olduğu için hız değeri yok sayılır. Bu değer, ileride GPIO
# UART'a geçilirse diye korunuyor.
MAVLINK_HEARTBEAT_TIMEOUT = 5.0   # sn, ilk bağlantıda heartbeat beklenir

# ── Aktüatör kanal/PWM tanımları (F405 üzerinde doğrulandı) ─────────
# Çıkış 5 = paraşüt (SERVO5_FUNCTION=27, ArduPilot'un paraşüt sistemi
#           sürüyor — biz doğrudan PWM göndermiyoruz, DO_PARACHUTE ile
#           tetikliyoruz).
# Çıkış 6 = ayrılma (SERVO6_FUNCTION=0/Disabled — DO_SET_SERVO ile
#           doğrudan PWM göndererek sürüyoruz).
AYRILMA_SERVO_KANALI = 6
AYRILMA_SERVO_KAPALI_PWM = 1100   # mekanizma kilitli/kapalı konum
AYRILMA_SERVO_ACIK_PWM = 1900     # mekanizma serbest/açık konum
# NOT: Bu iki PWM değeri, ayrılma mekanizması fiziksel olarak yapıldığında
# Mission Planner'ın Servo/Relay sekmesinden gözle doğrulanıp gerekirse
# güncellenecek (SERVO6_MIN/MAX varsayılanlarıyla uyumlu seçildi).

AYRILMA_IRTIFA = 1000.0                # m, ±10 m tolerans (şartname Md.6)
AYRILMA_TOLERANS = 10.0
GY_HIZ_MIN, GY_HIZ_MAX = 8.0, 10.0     # m/s, ARAS hız kriteri (Md.2.2)
ACIL_PARASUT_HIZ_ESIK = 16.0           # m/s
ACIL_PARASUT_SURE_ESIK = 10.0          # sn
ACIL_PARASUT_MIN_IRTIFA = 100.0        # m, bu irtifanın üzerinde zorunlu açılmalı
BONUS1_IRTIFA_MIN, BONUS1_IRTIFA_MAX = 190.0, 210.0
BONUS1_HIZ_ESIK = 1.0
BONUS1_SURE_ESIK = 10.0

# İniş sonrası davranış (Md.27: min 10 sn devam etmeli / sf.7 anlatım:
# "1 dk boyunca... 1 dakika sonunda otomatik sonlandırılacaktır"). Bu iki
# ifade çelişmiyor: 1 dk >= 10 sn minimumu zaten karşılıyor, o yüzden
# kesin kesme süresi olarak şartnamenin verdiği 1 dakika (60 sn) alındı.
INIS_SONRASI_TELEMETRI_SURESI = 60.0

# Uydu statüsü (şartname 2.4)
DURUM_UCUSA_HAZIR   = 0
DURUM_YUKSELME      = 1
DURUM_MODEL_UYDU_INIS = 2
DURUM_AYRILMA       = 3
DURUM_GY_INIS       = 4
DURUM_KURTARMA      = 5

# Fırlatma sahası deniz seviyesinden yükseklik (mock GPS_ALT için).
# Gerçek modda GPS'ten okunuyor, bu değer kullanılmıyor.
MOCK_SAHA_IRTIFASI = 850.0


# ═══════════════════════════════════════════════════════════════════
#  F405 MAVLINK BAĞLANTISI
# ═══════════════════════════════════════════════════════════════════
class MavlinkBaglantisi:
    """
    Pi Zero W'den SpeedyBee F405 V3'e (ArduCopter V4.7) MAVLink bağlantısı.

    Görevleri:
      1. Ayrılma servosunu sürmek (MAV_CMD_DO_SET_SERVO, kanal 6)
      2. Acil paraşütü tetiklemek (MAV_CMD_DO_PARACHUTE, param1=2)
      3. Uçuş verisi (tutum, konum, hız, pil, basınç) okumak

    MAVLINK_PORT=None ise ya da bağlantı kurulamazsa OTOMATİK MOCK moda
    düşer: komutlar konsola yazılır, sensör okuması None döner (çağıran
    taraf mock sensöre geçer). Böylece donanımsız geliştirme sürüyor.

    Doğrulama notu: her iki komut da 30 Temmuz 2026'da Mission Planner
    üzerinden fiziksel F405 kartında test edildi — kanal 6'ya PWM 1900
    gönderildiğinde Servo Output ekranında Position 1900 olarak okundu.
    """

    def __init__(self, port: str | None = None, baud: int | None = None):
        # Portu fonksiyon varsayılanı olarak DEĞİL, çağrı anında modül
        # global'inden okuyoruz: Python varsayılan argümanları tanımlama
        # anında bağlar, o yüzden MAVLINK_PORT sonradan değiştirilse bile
        # eski (None) değer kullanılırdı. Bu yol testlerin ve dışarıdan
        # port enjeksiyonunun çalışmasını sağlıyor.
        self.port = MAVLINK_PORT if port is None else port
        self.baud = MAVLINK_BAUD if baud is None else baud
        self.master = None
        # En son alınan mesajlardan derlenen uçuş durumu önbelleği.
        # 1 Hz ana döngü her adımda okuduğu için, mesajlar arası
        # boşluklarda son bilinen değer kullanılır.
        self._onbellek = {}
        if self.port and MAVLINK_OK:
            self._baglan()
        elif self.port and not MAVLINK_OK:
            print("[MAVLink] UYARI: pymavlink kurulu değil, port verilse de "
                  "MOCK modda kalınacak.")

    def _baglan(self):
        try:
            self.master = mavutil.mavlink_connection(self.port, baud=self.baud)
            print(f"[MAVLink] {self.port} @ {self.baud} — heartbeat bekleniyor "
                  f"(max {MAVLINK_HEARTBEAT_TIMEOUT:.0f} sn)...")
            hb = self.master.wait_heartbeat(timeout=MAVLINK_HEARTBEAT_TIMEOUT)
            if hb is None:
                raise TimeoutError("heartbeat alınamadı")
            print(f"[MAVLink] Bağlandı — sistem {self.master.target_system}, "
                  f"bileşen {self.master.target_component}")
            self._veri_akisi_iste()
        except Exception as e:
            print(f"[MAVLink] UYARI: bağlanılamadı ({e}) — MOCK moda düşülüyor.")
            self.master = None

    def _veri_akisi_iste(self):
        """F405'ten periyodik telemetri mesajı akışı ister. ArduPilot
        varsayılanda companion computer'a düşük hızda yayın yapar; 1 Hz
        telemetri için 4 Hz istemek güvenli bir pay bırakıyor."""
        try:
            self.master.mav.request_data_stream_send(
                self.master.target_system,
                self.master.target_component,
                mavutil.mavlink.MAV_DATA_STREAM_ALL,
                4,    # Hz
                1,    # başlat
            )
        except Exception as e:
            print(f"[MAVLink] Veri akışı isteği başarısız: {e}")

    def gercek_mod_mu(self) -> bool:
        return self.master is not None

    # ── Komut gönderme ────────────────────────────────────────────
    def _komut_gonder(self, komut_id: int, p1=0, p2=0, p3=0, p4=0, p5=0, p6=0, p7=0) -> bool:
        if not self.gercek_mod_mu():
            return False
        try:
            self.master.mav.command_long_send(
                self.master.target_system,
                self.master.target_component,
                komut_id,
                0,          # confirmation
                p1, p2, p3, p4, p5, p6, p7,
            )
            return True
        except Exception as e:
            print(f"[MAVLink] Komut gönderilemedi ({komut_id}): {e}")
            return False

    def servo_ayarla(self, kanal: int, pwm: int) -> bool:
        """MAV_CMD_DO_SET_SERVO — belirtilen çıkışa PWM gönderir.
        ArduPilot bu komutu SADECE SERVOx_FUNCTION=0 (Disabled) veya
        1 (RCPassThru) olan kanallarda kabul eder; aksi halde
        'Channel N is already in use' diyerek reddeder. Kanal 6 bu
        yüzden Disabled olarak yapılandırıldı."""
        if not self.gercek_mod_mu():
            print(f"[MAVLink - MOCK] DO_SET_SERVO kanal={kanal} pwm={pwm}")
            return True
        ok = self._komut_gonder(mavutil.mavlink.MAV_CMD_DO_SET_SERVO,
                                p1=kanal, p2=pwm)
        if ok:
            print(f"[MAVLink] DO_SET_SERVO gönderildi — kanal {kanal} → {pwm} µs")
        return ok

    def parasutu_ac(self) -> bool:
        """MAV_CMD_DO_PARACHUTE, param1=2 ('Release').
        CHUTE_OPTIONS bit1=0 (varsayılan) olduğu için ArduCopter ÖNCE
        otomatik disarm eder SONRA paraşütü serbest bırakır — ayrıca
        'motorları durdur' komutu göndermeye gerek yok. CHUTE_ALT_MIN=100
        donanımsal güvenlik tabanı olarak devrede kalıyor."""
        if not self.gercek_mod_mu():
            print("[MAVLink - MOCK] DO_PARACHUTE(param1=2) — FC disarm edip "
                  "paraşütü açacaktı.")
            return True
        ok = self._komut_gonder(mavutil.mavlink.MAV_CMD_DO_PARACHUTE, p1=2)
        if ok:
            print("[MAVLink] DO_PARACHUTE(param1=2) gönderildi — FC otomatik "
                  "disarm edip paraşütü açacak.")
        return ok

    # ── Veri okuma ────────────────────────────────────────────────
    def uydu_verisi_al(self) -> dict | None:
        """O an UART tamponunda bekleyen tüm MAVLink mesajlarını boşaltıp
        önbelleği günceller, sonra önbelleğin kopyasını döner. Gerçek mod
        değilse None döner (çağıran mock sensöre geçer).

        Non-blocking: 1 Hz ana döngüyü asla bloke etmemeli."""
        if not self.gercek_mod_mu():
            return None
        try:
            while True:
                msg = self.master.recv_match(blocking=False)
                if msg is None:
                    break
                self._mesaji_isle(msg)
        except Exception as e:
            print(f"[MAVLink] Okuma hatası: {e}")
        return dict(self._onbellek) if self._onbellek else None

    def _mesaji_isle(self, msg):
        tip = msg.get_type()
        if tip == "ATTITUDE":
            # radyan → derece
            self._onbellek["pitch"] = msg.pitch * 57.2957795
            self._onbellek["roll"] = msg.roll * 57.2957795
            self._onbellek["yaw"] = (msg.yaw * 57.2957795) % 360.0
        elif tip == "GLOBAL_POSITION_INT":
            self._onbellek["gps_lat"] = msg.lat / 1e7
            self._onbellek["gps_lon"] = msg.lon / 1e7
            self._onbellek["gps_alt"] = msg.alt / 1000.0        # MSL, mm → m
            self._onbellek["yukseklik_ham"] = msg.relative_alt / 1000.0
        elif tip == "VFR_HUD":
            # VFR_HUD.climb yukarı yönü POZİTİF verir; bizim
            # konvansiyonumuz alçalışı pozitif kabul ediyor → işaret ters.
            self._onbellek["inis_hizi"] = -msg.climb
        elif tip == "GPS_RAW_INT":
            # fix_type: 0/1 = fix yok, 2 = 2D, 3+ = 3D
            self._onbellek["gps_fix"] = msg.fix_type >= 3
        elif tip == "SYS_STATUS":
            if msg.voltage_battery not in (0, 65535):
                self._onbellek["pil_gerilimi"] = msg.voltage_battery / 1000.0
        elif tip == "SCALED_PRESSURE":
            self._onbellek["basinc"] = msg.press_abs * 100.0    # hPa → Pa
            # TODO(donanım): SICAKLIK'ın asıl kaynağı Pi'ye bağlanacak
            # SHT31 olacak. O sürücü yazılana kadar barometre sıcaklığı
            # (santidereceden dereceye) yedek olarak kullanılıyor.
            self._onbellek["sicaklik"] = msg.temperature / 100.0

    def kapat(self):
        if self.master:
            try:
                self.master.close()
            except Exception:
                pass


# ═══════════════════════════════════════════════════════════════════
#  SENSÖR KAYNAKLARI
# ═══════════════════════════════════════════════════════════════════
class SensorKaynagi:
    """
    MOCK sensör kaynağı — donanımsız geliştirme/test için gerçekçi bir
    uçuş profili üretir. 200 adımlık (200 sn) bir döngü:

      adım   0- 9  : yerde, irtifa ~0, hız ~0        → UÇUŞA HAZIR
      adım  10-49  : 30 m/s tırmanış, 1200 m'ye      → YÜKSELME
      adım  50-65  : 13 m/s model uydu alçalışı,
                     1000±10 m bandından geçer       → AYRILMA tetiklenir
      adım  66-175 : 9 m/s görev yükü alçalışı       → GY İNİŞ (ARAS 8-10 m/s OK)
      adım 176-199 : yerde                            → KURTARMA

    Bu profil BİLEREK böyle: otonom ayrılmanın (1000±10 m) ve ARAS hız
    kriterinin (8-10 m/s) mock testlerde gerçekten tetiklenmesini sağlar.
    Acil paraşüt (>16 m/s, 10 sn) bu normal profilde tetiklenmez — o bir
    arıza senaryosu, testlerde ayrıca enjekte edilir.
    """

    def __init__(self):
        self._paket_sayac_dongu = 0
        self.yukseklik_referans = 0.0   # CMD,ZERO ile sıfırlanabilir

    def oku(self) -> dict:
        self._paket_sayac_dongu += 1
        p = self._paket_sayac_dongu % 200

        if p < 10:
            # Yerde bekliyor
            yukseklik = random.uniform(0, 1)
            inis_hizi = random.uniform(-0.1, 0.1)
        elif p < 50:
            # Tırmanış: 30 m/s, p=49'da 1200 m
            yukseklik = (p - 9) * 30.0 + random.uniform(-1, 1)
            inis_hizi = -30.0 + random.uniform(-0.5, 0.5)
        elif p < 66:
            # Model uydu alçalışı: 13 m/s (1200 m'den)
            yukseklik = 1200.0 - (p - 49) * 13.0 + random.uniform(-1, 1)
            inis_hizi = 13.0 + random.uniform(-0.4, 0.4)
        else:
            # Görev yükü alçalışı: 9 m/s (~992 m'den), 0'a kadar
            yukseklik = max(0.0, 992.0 - (p - 65) * 9.0 + random.uniform(-0.5, 0.5))
            inis_hizi = (9.0 + random.uniform(-0.4, 0.4)) if yukseklik > 0.5 \
                else random.uniform(-0.1, 0.1)

        sicaklik = 25.0 - (yukseklik / 100.0) * 0.65 + random.uniform(-0.1, 0.1)
        basinc = 101325.0 * ((1 - 2.25577e-5 * max(yukseklik, 0)) ** 5.25588) \
            + random.uniform(-5, 5)
        # 6S LiPo (22.2V nominal): tam şarj 25.2V, kritik 19.8V.
        # Görev boyunca kabaca doğrusal düşüş simüle ediliyor.
        pil = max(20.0, 25.2 - p * 0.02) + random.uniform(-0.03, 0.03)

        return {
            "yukseklik_ham": yukseklik,   # referans düzeltmesi ana döngüde
            "inis_hizi": inis_hizi,       # >0 alçalıyor (bkz. başlıktaki not)
            "sicaklik": sicaklik,
            "basinc": basinc,
            "pil_gerilimi": pil,
            "gps_lat": 39.9255 + p * 0.00002,
            "gps_lon": 32.8367 + p * 0.00002,
            "gps_alt": MOCK_SAHA_IRTIFASI + yukseklik,
            "gps_fix": True,
            "pitch": 15.0 * random.uniform(-1, 1),
            "roll": 15.0 * random.uniform(-1, 1),
            "yaw": (p * 8) % 360,
        }


class MavlinkSensorKaynagi:
    """
    GERÇEK sensör kaynağı — F405'ten MAVLink ile okur, SensorKaynagi ile
    birebir aynı sözlük formatını döner (çağıran taraf farkı bilmez).

    F405 üzerindeki ArduCopter, EKF3 ile BMI270 (IMU) + MS5611 (baro) +
    SAM-M8Q (GPS) + QMC5883L (pusula) verilerini birleştirip bize hazır
    tutum/konum/hız veriyor — Pi'de ayrı sensör sürücüsü yazmaya gerek yok.

    Henüz F405'te olmayan tek alan SICAKLIK: asıl kaynağı Pi'ye bağlanacak
    SHT31 olacak, o sürücü yazılana kadar barometre sıcaklığı kullanılıyor.

    Mesaj gelmemişse (bağlantı yeni kurulmuş, ilk saniyeler) eksik alanlar
    güvenli varsayılanlarla doldurulur — telemetri akışı asla kesilmez,
    çünkü şartname 1 Hz kesintisiz iletim istiyor.
    """

    VARSAYILANLAR = {
        "yukseklik_ham": 0.0, "inis_hizi": 0.0, "sicaklik": 0.0,
        "basinc": 0.0, "pil_gerilimi": 0.0, "gps_lat": 0.0,
        "gps_lon": 0.0, "gps_alt": 0.0, "gps_fix": False,
        "pitch": 0.0, "roll": 0.0, "yaw": 0.0,
    }

    def __init__(self, mavlink: MavlinkBaglantisi):
        self.mavlink = mavlink
        self.yukseklik_referans = 0.0
        self._eksik_uyarisi_verildi = False

    def oku(self) -> dict:
        veri = self.mavlink.uydu_verisi_al() or {}
        sonuc = dict(self.VARSAYILANLAR)
        sonuc.update(veri)
        if not veri and not self._eksik_uyarisi_verildi:
            print("[Sensör] UYARI: F405'ten henüz MAVLink verisi gelmedi — "
                  "varsayılan (sıfır) değerlerle devam ediliyor.")
            self._eksik_uyarisi_verildi = True
        return sonuc


# ═══════════════════════════════════════════════════════════════════
#  LoRa BAĞLANTISI
# ═══════════════════════════════════════════════════════════════════
class LoRaBaglantisi:
    """
    E22-900T22S modülünün UART'ına pyserial ile bağlanır.

    LORA_PORT=None ise (varsayılan) ya da port açılamazsa OTOMATİK
    olarak MOCK moda düşer: gönderilen satırlar konsola yazılır, gelen
    komutlar dışarıdan komut_ekle_test_icin() ile enjekte edilir.

    Modül konfigürasyonu (29 Temmuz 2026'da doğrulandı, tasarım dokümanı
    1.6): 9600 8N1, Channel 18, Transparent mod.
    """

    def __init__(self, port: str | None = None, baud: int | None = None):
        # Bkz. MavlinkBaglantisi.__init__ içindeki aynı gerekçe.
        self.port = LORA_PORT if port is None else port
        self.baud = LORA_BAUD if baud is None else baud
        self.ser = None
        self._mock_komut_kuyrugu = []
        self._satir_tamponu = ""
        if self.port and SERIAL_OK:
            self._baglan()
        elif self.port and not SERIAL_OK:
            print("[LoRa] UYARI: pyserial kurulu değil, port verilse de MOCK modda kalınacak.")

    def _baglan(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=0.05)
            print(f"[LoRa] {self.port} @ {self.baud} baud bağlandı (gerçek mod).")
        except Exception as e:
            print(f"[LoRa] UYARI: {self.port} açılamadı ({e}) — MOCK moda düşülüyor.")
            self.ser = None

    def gercek_mod_mu(self) -> bool:
        return self.ser is not None and self.ser.is_open

    def gonder(self, satir: str):
        if self.gercek_mod_mu():
            try:
                self.ser.write(satir.encode("utf-8"))
                return
            except Exception as e:
                print(f"[LoRa] Gönderim hatası: {e} — bu paket kayboldu, akış devam ediyor.")
                return
        print(f"[LoRa TX - MOCK] {satir.strip()}")

    def komut_ekle_test_icin(self, satir: str):
        """Sadece mock modda: dışarıdan bir komut simüle etmek için."""
        self._mock_komut_kuyrugu.append(satir)

    def gelen_komutlari_al(self) -> list:
        if self.gercek_mod_mu():
            return self._gercek_komutlari_oku()
        komutlar = self._mock_komut_kuyrugu
        self._mock_komut_kuyrugu = []
        return komutlar

    def _gercek_komutlari_oku(self) -> list:
        """Non-blocking: sadece o an UART tamponunda hazır bekleyen
        byte'ları okur, satır sonu (\\n) gelene kadar tampon içinde
        biriktirir. 1 Hz ana döngüde her adımda çağrılır."""
        komutlar = []
        try:
            bekleyen = self.ser.in_waiting
            if bekleyen:
                self._satir_tamponu += self.ser.read(bekleyen).decode("utf-8", errors="ignore")
            while "\n" in self._satir_tamponu:
                satir, self._satir_tamponu = self._satir_tamponu.split("\n", 1)
                satir = satir.strip()
                if satir:
                    komutlar.append(satir)
        except Exception as e:
            print(f"[LoRa] Okuma hatası: {e}")
        return komutlar

    def kapat(self):
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass


# ═══════════════════════════════════════════════════════════════════
#  AKTÜATÖR — artık gerçek MAVLink komutları gönderiyor
# ═══════════════════════════════════════════════════════════════════
class Aktuator:
    """
    Ayrılma servosu, acil paraşüt ve buzzer kontrolü.

    Ayrılma ve paraşüt F405 üzerinden (MAVLink) sürülüyor — Pi'nin
    yazılımsal PWM'i servolar için titrekken, F405'in donanımsal
    zamanlayıcıları kararlı sinyal üretiyor. Buzzer ise basit bir
    aç/kapa olduğu için Pi GPIO'sundan sürülecek.
    """

    def __init__(self, mavlink: MavlinkBaglantisi):
        self.mavlink = mavlink
        self.ayrilma_servosu_acik = False

    def ayrilmayi_hazirla(self):
        """Görev başında servoyu kilitli konuma alır. Böylece açılış
        anındaki tanımsız PWM durumunda mekanizmanın kendiliğinden
        serbest kalması engellenir."""
        self.mavlink.servo_ayarla(AYRILMA_SERVO_KANALI, AYRILMA_SERVO_KAPALI_PWM)
        print("[AKTÜATÖR] Ayrılma servosu kilitli konuma alındı.")

    def ayrilmayi_tetikle(self):
        self.mavlink.servo_ayarla(AYRILMA_SERVO_KANALI, AYRILMA_SERVO_ACIK_PWM)
        self.ayrilma_servosu_acik = True
        print("[AKTÜATÖR] Ayrılma mekanizması tetiklendi.")

    def acil_parasutu_ac(self):
        self.mavlink.parasutu_ac()

    def buzzer_baslat(self):
        # TODO(donanım): Pi GPIO pinini HIGH yaparak buzzer'ı sürekli
        # çalıştır (kurtarma ekibi bulana kadar durmayacak — Md.28).
        # Pi elde olmadığı için pin numarası henüz atanmadı.
        print("[AKTÜATÖR] Buzzer aktifleştirildi (kurtarma ekibi bulana kadar).")

    def s2d_kodunu_ilet(self, kod: str, lora: LoRaBaglantisi):
        lora.gonder(f"S2D,{kod}\n")


# ═══════════════════════════════════════════════════════════════════
#  PAKET NO / ZAMAN KALICILIĞI (Şartname Md.17-18)
# ═══════════════════════════════════════════════════════════════════
def durumu_yukle() -> dict:
    if os.path.exists(DURUM_DOSYASI):
        try:
            with open(DURUM_DOSYASI, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"paket_no": 0, "gorev_baslangic_epoch": None}


def durumu_kaydet(durum: dict):
    try:
        with open(DURUM_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(durum, f)
    except OSError as e:
        print(f"[UYARI] Durum dosyası kaydedilemedi: {e}")


# ═══════════════════════════════════════════════════════════════════
#  ARAS HATA KODU — burası GERÇEK/OTORİTER kaynak (yer istasyonu
#  sadece bu kodu ayrıştırır, kendi hesaplamaz)
# ═══════════════════════════════════════════════════════════════════
def aras_hesapla(uydu_status: int, inis_hizi: float, gps_fix: bool,
                  ayrildi: bool, acil_parasut_aktif: bool) -> str:
    hiz_err = 0
    if uydu_status == DURUM_GY_INIS:
        hiz_err = 0 if GY_HIZ_MIN <= abs(inis_hizi) <= GY_HIZ_MAX else 1

    gps_err = 0 if gps_fix else 1

    ayr_err = 0
    if uydu_status >= DURUM_GY_INIS:
        ayr_err = 0 if ayrildi else 1

    para_err = 1 if acil_parasut_aktif else 0

    return f"{hiz_err}{gps_err}{ayr_err}{para_err}"


# ═══════════════════════════════════════════════════════════════════
#  ANA UÇUŞ YAZILIMI SINIFI
# ═══════════════════════════════════════════════════════════════════
class UcusYazilimi:
    def __init__(self):
        self.mavlink = MavlinkBaglantisi()
        self.lora = LoRaBaglantisi()
        self.aktuator = Aktuator(self.mavlink)

        # Gerçek MAVLink varsa F405'ten oku, yoksa mock profille devam et.
        if self.mavlink.gercek_mod_mu():
            self.sensor = MavlinkSensorKaynagi(self.mavlink)
            print("[SİSTEM] Sensör kaynağı: F405 / MAVLink (gerçek).")
        else:
            self.sensor = SensorKaynagi()
            print("[SİSTEM] Sensör kaynağı: MOCK uçuş profili.")

        durum = durumu_yukle()
        self.paket_no = durum["paket_no"]
        self.gorev_baslangic = durum["gorev_baslangic_epoch"] or time.time()
        if durum["gorev_baslangic_epoch"] is None:
            durum["gorev_baslangic_epoch"] = self.gorev_baslangic
            durumu_kaydet(durum)

        self.uydu_status = DURUM_UCUSA_HAZIR
        self.ayrildi = False
        self.acil_parasut_aktif = False
        self.yukseklik_referans = 0.0
        self._son_ham_yukseklik = 0.0

        self._asiri_hiz_baslangic = None   # acil paraşüt 10 sn kuralı için
        self._bonus1_hover_baslangic = None
        self.bonus1_basarili = False
        self.son_s2d_kodu = "000000"       # telemetri RHRHRH alanına yansıyacak

        # İniş sonrası davranış (Md.27/28, sf.7)
        self._inis_zamani = None            # KURTARMA'ya geçildiği an (epoch)
        self._buzzer_baslatildi = False
        self.telemetri_iletimi_aktif = True  # 60 sn sonra False olur

        self._sd_log_hazirla()
        # Ayrılma servosunu görev başında kilitli konuma al.
        self.aktuator.ayrilmayi_hazirla()

    # ── SD kart log (Md.19) ────────────────────────────────────────
    def _sd_log_hazirla(self):
        if not os.path.exists(SD_LOG_YOLU):
            with open(SD_LOG_YOLU, "w", encoding="utf-8") as f:
                f.write("PAKET_NO,UYDU_STATUS,HATA_KODU,TARIH_SAAT,BASINC,YUKSEKLIK,"
                         "INIS_HIZI,SICAKLIK,PIL_GERILIMI,GPS_LAT,GPS_LON,GPS_ALT,"
                         "PITCH,ROLL,YAW,RHRHRH,TAKIM_NO\n")

    def _sd_log_yaz(self, satir: str):
        try:
            with open(SD_LOG_YOLU, "a", encoding="utf-8") as f:
                f.write(satir + "\n")
        except OSError as e:
            print(f"[UYARI] SD log yazılamadı: {e}")

    # ── Durum makinesi ─────────────────────────────────────────────
    # inis_hizi > 0 = alçalıyor (bkz. dosya başındaki konvansiyon notu)
    def _durumu_guncelle(self, yukseklik: float, inis_hizi: float):
        if self.uydu_status == DURUM_UCUSA_HAZIR and yukseklik > 2:
            self.uydu_status = DURUM_YUKSELME
        elif self.uydu_status == DURUM_YUKSELME and inis_hizi > 0:
            self.uydu_status = DURUM_MODEL_UYDU_INIS
        elif self.uydu_status == DURUM_MODEL_UYDU_INIS:
            if abs(yukseklik - AYRILMA_IRTIFA) <= AYRILMA_TOLERANS and not self.ayrildi:
                self._ayrilmayi_gerceklestir()
            elif self.ayrildi:
                self.uydu_status = DURUM_GY_INIS
        elif self.uydu_status == DURUM_AYRILMA:
            self.uydu_status = DURUM_GY_INIS
        elif self.uydu_status == DURUM_GY_INIS and yukseklik <= 0.5:
            self.uydu_status = DURUM_KURTARMA

        if self.uydu_status == DURUM_KURTARMA and self._inis_zamani is None:
            # Yere değme anı — buzzer HEMEN başlar (Md.28), telemetri
            # kapanış sayacı burada başlatılır (Md.27/sf.7).
            self._inis_zamani = time.time()
            if not self._buzzer_baslatildi:
                self.aktuator.buzzer_baslat()
                self._buzzer_baslatildi = True

    def _ayrilmayi_gerceklestir(self):
        self.uydu_status = DURUM_AYRILMA
        self.ayrildi = True
        self.aktuator.ayrilmayi_tetikle()

    # ── Acil paraşüt kontrolü (Md.10) ──────────────────────────────
    def _acil_parasut_kontrol(self, yukseklik: float, inis_hizi: float):
        if self.acil_parasut_aktif:
            return
        # DİKKAT: Burada abs() KULLANILMAZ. Şartname Md.10 "iniş hızının
        # 16 m/s'yi aşması" diyor — yükselme hızından bahsetmiyor.
        # Konvansiyonumuzda inis_hizi > 0 alçalma demek (bkz. dosya
        # başındaki not), o yüzden doğrudan işaretli karşılaştırma
        # yapılıyor.
        #
        # v1.4'te düzeltilen HATA: önceki sürüm abs(inis_hizi) > eşik
        # kullanıyordu. Tırmanışta hız -30 m/s olduğu için mutlak değeri
        # eşiği aşıyor ve paraşüt HAVALANIRKEN açılıyordu (8 Ağustos 2026
        # Pi testinde 330 metrede tetiklendi). Gerçek uçuşta bu görevi
        # kaybettirirdi.
        if inis_hizi > ACIL_PARASUT_HIZ_ESIK:
            if self._asiri_hiz_baslangic is None:
                self._asiri_hiz_baslangic = time.time()
            sure = time.time() - self._asiri_hiz_baslangic
            if sure > ACIL_PARASUT_SURE_ESIK and yukseklik > ACIL_PARASUT_MIN_IRTIFA:
                self.acil_parasut_aktif = True
                self.aktuator.acil_parasutu_ac()
        else:
            self._asiri_hiz_baslangic = None

    # ── BONUS-1 tespiti (yürütme ArduPilot flight mode'da, Md.36) ──
    def _bonus1_kontrol(self, yukseklik: float, inis_hizi: float):
        if self.bonus1_basarili or not self.ayrildi:
            return
        banda_girdi = (BONUS1_IRTIFA_MIN <= yukseklik <= BONUS1_IRTIFA_MAX
                       and abs(inis_hizi) <= BONUS1_HIZ_ESIK)
        if banda_girdi:
            if self._bonus1_hover_baslangic is None:
                self._bonus1_hover_baslangic = time.time()
            if time.time() - self._bonus1_hover_baslangic >= BONUS1_SURE_ESIK:
                self.bonus1_basarili = True
                print("[BONUS-1] Konum koruma başarılı.")
        else:
            self._bonus1_hover_baslangic = None

    # ── Gelen komutları işle ───────────────────────────────────────
    def _komutlari_isle(self):
        for satir in self.lora.gelen_komutlari_al():
            satir = satir.strip()
            if satir == "CMD,ZERO":
                self.yukseklik_referans = self._son_ham_yukseklik
                print("[KOMUT] Yükseklik referansı sıfırlandı.")
            elif satir == "CMD,SEP":
                if not self.ayrildi:
                    self._ayrilmayi_gerceklestir()
                    print("[KOMUT] Manuel ayrılma uygulandı.")
            elif satir == "CMD,PARA":
                if not self.acil_parasut_aktif:
                    self.acil_parasut_aktif = True
                    self.aktuator.acil_parasutu_ac()
                    print("[KOMUT] Manuel acil paraşüt uygulandı.")
            else:
                m = re.match(r"^CMD,S2D,([0-2][RGB][0-2][RGB][0-2][RGB])$", satir)
                if m:
                    self.son_s2d_kodu = m.group(1)
                    self.aktuator.s2d_kodunu_ilet(self.son_s2d_kodu, self.lora)
                    print(f"[KOMUT] S2D kodu iletildi: {self.son_s2d_kodu}")

    # ── Tek bir 1 Hz döngü adımı ────────────────────────────────────
    def adim(self):
        veri = self.sensor.oku()
        self._son_ham_yukseklik = veri["yukseklik_ham"]
        yukseklik = veri["yukseklik_ham"] - self.yukseklik_referans
        inis_hizi = veri["inis_hizi"]

        self._durumu_guncelle(yukseklik, inis_hizi)
        self._acil_parasut_kontrol(yukseklik, inis_hizi)
        self._bonus1_kontrol(yukseklik, inis_hizi)
        self._komutlari_isle()

        hata_kodu = aras_hesapla(self.uydu_status, inis_hizi, veri["gps_fix"],
                                  self.ayrildi, self.acil_parasut_aktif)

        self.paket_no += 1
        saat = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        satir = (f"{self.paket_no},{self.uydu_status},{hata_kodu},{saat},"
                 f"{veri['basinc']:.1f},{yukseklik:.1f},{inis_hizi:.2f},"
                 f"{veri['sicaklik']:.1f},{veri['pil_gerilimi']:.2f},"
                 f"{veri['gps_lat']:.6f},{veri['gps_lon']:.6f},{veri['gps_alt']:.1f},"
                 f"{veri['pitch']:.2f},{veri['roll']:.2f},{veri['yaw']:.2f},"
                 f"{self.son_s2d_kodu},{TAKIM_NO}")

        # SD log HER ZAMAN yazılır (Md.19/27) — kesilen sadece kablosuz
        # iletimdir, yerel kayıt değil.
        self._sd_log_yaz(satir)

        if self.telemetri_iletimi_aktif:
            if (self._inis_zamani is not None
                    and time.time() - self._inis_zamani >= INIS_SONRASI_TELEMETRI_SURESI):
                self.telemetri_iletimi_aktif = False
                print(f"[SİSTEM] İniş sonrası {INIS_SONRASI_TELEMETRI_SURESI:.0f} sn doldu — "
                      f"telemetri iletimi durduruldu (SD kayıt devam ediyor).")
            else:
                self.lora.gonder(satir + "\n")

        durumu_kaydet({"paket_no": self.paket_no,
                        "gorev_baslangic_epoch": self.gorev_baslangic})

        return satir

    def calistir(self):
        print(f"Uçuş yazılımı başladı. Takım: {TAKIM_NO}, başlangıç paket no: {self.paket_no}")
        try:
            while True:
                baslangic = time.time()
                self.adim()
                gecen = time.time() - baslangic
                time.sleep(max(0.0, (1.0 / GONDERME_HZ) - gecen))
        except KeyboardInterrupt:
            print("Durduruldu.")
        finally:
            self.lora.kapat()
            self.mavlink.kapat()


if __name__ == "__main__":
    UcusYazilimi().calistir()

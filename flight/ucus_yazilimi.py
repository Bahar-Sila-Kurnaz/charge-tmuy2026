"""
CHARGE — TÜRKSAT TMUY 2026 SİGMA — UÇUŞ YAZILIMI (Raspberry Pi Zero 2W)
═══════════════════════════════════════════════════════════════════════
Bu dosya Pi Zero 2W üzerinde çalışacak ana görev yazılımının TASLAĞIDIR.
Donanım (Pi, F405, LoRa modülü, sensörler) henüz elimizde olmadığı için
şu an MOCK (sahte) sensör/UART katmanlarıyla çalışıyor — yer istasyonu
kodundaki simülasyon moduyla birebir aynı mantık.

Donanım gelince değişecek olan SADECE aşağıdaki sınıfların içi:
  - SensorKaynagi (gerçek I2C/MAVLink okuması)
  - LoRaBaglantisi (gerçek pyserial UART bağlantısı)
  - Aktuator (gerçek GPIO/servo/MAVLink komutları)
Dış mantık (paketleme, ARAS, komut işleme, kalıcılık) DEĞİŞMEYECEK.

Protokol kaynağı: CHARGE_yazilim_tasarim_dokumani.md — Bölüm 1.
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

# ═══════════════════════════════════════════════════════════════════
#  KONFİGÜRASYON
# ═══════════════════════════════════════════════════════════════════
TAKIM_NO = "782777"
GONDERME_HZ = 1.0                     # şartname: 1 Hz zorunlu
SD_LOG_YOLU = "UCUS_TLM_LOG.csv"       # uydu üzerindeki SD kart yolu (mock: yerel dosya)
DURUM_DOSYASI = "ucus_durum.json"      # paket no + zaman kalıcılığı için

# LoRa (E22-900T22S) UART ayarları — bkz. CHARGE_yazilim_tasarim_dokumani.md 1.6
# LORA_PORT = None bırakılırsa LoRaBaglantisi otomatik MOCK modda çalışır (konsola
# yazar), donanım (Pi) elinize geçince gerçek portu buraya yazmanız yeterli
# (örn. Windows'ta "COM5", Raspberry Pi OS'ta genelde "/dev/serial0" veya "/dev/ttyUSB0").
LORA_PORT = None
LORA_BAUD = 9600   # KESİNLEŞTİ — yer_istasyonu.py ve iot_istasyonu.ino ile aynı

AYRILMA_IRTIFA = 1000.0                # m, ±10 m tolerans (şartname Md.6)
AYRILMA_TOLERANS = 10.0
GY_HIZ_MIN, GY_HIZ_MAX = 8.0, 10.0     # m/s, ARAS hız kriteri (Md.2.2)
ACIL_PARASUT_HIZ_ESIK = 16.0           # m/s
ACIL_PARASUT_SURE_ESIK = 10.0          # sn
ACIL_PARASUT_MIN_IRTIFA = 100.0        # m, bu irtifanın altında zorunlu açılmalı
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


# ═══════════════════════════════════════════════════════════════════
#  SENSÖR KAYNAĞI — şu an MOCK, donanım gelince gerçek okumayla değişecek
# ═══════════════════════════════════════════════════════════════════
class SensorKaynagi:
    """
    Gerçek donanımda burası:
      - BMI270 (IMU, FC üzerinde) + QMC5883L + MS5611 + SAM-M8Q + SHT31 +
        INA226 sensörlerini I2C/UART üzerinden okuyacak, VEYA
      - F405'ten pymavlink ile ATTITUDE / GLOBAL_POSITION_INT / SYS_STATUS
        mesajlarını çekip aynı sözlük formatına çevirecek.
    Şimdilik yer istasyonundaki mock profille aynı mantıkla sahte uçuş
    üretiyor — bu sayede telemetri/ARAS/komut mantığını donanımsız test
    edebiliyoruz.
    """

    def __init__(self):
        self._paket_sayac_dongu = 0
        self.yukseklik_referans = 0.0   # CMD,ZERO ile sıfırlanabilir

    def oku(self) -> dict:
        self._paket_sayac_dongu += 1
        p = self._paket_sayac_dongu % 150

        if p < 10:
            yukseklik, hiz = random.uniform(0, 1), random.uniform(-0.1, 0.1)
        elif p < 40:
            yukseklik = (p - 10) * 30.0 + random.uniform(-1, 1)
            hiz = -30.0 + random.uniform(-1, 1)
        elif p < 50:
            yukseklik = 900.0 - (p - 40) * 13.0 + random.uniform(-1, 1)
            hiz = -13.0 + random.uniform(-0.5, 0.5)
        elif p < 110:
            yukseklik = max(0.0, 770.0 - (p - 50) * 12.8 + random.uniform(-0.5, 0.5))
            hiz = -9.0 + random.uniform(-0.5, 0.5)
        else:
            yukseklik, hiz = random.uniform(0, 1), random.uniform(-0.1, 0.1)

        sicaklik = 25.0 - (yukseklik / 100.0) * 0.65 + random.uniform(-0.1, 0.1)
        basinc = 101325.0 * ((1 - 2.25577e-5 * max(yukseklik, 0)) ** 5.25588) + random.uniform(-5, 5)
        pil = max(6.0, 8.4 - p * 0.01) + random.uniform(-0.02, 0.02)

        return {
            "yukseklik_ham": yukseklik,   # referans düzeltmesi main döngüde yapılır
            "inis_hizi": hiz,
            "sicaklik": sicaklik,
            "basinc": basinc,
            "pil_gerilimi": pil,
            "gps_lat": 39.9255 + p * 0.00002,
            "gps_lon": 32.8367 + p * 0.00002,
            "gps_fix": True,
            "pitch": 15.0 * random.uniform(-1, 1),
            "roll": 15.0 * random.uniform(-1, 1),
            "yaw": (p * 8) % 360,
        }


# ═══════════════════════════════════════════════════════════════════
#  LoRa BAĞLANTISI — şu an MOCK, donanım gelince pyserial ile değişecek
# ═══════════════════════════════════════════════════════════════════
class LoRaBaglantisi:
    """
    E22-900T22S modülünün UART'ına pyserial ile bağlanır.

    LORA_PORT=None ise (varsayılan) ya da port açılamazsa OTOMATİK
    olarak MOCK moda düşer: gönderilen satırlar konsola yazılır, gelen
    komutlar dışarıdan komut_ekle_test_icin() ile enjekte edilir. Bu
    sayede donanım (Pi + LoRa modülü) elde olmadan geliştirme/test
    kesintisiz devam edebiliyor — donanım gelince tek yapılması
    gereken LORA_PORT'u gerçek port adıyla doldurmak.
    """

    def __init__(self, port: str | None = LORA_PORT, baud: int = LORA_BAUD):
        self.port = port
        self.baud = baud
        self.ser = None
        self._mock_komut_kuyrugu = []
        self._satir_tamponu = ""
        if port and SERIAL_OK:
            self._baglan()
        elif port and not SERIAL_OK:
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
#  AKTÜATÖR — şu an sadece log basıyor, donanım gelince GPIO/MAVLink olacak
# ═══════════════════════════════════════════════════════════════════
class Aktuator:
    """Ayrılma servosu (MG90S), acil paraşüt tetikleyicisi ve motor
    durdurma komutlarının gerçek donanım karşılığı buraya yazılacak."""

    def ayrilmayi_tetikle(self):
        # TODO(donanım): MG90S servo GPIO/PWM tetikleme
        print("[AKTÜATÖR] Ayrılma mekanizması tetiklendi.")

    def acil_parasutu_ac(self):
        # TODO(donanım): pymavlink ile MAV_CMD_DO_PARACHUTE (param1=2,
        # "Release Parachute") gönder. ArduCopter'ın CHUTE_OPTIONS bit1=0
        # (varsayılan, bkz. charge_v0.1_taslak.param) ayarıyla bu komut
        # ÖNCE otomatik disarm eder SONRA paraşütü serbest bırakır —
        # ayrı bir "motorları durdur" komutu göndermeye GEREK YOK.
        print("[AKTÜATÖR] MAV_CMD_DO_PARACHUTE(param1=2) gönderildi — "
              "FC otomatik disarm edip paraşütü açacak.")

    def buzzer_baslat(self):
        # TODO(donanım): GPIO pinini HIGH yaparak buzzer'ı sürekli çalıştır
        # (kurtarma ekibi bulana kadar durmayacak — Md.28)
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
#  ARAS HATA KODU — burası artık GERÇEK/OTORİTER kaynak (ground station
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
        self.sensor = SensorKaynagi()
        self.lora = LoRaBaglantisi()
        self.aktuator = Aktuator()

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

        self._asiri_hiz_baslangic = None   # acil paraşüt 10 sn kuralı için
        self._bonus1_hover_baslangic = None
        self.bonus1_basarili = False
        self.son_s2d_kodu = "000000"       # telemetri RHRHRH alanına yansıyacak

        # İniş sonrası davranış (Md.27/28, sf.7)
        self._inis_zamani = None            # KURTARMA'ya geçildiği an (epoch)
        self._buzzer_baslatildi = False
        self.telemetri_iletimi_aktif = True  # 60 sn sonra False olur

        self._sd_log_hazirla()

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

    # ── Durum makinesi (basitleştirilmiş — gerçek geçişler ArduPilot/
    #    F405'ten gelen uçuş fazı bilgisiyle netleştirilecek) ────────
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
        if abs(inis_hizi) > ACIL_PARASUT_HIZ_ESIK:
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
                 f"{veri['gps_lat']:.6f},{veri['gps_lon']:.6f},{yukseklik:.1f},"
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


if __name__ == "__main__":
    UcusYazilimi().calistir()

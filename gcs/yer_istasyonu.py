import sys
import os
import csv
import random
import threading
import re
import time
import math
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QGridLayout, QTextEdit,
    QComboBox, QGroupBox, QFrame, QSizePolicy,
)
from PyQt6.QtGui import (
    QImage, QPixmap, QPainter, QPen, QBrush, QColor, QFont,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
import pyqtgraph as pg

# ═══════════════════════════════════════════════════════════════════
#  DEĞİŞİKLİK NOTLARI (v1.1)
# ═══════════════════════════════════════════════════════════════════
# 1. [KRİTİK] Hata kodu artık TEK bir kaynaktan geliyor: paketin
#    kendisi. Ground station kendi başına yeniden hesaplayıp panel/
#    ham veri/CSV arasında tutarsızlık üretmiyor (ekran görüntüsünde
#    görülen 00100 / 00000 çelişkisinin kök nedeni buydu).
# 2. [KRİTİK] Manuel "Ayrılma" / "Acil Paraşüt" butonları artık ARAS
#    durumunu DOĞRUDAN yeşile/kırmızıya çekmiyor; gerçek onay sadece
#    telemetriden (uydu statüsü / hata kodu) geliyor. Böylece bir
#    komutun GÖNDERİLMESİ ile GERÇEKLEŞMESİ birbirine karıştırılmıyor.
# 3. [KRİTİK] Seri porttan gelen hata_kodu alanı uzunluk/karakter
#    doğrulamasından geçiriliyor (aksi halde bozuk veri IndexError
#    ile uçuş ortasında programı çökertebilirdi).
# 4. [ORTA] HIZ ARAS biti artık sadece Şartname Madde 2.2'nin tanımına
#    uygun şekilde SADECE Görev Yükü inişinde (8-10 m/s) değerlendirilir.
#    AYRILMA biti de sadece ayrılmanın gerçekleşmiş OLMASI gereken
#    fazda değerlendirilir (çıkışta/pasif inişte gereksiz kırmızı alarm
#    kaldırıldı).
# 6. [ORTA] Simülasyon ve gerçek seri bağlantı artık AYNI ANDA
#    çalışamıyor (karışık/duplicate veri riski ortadan kalktı).
# 7. [ORTA] Sesli alarm artık Windows dışında da çalışıyor (QApplication.beep).
# 8. [KÜÇÜK] S2D-IoT şifre doğrulaması artık sadece 0-2 rakam ve R/G/B
#    harflerini kabul ediyor (şartnamedeki sabit yapı).
# 9. [KÜÇÜK] "Yükseklik Sıfırla" komutu eklendi (Uçuş Günü Planı Md.4.4/4).
# 10.[KÜÇÜK] Yükselmeye geçişte video kaydı otomatik başlıyor (manuel
#    buton unutulursa veri kaybı riski azaltıldı).
#
# ── v1.2 GÜNCELLEMESİ ────────────────────────────────────────────
# 11.[KRİTİK] Hata kodu 5 haneden 4 haneye düşürüldü. Şartname Madde
#    2.2'de sadece 4 koşul (Hız/GPS/Ayrılma/Acil Paraşüt) tanımlı ve
#    örnekler de 4 hanelidir (<0000>,<0100>,<0001>); "5 haneli" ifadesi
#    şartnamenin kendi çelişkisiydi. Tanımsız "Sensör Durumu" biti
#    tamamen kaldırıldı.
# 12.[KRİTİK] BONUS-2 (S2D-IoT) komut girişi artık ayrı, açıkça
#    etiketlenmiş bir "🎯 BONUS GÖREVLERİ" panelinde — hakemin
#    görebileceği şekilde üst sırada ve vurgulu kenarlıkla gösteriliyor.
# 13.[BİLGİ] BONUS-1 (Konum Koruma) şartnameye göre TAMAMEN OTONOMDUR;
#    yer istasyonundan komut gönderilmez, uydu 200 m AGL'de kendi
#    algoritmasıyla irtifa sabitler. Bu yüzden komut kutusu YOK, ama
#    hakemin başarıyı görebilmesi için gerçek zamanlı bir İZLEME
#    göstergesi eklendi (aynı panelde).
#
# ── v1.3 GÜNCELLEMESİ (Claude incelemesi sonrası) ────────────────
# 14.[KRİTİK] Komut string formatı, uçuş yazılımıyla üzerinde
#    anlaşılan protokole hizalandı: "CMD:SEP" -> "CMD,SEP\n" gibi.
#    Virgül ayraç + satır sonu (\n) olmadan uçuş tarafındaki
#    readline() tabanlı parser komutu hiç tanımayabilir ya da bir
#    sonraki veriyle karışabilirdi.
# 15.[KRİTİK] Kamera artık sabit index 0'a bağlanmıyor. Yarışma
#    laptopunda dahili webcam da olabileceğinden (çoğu dizüstüde
#    var), index 0 EWRF OTG video alıcısı yerine laptopun kendi
#    kamerasını yakalayabilirdi. Şimdi bir "Kamera" seçim kutusu var;
#    kullanıcı doğru cihazı deneyip seçebiliyor.
# 16.[KESİNLEŞTİ] BAUD_RATE=9600 olarak karara bağlandı (önceki taslak
#    115200'dü). Sebep: SoftwareSerial köprüler (yer istasyonu + IoT
#    Arduino) 115200'de AVR'de güvenilir değil; 9600 hem SoftwareSerial
#    için güvenli hem E22 fabrika varsayılanı hem de paket boyutumuz
#    (~200 byte/1Hz) için fazlasıyla yeterli. LoRa modülleri fiziksel
#    konfigüre edilirken bu değer kullanılacak.
# 17.[KÜÇÜK] S2D-IoT komut adı "IOT" değil "S2D" olarak standardize
#    edildi (şartnamenin kendi "S2D-IOT" adlandırmasıyla ve bu koddaki
#    mevcut kullanımla tutarlı olsun diye).
#
# ── v1.4 GÜNCELLEMESİ (QR/FRR test senaryosu incelemesi sonrası) ──
# 18.[KRİTİK] SerialOkuyucu artık bağlantı koparsa (titreşim/düşme
#    testi sırasında olası bir USB/kablo sarsıntısı gibi) OTOMATİK
#    olarak yeniden bağlanmayı deniyor (2 sn aralıklarla, kullanıcı
#    elle "KES" demediği sürece sonsuza kadar). Önceden bağlantı
#    koptuğunda thread sessizce duruyordu, elle "KES"+"BAĞLAN"
#    gerekiyordu — FRR'nin titreşim testi (Md.4.2) sırasında veri
#    iletiminin KESİNTİSİZ devam etmesi gerektiği için bu risk
#    kapatıldı. Hata mesajı spam olmasın diye sadece kesintinin
#    BAŞINDA bir kez gösteriliyor, yeniden bağlanınca "✓ Bağlantı
#    yeniden kuruldu" mesajıyla bilgilendiriliyor.
#
# ── v1.5 GÜNCELLEMESİ (takım arkadaşının sistem planı incelemesi) ──
# 19.[KRİTİK] Kamera okuma artık ayrı bir thread'de (VideoOkuyucu).
#    Önceden QTimer (33ms) ile ANA GUI thread'inde cv2.read()
#    çağrılıyordu — kamera sürücüsü/USB yavaşlarsa ya da tıkanırsa,
#    o okuma bitene kadar TÜM arayüz (komut butonları dahil) donardı.
#    Bu risk özellikle "APAM tetiklerken arayüz donmamalı" gerekliliği
#    açısından kritik. Video kaydı (VideoWriter.write, disk I/O) da
#    aynı sebeple bu arka plan thread'ine taşındı. GUI thread'i artık
#    sadece hazır bir frame'i ekrana basıyor (hafif işlem).
# ═══════════════════════════════════════════════════════════════════

# ── Opsiyonel bağımlılıklar ──────────────────────────────────────
try:
    import cv2
    CV2_OK = True
    # OpenCV'nin kendi düşük seviye kamera hatalarını (MSMF/DirectShow
    # "can't grab frame" gibi) konsola sürekli basmasını sustur — bu
    # loglar bizim kodumuzdan gelmiyor, OpenCV'nin kendi kütüphanesinden
    # geliyor ve kamera erişilemezken konsolu kullanılmaz hale getiriyor.
    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_SILENT)
    except Exception:
        pass
except ImportError:
    CV2_OK = False
    print("[!] opencv-python bulunamadı — video pasif.")

try:
    import serial
    import serial.tools.list_ports
    SERIAL_OK = True
except ImportError:
    SERIAL_OK = False
    print("[!] pyserial bulunamadı — seri port pasif.")

# ── Opsiyonel ses (sadece Windows'ta mevcuttur) ───────────────────
try:
    import winsound
    WINSOUND_OK = True
except ImportError:
    WINSOUND_OK = False

# ═══════════════════════════════════════════════════════════════════
#  KONFİGÜRASYON  ← Buraya takım bilgilerinizi girin
# ═══════════════════════════════════════════════════════════════════
TAKIM_NO  = "782777"      # Takım numaranız
# BAUD_RATE: 9600 olarak KESİNLEŞTİRİLDİ (bkz. CHARGE_yazilim_tasarim_dokumani.md
# Bölüm 1.6). Sebep: yer istasyonu + IoT Arduino köprüleri muhtemelen SoftwareSerial
# kullanacak (donanımsal UART USB'ye ayrılmış) — SoftwareSerial 115200'de AVR'de
# güvenilir değil, 9600 güvenli. E22 modüllerinin fabrika varsayılanı da 9600.
# Paket boyutumuz (~200 byte, 1 Hz) 9600'de bile bolca pay bırakıyor, hız kazancına
# gerek yok. LoRa modülleri konfigüre edilirken bu değerle eşleştirilecek.
BAUD_RATE = 9600
MAX_NOKTA = 60           # Grafikte görünecek maksimum veri sayısı
KAMERA_MAX_INDEX = 4      # Kamera arama sırasında denenecek en yüksek index

# ─── Uydu durumu tanımları ───────────────────────────────────────
UYDU_DURUM = {
    0: ("Uçuşa Hazır",     "#64748b"),
    1: ("Yükselme  ↑",     "#38bdf8"),
    2: ("Model Uydu İniş", "#fbbf24"),
    3: ("Ayrılma  !",      "#fb923c"),
    4: ("GY İniş  ↓",      "#4ade80"),
    5: ("Kurtarma  📍  ",    "#f87171"),
}

# ─── Genel stil ──────────────────────────────────────────────────
ANA_STIL = """
QMainWindow, QWidget { background:#0d0320; color:#e2e8f0; }
QGroupBox {
    color:#c48cff; font-weight:bold; font-size:10px;
    border:1px solid #3d1f6e; border-radius:5px;
    margin-top:8px; padding-top:5px;
}
QGroupBox::title { subcontrol-origin:margin; left:8px; }
QPushButton {
    background:#1e0b3e; color:#e2e8f0;
    border:1px solid #5b2d9e; border-radius:4px;
    padding:5px 10px; font-weight:bold;
}
QPushButton:hover  { background:#2d1b5e; }
QPushButton:pressed{ background:#3d2b6e; }
QLineEdit, QComboBox {
    background:#1a0b2e; color:#e2e8f0;
    border:1px solid #3d1f6e; border-radius:4px; padding:3px;
}
QTextEdit {
    background:#070012; color:#00ff99;
    font-family:Consolas; font-size:9px;
    border:1px solid #2d1b4e; border-radius:4px;
}
"""


# ═══════════════════════════════════════════════════════════════════
#  ARAS HATA KODU HESAPLAMA
#  (Gerçek uçuşta bu hesap UYDUNUN uçuş bilgisayarında yapılır ve
#   hata kodu telemetri paketinin İÇİNDE yere gönderilir — Madde 35.
#   Ground station gerçek seri veride bu kodu SADECE ayrıştırır,
#   yeniden hesaplamaz. Bu fonksiyon SADECE simülasyon/mock modunda,
#   uydunun firmware'inin yapacağı hesabı taklit etmek için kullanılır.)
# ═══════════════════════════════════════════════════════════════════
def _hesapla_hata_kodu(d: dict, uydu_status: int, ayrildi: bool, parasut_aktif: bool) -> str:
    """4 haneli ARAS hata kodu — Şartname Madde 2.2'nin tanımına
    BİREBİR uyar: <HIZ><GPS KONUM><AYRILMA><ACİL PARAŞÜT>."""
    hiz_mutlak = abs(d["inis_hizi"])

    # HIZ biti — Şartname Madde 2.2: SADECE Görev Yükü (GY) inişi
    # için tanımlıdır (8-10 m/s). Taşıyıcı+GY ortak pasif iniş fazı
    # (12-16 m/s, Tablo-1) resmi ARAS hata koduna dahil edilmez;
    # arayüzdeki sabit "(8-10 m/s)" etiketiyle de bu şekilde tutarlıdır.
    if uydu_status == 4:
        hiz_err = 0 if 8.0 <= hiz_mutlak <= 10.0 else 1
    else:
        hiz_err = 0

    gps_err = 0 if (d["gps_lat"] != 0.0 or d["gps_lon"] != 0.0) else 1

    # AYRILMA biti — sadece ayrılmanın GERÇEKLEŞMİŞ OLMASI GEREKEN
    # fazda (GY inişi ve sonrası) değerlendirilir. Çıkış/pasif iniş
    # sırasında ayrılma henüz beklenmediği için hata sayılmaz.
    if uydu_status >= 4:
        ayr_err = 0 if ayrildi else 1
    else:
        ayr_err = 0

    para_err = 1 if parasut_aktif else 0

    return f"{hiz_err}{gps_err}{ayr_err}{para_err}"


# ═══════════════════════════════════════════════════════════════════
#  SİNYAL KÖPRÜSÜ  (Thread → UI güvenli aktarım)
# ═══════════════════════════════════════════════════════════════════
class Kopru(QObject):
    yeni_veri  = pyqtSignal(dict)
    ham_satir  = pyqtSignal(str)
    baglanti_hatasi  = pyqtSignal(str)
    baglanti_kuruldu = pyqtSignal()   # v1.4: ilk bağlantı VEYA otomatik yeniden bağlanma başarılı olduğunda
    yeni_frame     = pyqtSignal(object)  # v1.5: VideoOkuyucu -> GUI (numpy BGR frame)
    kamera_hatasi  = pyqtSignal()        # v1.5: art arda okuma hatası (kamera koptu/erişilemiyor)

# ═══════════════════════════════════════════════════════════════════
#  SERİAL OKUYUCU THREAD
# ═══════════════════════════════════════════════════════════════════
class SerialOkuyucu(threading.Thread):
    """
    v1.4: Bağlantı koparsa (örn. FRR titreşim/düşme testi sırasında
    USB/kablonun geçici sarsılması) thread artık SESSİZCE ÖLMÜYOR —
    kullanıcı elle "KES" demediği sürece YENIDEN_BAGLAN_ARALIGI_SN
    aralıklarla portu tekrar açmayı dener. Bu, FRR Md.4.2'nin
    "veri iletiminin devam etmesi gerekmektedir" şartını yazılım
    tarafında mümkün olduğunca güvenceye alır (kablo tamamen kopmuşsa
    tabii ki fiziksel müdahale gerekir, ama geçici bir sarsıntı/gürültü
    kaynaklı kopmada elle "KES"+"BAĞLAN" yapmaya gerek kalmaz).
    """
    YENIDEN_BAGLAN_ARALIGI_SN = 2.0

    def __init__(self, port: str, baud: int, kopru: Kopru):
        super().__init__(daemon=True)
        self.port  = port
        self.baud  = baud
        self.kopru = kopru
        self._dur  = threading.Event()
        self.ser   = None

    def run(self):
        while not self._dur.is_set():
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=1)
                self.kopru.baglanti_kuruldu.emit()
                while not self._dur.is_set():
                    raw = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if raw:
                        self.kopru.ham_satir.emit(raw)
                        parsed = _paketi_ayristir(raw)
                        if parsed:
                            self.kopru.yeni_veri.emit(parsed)
            except Exception as e:
                if self.ser:
                    try:
                        self.ser.close()
                    except Exception:
                        pass
                    self.ser = None
                if self._dur.is_set():
                    break  # kullanıcı zaten "KES" dedi — sessizce çık, yeniden deneme
                self.kopru.baglanti_hatasi.emit(str(e))
                # dur() çağrılırsa (kullanıcı KES'e basarsa) bu bekleme
                # hemen kesilir — tam 2 sn beklemek zorunda kalmaz.
                self._dur.wait(self.YENIDEN_BAGLAN_ARALIGI_SN)

    def gonder(self, komut: str):
        try:
            if self.ser and self.ser.is_open:
                self.ser.write(komut.encode())
        except Exception:
            pass

    def dur(self):
        self._dur.set()
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass

class VideoOkuyucu(threading.Thread):
    """
    v1.5: cv2.VideoCapture.read() ve VideoWriter.write() ikisi de
    bloklayabilen I/O çağrılarıdır (kamera sürücüsü, USB, disk). Bunları
    ana GUI thread'inden çıkarıp buraya taşıdık ki kamera takılırsa
    arayüz (komut butonları dahil) donmasın. GUI thread'ine sadece
    hazır bir numpy frame sinyal ile gönderilir; ekrana basma (QImage
    dönüşümü) hafif bir işlem olduğu için orada kalabilir.
    """
    def __init__(self, kamera, kopru: Kopru, hedef_fps: float = 30.0):
        super().__init__(daemon=True)
        self.kamera = kamera
        self.kopru = kopru
        self._dur = threading.Event()
        self._bekleme_sn = 1.0 / hedef_fps
        self.video_kayit = None     # dışarıdan (GUI thread'inden) atanır
        self.kayit_aktif = False    # dışarıdan (GUI thread'inden) atanır
        self._hata_sayisi = 0
        self._hata_bildirildi = False

    def run(self):
        while not self._dur.is_set():
            ret, frame = self.kamera.read()
            if not ret:
                self._hata_sayisi += 1
                if self._hata_sayisi >= 15 and not self._hata_bildirildi:
                    self.kopru.kamera_hatasi.emit()
                    self._hata_bildirildi = True
                self._dur.wait(0.05)
                continue
            self._hata_sayisi = 0
            self._hata_bildirildi = False
            # Kayıt aktifse disk yazımı burada (arka plan thread'inde) olur.
            if self.kayit_aktif and self.video_kayit is not None:
                self.video_kayit.write(frame)
            self.kopru.yeni_frame.emit(frame)
            self._dur.wait(self._bekleme_sn)

    def dur(self):
        self._dur.set()


# ─── Telemetri paket ayrıştırıcı ─────────────────────────────────
def _paketi_ayristir(line: str) -> dict | None:
    try:
        p = [x.strip() for x in line.split(",")]
        if len(p) < 17:
            return None
        return {
            "paket_no":     int(p[0]),
            "uydu_status":  int(p[1]),
            "hata_kodu":    str(p[2]),
            "saat":         str(p[3]),
            "basinc":       float(p[4]),
            "yukseklik":    float(p[5]),
            "inis_hizi":    float(p[6]),
            "sicaklik":     float(p[7]),
            "pil_gerilimi": float(p[8]),
            "gps_lat":      float(p[9]),
            "gps_lon":      float(p[10]),
            "gps_alt":      float(p[11]),
            "pitch":        float(p[12]),
            "roll":         float(p[13]),
            "yaw":          float(p[14]),
            "rhrhrh":       str(p[15]),
            "takim_no":     str(p[16]),
        }
    except Exception:
        return None

# ═══════════════════════════════════════════════════════════════════
#  2D GYRO / DURUŞ BİLGİSİ WİDGET
# ═══════════════════════════════════════════════════════════════════
class GyroWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.pitch = 0.0
        self.roll  = 0.0
        self.yaw   = 0.0
        self.setMinimumSize(160, 160)

    def guncelle(self, pitch: float, roll: float, yaw: float):
        self.pitch = max(-90, min(90, pitch))
        self.roll  = roll
        self.yaw   = yaw
        self.update()

    def paintEvent(self, event):
        pr = QPainter(self)
        pr.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w // 2, h // 2
        r = min(cx, cy) - 18

        pr.setPen(QPen(QColor("#3d1f6e"), 2))
        pr.setBrush(QBrush(QColor("#070012")))
        pr.drawEllipse(cx - r, cy - r, 2 * r, 2 * r)

        pr.save()
        pr.translate(cx, cy)
        pr.rotate(self.roll)

        offset = int(self.pitch / 90.0 * r)
        pr.setClipRect(-r, -r, 2 * r, 2 * r)

        pr.setPen(Qt.PenStyle.NoPen)
        pr.setBrush(QBrush(QColor(20, 80, 200, 110)))
        pr.drawRect(-r, -r, 2 * r, r + offset)

        pr.setBrush(QBrush(QColor(100, 60, 20, 110)))
        pr.drawRect(-r, offset, 2 * r, r - offset)

        pr.setClipping(False)
        pr.setPen(QPen(QColor("#4ade80"), 2))
        pr.drawLine(-r, offset, r, offset)
        pr.restore()

        pr.setPen(QPen(QColor("#3d1f6e"), 2))
        pr.setBrush(Qt.BrushStyle.NoBrush)
        pr.drawEllipse(cx - r, cy - r, 2 * r, 2 * r)

        pr.setPen(QPen(QColor("white"), 3))
        pr.drawLine(cx - 30, cy, cx - 8,  cy)
        pr.drawLine(cx +  8, cy, cx + 30, cy)
        pr.drawLine(cx, cy - 6, cx, cy + 6)
        pr.setPen(QPen(QColor("#f87171"), 2))
        pr.drawEllipse(cx - 3, cy - 3, 6, 6)

        pr.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        pr.setPen(QColor("#f472b6"))
        pr.drawText(10, h - 75, f"PITCH: {self.pitch:+6.1f}°")
        pr.setPen(QColor("#22d3ee"))
        pr.drawText(10, h - 55, f"ROLL : {self.roll:+6.1f}°")
        pr.setPen(QColor("#facc15"))
        pr.drawText(10, h - 35, f"YAW  : {self.yaw:+6.1f}°")

# ═══════════════════════════════════════════════════════════════════
#  ALARM KUTUSU WİDGET
# ═══════════════════════════════════════════════════════════════════
class AlarmKutu(QLabel):
    YESIL = ("background:#166534;color:#bbf7d0;border:1px solid #22c55e;")
    KIRMIZI = ("background:#7f1d1d;color:#fecaca;border:1px solid #ef4444;")
    BASE = ("border-radius:5px;font-weight:bold;font-size:9px;padding:3px;")

    def __init__(self, isim: str):
        super().__init__(isim)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(35)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.set_ok()

    def set_ok(self):
        self.setStyleSheet(self.YESIL + self.BASE)

    def set_hata(self):
        self.setStyleSheet(self.KIRMIZI + self.BASE)

# ═══════════════════════════════════════════════════════════════════
#  ANA PENCERE
# ═══════════════════════════════════════════════════════════════════
class YerIstasyonu(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"SİGMA Yer İstasyonu — TÜRKSAT Model Uydu  |  Takım: {TAKIM_NO}")
        self.setGeometry(40, 40, 1500, 880)
        self.setStyleSheet(ANA_STIL)

        # ── Durum değişkenleri ─────────────────────────
        self.takim_no        = TAKIM_NO
        self.paket_sayac     = 0
        self.ayrildi         = False
        self.parasut_aktif   = False   # sadece mock hata kodu üretimi için kullanılır
        self.bagli           = False
        self.mock_aktif      = True
        self.son_inis_konum  = None
        self.zaman_referans  = None
        self.son_veri_zamani = 0.0
        self.serial_okuyucu  = None
        self.onceki_hata_kodu    = "0000"
        self._onceki_uydu_status = None
        self._otomatik_kayit_denendi = False

        # BONUS-1 (Konum Koruma) — Md.36'nın "200 m'de 10 sn KESİNTİSİZ
        # sabit kalma" koşulunu otomatik doğrulamak için:
        self.bonus1_basarili         = False   # bir kez True olunca kalıcı kalır
        self.bonus1_hover_baslangic  = None    # bandın içine kesintisiz girdiği an

        self._baglanti_hata_gosterildi = False   # v1.4: hata mesajı spam önleme

        self.kopru          = Kopru()
        self.kopru.yeni_veri.connect(self._veri_isle)
        self.kopru.ham_satir.connect(self._ham_goster)
        self.kopru.baglanti_hatasi.connect(self._baglanti_hatasi)
        self.kopru.baglanti_kuruldu.connect(self._baglanti_kuruldu)
        self.kopru.yeni_frame.connect(self._frame_goster)
        self.kopru.kamera_hatasi.connect(self._kamera_hatasi_bildir)

        # ── Grafik veri dizileri ───────────────────────
        self.t_eksen = []
        self.grafik_data = {
            "yukseklik":    [],
            "inis_hizi":    [],
            "sicaklik":     [],
            "pil_gerilimi": [],
            "basinc":       [],
            "pitch":        [],
            "roll":         [],
            "yaw":          [],
        }

        # ── CSV ────────────────────────────────────────
        # Not: self.terminal henüz oluşmadı (_arayuzu_kur() daha
        # çalışmadı) — bu yüzden başlangıç uyarıları burada birikip
        # arayüz kurulduktan SONRA terminale yazdırılır.
        self._baslangic_uyarilari = []
        self._csv_uyari_gosterildi = False
        self.csv_yolu = f"TMUY2026_{self.takim_no}_TLM.csv"
        self._csv_hazirla()

        # ── Video kaynakları ───────────────────────────
        # v1.3: Kamera artık OTOMATİK açılmıyor. Yarışma laptopunda
        # dahili webcam olma ihtimaline karşı (index 0 çakışma riski),
        # kullanıcı arayüzden doğru cihazı seçip "Kamerayı Aç" demeli.
        self.kamera        = None
        self.kamera_index  = None
        self.video_kayit   = None
        self.kayit_aktif   = False
        self.video_okuyucu = None   # v1.5: kamera okuma thread'i (_kamera_sec ile başlatılır)
        self._kamera_hata_gosterildi = False

        # ── Arayüzü kur ────────────────────────────────
        self._arayuzu_kur()

        # Arayüz artık hazır — CSV kurulumu sırasında biriken
        # uyarıları (varsa) şimdi terminale yazdır.
        for uyari in self._baslangic_uyarilari:
            self.terminal.append(f"<font color='#facc15'>{uyari}</font>")

        # ── Timer: Mock veri (1 Hz) ────────────────────
        self.mock_timer = QTimer()
        self.mock_timer.timeout.connect(self._mock_veri_uret)
        self.mock_timer.start(1000)

        # v1.5: Video artık QTimer ile değil, kamera seçilince
        # _kamera_sec() içinde başlatılan VideoOkuyucu thread'i ile
        # akıyor (bkz. yukarı, v1.5 not defteri).

        # ── Timer: Bağlantı Durumu Kontrolü (0.5 sn) ────
        self.baglanti_timer = QTimer()
        self.baglanti_timer.timeout.connect(self._baglanti_durumu_guncelle)
        self.baglanti_timer.start(500)

    # ───────────────────────────────────────────────────────────────
    #  CSV
    #  NOT 1: Türkçe Windows/Excel'de liste ayracı VİRGÜL değil NOKTALI
    #  VİRGÜL'dür (bölgesel ayar). Dosya virgülle yazılırsa Excel çift
    #  tıklamada tüm satırı tek hücrede gösterir — şartnamenin istediği
    #  "tablo değişkenlerinin ayrı gösterilmesi" kuralını ihlal eder ve
    #  %2 kesinti riski oluşturur. Bu yüzden ayraç noktalı virgül (;)
    #  olarak ayarlandı; satır/başlık/birim SIRASI şartnameyle birebir
    #  aynı kalıyor.
    #  NOT 2: Türkçe Excel'de ONDALIK ayracı VİRGÜL, NOKTA ise TARİH
    #  ayracıdır (gün.ay). Sayılar "25.0" gibi NOKTALI yazılırsa Excel
    #  bunu "25 Ocak" gibi bir TARİHE çevirir (sıcaklık/pitch/roll gibi
    #  değerler ay adına dönüşür — gerçek veri kaybı değil ama YANLIŞ
    #  GÖSTERİM). Bu yüzden tüm ondalıklı sayılar VİRGÜLLE yazılıyor.
    # ───────────────────────────────────────────────────────────────
    CSV_AYRAC = ";"

    @staticmethod
    def _sayi_tr(deger: float, ondalik: int) -> str:
        """Türkçe Excel'in ondalıklı sayıyı TARİH olarak yanlış
        yorumlamasını önlemek için nokta yerine virgül kullanır."""
        return f"{deger:.{ondalik}f}".replace(".", ",")

    @staticmethod
    def _metin_zorla(deger) -> str:
        """
        Excel, CSV'yi çift tıklayarak açtığında her sütunun tipini
        (sayı/tarih/metin) içeriğe bakarak KENDİSİ tahmin eder:
          • "20/07/2026 17:23:40" gibi bir metni TARİH sanıp kendi
            tarih biçimine çevirir (sütun dar olunca "####" gösterir).
          • "0100" gibi baştan sıfırlı bir kodu SAYI sanıp baştaki
            sıfırları siler ("0100" -> "100"), bu da ARAS hata kodunun
            hangi bitin hatalı olduğunu YANLIŞ göstermesine yol açar.
        Bu fonksiyon, ='değer' formül kalıbıyla Excel'e "bu hücre
        SABİT METİNDİR, yorumlama" der. Excel'de hücrede SADECE asıl
        değer görünür (=, " işaretleri görünmez); sadece dosya düz
        metin editörüyle (Notepad vb.) açılırsa bu sarmalayıcı görülür.
        """
        return f'="{deger}"'

    def _csv_basliklarini_yaz(self, yol: str):
        """Verilen yola başlık+birim satırlarını yazar. Dosya başka bir
        programda (Excel vb.) açıksa PermissionError fırlatır — bu
        fonksiyon kasıtlı olarak yakalamaz, çağıran taraf yönetir."""
        with open(yol, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=self.CSV_AYRAC)
            w.writerow([
                "PAKET NUMARASI", "UYDU STATUSU", "HATA KODU",
                "GONDERME SAATI", "BASINC", "YUKSEKLIK", "INIS HIZI",
                "SICAKLIK", "PIL GERILIMI", "GPS LATITUDE", "GPS LONGITUDE",
                "GPS ALTITUDE", "PITCH", "ROLL", "YAW", "RHRHRH", "TAKIM NO",
            ])
            w.writerow([
                "-", "-", "-", "GG/AA/YYYY SS:DD:SS",
                "Pa", "m", "m/s", "C", "V",
                "deg", "deg", "m", "deg", "deg", "deg", "-", "-",
            ])

    def _csv_hazirla(self):
        """
        CSV dosyasını oluşturur. Dosya başka bir programda (en sık
        neden: Excel'de açık bırakılmış olması) açıksa Windows
        PermissionError verir. Bu durumda uygulama ÇÖKMEZ — otomatik
        olarak '..._TLM_(1).csv', '..._TLM_(2).csv' ... gibi alternatif
        bir adla devam eder ve arayüz açıldığında kullanıcıyı uyarır.
        """
        try:
            self._csv_basliklarini_yaz(self.csv_yolu)
            return
        except PermissionError:
            pass
        except OSError as e:
            self._baslangic_uyarilari.append(f"⚠ CSV dosyası oluşturulamadı: {e}")
            return

        taban, uzanti = os.path.splitext(self.csv_yolu)
        for i in range(1, 100):
            alternatif = f"{taban}_({i}){uzanti}"
            try:
                self._csv_basliklarini_yaz(alternatif)
                self._baslangic_uyarilari.append(
                    f"⚠ '{os.path.basename(self.csv_yolu)}' başka bir programda "
                    f"(muhtemelen Excel'de) açık olduğu için kayıt "
                    f"'{os.path.basename(alternatif)}' adıyla başlatıldı. "
                    f"Excel'deki dosyayı kapatıp programı yeniden başlatırsanız "
                    f"orijinal ada geri dönebilirsiniz.")
                self.csv_yolu = alternatif
                return
            except PermissionError:
                continue

        self._baslangic_uyarilari.append(
            "✗ CSV dosyası hiçbir adla oluşturulamadı (izin hatası). Telemetri "
            "kaydı yapılamayacak — lütfen bu klasördeki .csv dosyalarını kapatıp "
            "programı yeniden başlatın.")

    def _csv_kaydet(self, d: dict):
        """
        Bir telemetri satırını CSV'ye ekler. Dosya o an başka bir
        programda açıksa (örn. kullanıcı uçuş ortasında Excel'de
        kontrol etmeye çalışırsa) PermissionError oluşur — bu durumda
        UYGULAMA ÇÖKMEZ, sadece o paket diske yazılamaz ve kullanıcı
        TERMİNALDE bir kez uyarılır (her saniye tekrar tekrar spam
        yapılmaz). Sorun düzelince otomatik olarak normale döner.
        """
        try:
            with open(self.csv_yolu, "a", newline="", encoding="utf-8") as f:
                csv.writer(f, delimiter=self.CSV_AYRAC).writerow([
                    d["paket_no"],  d["uydu_status"],  self._metin_zorla(d["hata_kodu"]),
                    self._metin_zorla(d["saat"]),       self._sayi_tr(d['basinc'], 1),
                    self._sayi_tr(d['yukseklik'], 1),    self._sayi_tr(d['inis_hizi'], 2),
                    self._sayi_tr(d['sicaklik'], 1),     self._sayi_tr(d['pil_gerilimi'], 2),
                    self._sayi_tr(d['gps_lat'], 6),      self._sayi_tr(d['gps_lon'], 6),
                    self._sayi_tr(d['gps_alt'], 1),
                    self._sayi_tr(d['pitch'], 2),  self._sayi_tr(d['roll'], 2), self._sayi_tr(d['yaw'], 2),
                    self._metin_zorla(d["rhrhrh"]),  d["takim_no"],
                ])
            if self._csv_uyari_gosterildi:
                self.terminal.append("<font color='#4ade80'>✓ CSV kaydı normale döndü.</font>")
                self._csv_uyari_gosterildi = False
        except PermissionError:
            if not self._csv_uyari_gosterildi:
                self.terminal.append(
                    f"<font color='#ef4444'>✗ CSV'ye yazılamıyor — '{self.csv_yolu}' "
                    f"başka bir programda (örn. Excel) açık olabilir. Dosyayı KAPATIN, "
                    f"kayıt otomatik olarak devam edecek.</font>")
                self._csv_uyari_gosterildi = True
        except OSError as e:
            if not self._csv_uyari_gosterildi:
                self.terminal.append(f"<font color='#ef4444'>✗ CSV yazma hatası: {e}</font>")
                self._csv_uyari_gosterildi = True


    # ───────────────────────────────────────────────────────────────
    #  ARAYÜZ KURULUMU
    # ───────────────────────────────────────────────────────────────
    def _arayuzu_kur(self):
        ana = QWidget()
        self.setCentralWidget(ana)
        kok = QVBoxLayout(ana)
        kok.setSpacing(3)
        kok.setContentsMargins(5, 5, 5, 5)

        kok.addWidget(self._header_yap())

        govde = QHBoxLayout()
        govde.setSpacing(5)
        govde.addLayout(self._sol_sutun(),   stretch=15)
        govde.addLayout(self._orta_sutun(),  stretch=40)
        govde.addLayout(self._sag_sutun(),   stretch=45)
        kok.addLayout(govde, stretch=1)

    def _header_yap(self) -> QFrame:
        f = QFrame()
        f.setMaximumHeight(52)
        f.setStyleSheet("QFrame{background:#120828;border:1px solid #3d1f6e;border-radius:6px;}")
        lay = QHBoxLayout(f)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(12)

        def lbl(txt, color, font_size=10, bold=False, mono=False):
            l = QLabel(txt)
            style = f"color:{color};background:transparent;border:none;"
            if bold: style += "font-weight:bold;"
            if mono: style += "font-family:Consolas;"
            style += f"font-size:{font_size}px;"
            l.setStyleSheet(style)
            return l

        self.lbl_baglanti   = lbl(" 🔴  BAĞLI DEĞİL", "#ef4444", bold=True)
        self.lbl_durum      = lbl("DURUM: —",       "#fbbf24", mono=True)
        self.lbl_paket_no   = lbl("PKT: 0",         "#94a3b8", mono=True)
        self.lbl_saat_hdr   = lbl("--:--:--",        "#38bdf8", mono=True)

        baslik = lbl("  🛰  SİGMA YER İSTASYONU", "#c48cff", font_size=13, bold=True)
        takim_lbl = lbl(f"Takım: {self.takim_no}", "#c48cff", mono=True)

        self.combo_port = QComboBox()
        self.combo_port.setMaximumWidth(115)
        self._portlari_yenile()

        btn_tara = QPushButton("  ↺  ")
        btn_tara.setMaximumWidth(28)
        btn_tara.clicked.connect(self._portlari_yenile)

        self.btn_baglan = QPushButton("  🔌  BAĞLAN")
        self.btn_baglan.setStyleSheet("background:#0369a1;color:white;font-weight:bold;border-radius:4px;padding:4px 12px;border:none;")
        self.btn_baglan.clicked.connect(self._baglan_kes)

        self.btn_mock = QPushButton("  📡  SİMÜLASYON: AÇIK")
        self.btn_mock.setStyleSheet("background:#166534;color:white;font-weight:bold;border-radius:4px;padding:4px 10px;border:none;")
        self.btn_mock.clicked.connect(self._mock_toggle)

        lay.addWidget(baslik)
        lay.addWidget(self.lbl_baglanti)
        lay.addWidget(self.lbl_durum)
        lay.addWidget(self.lbl_paket_no)
        lay.addWidget(self.lbl_saat_hdr)
        lay.addWidget(takim_lbl)
        lay.addStretch()
        for w in [self.combo_port, btn_tara, self.btn_baglan, self.btn_mock]:
            lay.addWidget(w)
        return f

    def _sol_sutun(self) -> QVBoxLayout:
        lay = QVBoxLayout()
        lay.setSpacing(4)

        vg = QGroupBox("  📷  Canlı Video Akışı")
        vg.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        vl = QVBoxLayout(vg)
        vl.setContentsMargins(4, 4, 4, 4)

        # v1.3: Kamera seçim satırı eklendi — EWRF OTG video alıcısı
        # ile laptopun dahili webcam'i karışmasın diye kullanıcı hangi
        # cihaz index'inin doğru olduğunu görüp seçebiliyor.
        kam_sec_lay = QHBoxLayout()
        self.combo_kamera = QComboBox()
        self.combo_kamera.setMaximumWidth(70)
        for i in range(KAMERA_MAX_INDEX + 1):
            self.combo_kamera.addItem(str(i))
        btn_kamera_tara = QPushButton("  ↺  ")
        btn_kamera_tara.setMaximumWidth(28)
        btn_kamera_tara.setToolTip("Bağlı kamera cihazlarını tara")
        btn_kamera_tara.clicked.connect(self._kameralari_tara)
        self.btn_kamera_ac = QPushButton("  📷  Kamerayı Aç")
        self.btn_kamera_ac.clicked.connect(self._kamera_sec)
        kam_sec_lay.addWidget(QLabel("Kamera:"))
        kam_sec_lay.addWidget(self.combo_kamera)
        kam_sec_lay.addWidget(btn_kamera_tara)
        kam_sec_lay.addWidget(self.btn_kamera_ac)
        vl.addLayout(kam_sec_lay)

        self.video_label = QLabel("  📷  Kamera Bekleniyor — cihazı seçip 'Kamerayı Aç' deyin")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.video_label.setStyleSheet("background:transparent; color:#475569; font-size:12px;")
        self.video_label.setMinimumHeight(110)
        vl.addWidget(self.video_label)

        self.btn_kayit = QPushButton("  ⏺  VİDEO KAYIT BAŞLAT")
        self.btn_kayit.setStyleSheet("background:#7f1d1d;color:white;font-weight:bold;border-radius:4px;padding:4px;border:none;")
        self.btn_kayit.clicked.connect(self._video_kayit_toggle)
        vl.addWidget(self.btn_kayit)
        lay.addWidget(vg, stretch=0)

        gg = QGroupBox("  🔄  2D Eksen Duruş Bilgisi")
        gl = QVBoxLayout(gg)
        gl.setContentsMargins(4, 4, 4, 4)
        self.gyro = GyroWidget()
        self.gyro.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        gl.addWidget(self.gyro)
        lay.addWidget(gg, stretch=10)

        return lay

    def _orta_sutun(self) -> QVBoxLayout:
        lay = QVBoxLayout()
        lay.setSpacing(4)

        pg.setConfigOption('background', '#070012')
        pg.setConfigOption('foreground', '#94a3b8')
        lbl_style = {'color': '#94a3b8', 'font-size': '11px', 'font-weight': 'bold'}

        self.g_alt = pg.PlotWidget(title="Yükseklik Grafiği")
        self.g_alt.setLabel('left', 'Yükseklik [m]', **lbl_style)
        self.g_alt.setLabel('bottom', 'Zaman [s]', **lbl_style)
        self.g_alt.showGrid(x=True, y=True, alpha=0.2)
        self.c_alt = self.g_alt.plot(pen=pg.mkPen('#4ade80', width=2))

        self.g_hiz = pg.PlotWidget(title="İniş Hızı Grafiği")
        self.g_hiz.setLabel('left', 'İniş Hızı [m/s]', **lbl_style)
        self.g_hiz.setLabel('bottom', 'Zaman [s]', **lbl_style)
        self.g_hiz.showGrid(x=True, y=True, alpha=0.2)
        self.c_hiz = self.g_hiz.plot(pen=pg.mkPen('#fb923c', width=2))

        self.g_basinc = pg.PlotWidget(title="Basınç Grafiği")
        self.g_basinc.setLabel('left', 'Basınç [Pa]', **lbl_style)
        self.g_basinc.setLabel('bottom', 'Zaman [s]', **lbl_style)
        self.g_basinc.showGrid(x=True, y=True, alpha=0.2)
        self.c_basinc = self.g_basinc.plot(pen=pg.mkPen('#60a5fa', width=2))

        self.g_sicaklik = pg.PlotWidget(title="Sıcaklık Grafiği")
        self.g_sicaklik.setLabel('left', 'Sıcaklık [°C]', **lbl_style)
        self.g_sicaklik.setLabel('bottom', 'Zaman [s]', **lbl_style)
        self.g_sicaklik.showGrid(x=True, y=True, alpha=0.2)
        self.c_sicaklik = self.g_sicaklik.plot(pen=pg.mkPen('#f43f5e', width=2))

        self.g_pil = pg.PlotWidget(title="Pil Gerilimi Grafiği")
        self.g_pil.setLabel('left', 'Gerilim [V]', **lbl_style)
        self.g_pil.setLabel('bottom', 'Zaman [s]', **lbl_style)
        self.g_pil.showGrid(x=True, y=True, alpha=0.2)
        self.c_pil = self.g_pil.plot(pen=pg.mkPen('#a3e635', width=2))

        self.g_eksen = pg.PlotWidget(title="Eksen Verileri")
        self.g_eksen.setLabel('left', 'Açı [Derece]', **lbl_style)
        self.g_eksen.setLabel('bottom', 'Zaman [s]', **lbl_style)
        self.g_eksen.showGrid(x=True, y=True, alpha=0.2)

        legend_eksen = self.g_eksen.addLegend()
        legend_eksen.anchor((0, 0), (0, 0))
        legend_eksen.setBrush(pg.mkBrush(color=(7, 0, 18, 200)))
        legend_eksen.setPen(pg.mkPen(None))

        self.c_pitch = self.g_eksen.plot(pen=pg.mkPen('#f472b6', width=2), name="Pitch")
        self.c_roll  = self.g_eksen.plot(pen=pg.mkPen('#22d3ee', width=2), name="Roll")
        self.c_yaw   = self.g_eksen.plot(pen=pg.mkPen('#facc15', width=2), name="Yaw")

        for g in [self.g_alt, self.g_hiz, self.g_basinc, self.g_sicaklik, self.g_pil]:
            g.setMinimumHeight(56)
            lay.addWidget(g)

        self.g_eksen.setMinimumHeight(120)
        lay.addWidget(self.g_eksen)

        return lay

    def _sag_sutun(self) -> QVBoxLayout:
        lay = QVBoxLayout()
        lay.setSpacing(3)
        lay.addWidget(self._sensor_panel_yap())
        lay.addWidget(self._gps_durum_panel_yap())
        lay.addWidget(self._aras_panel_yap())
        lay.addWidget(self._bonus_panel_yap())
        lay.addWidget(self._terminal_yap(), stretch=1)
        lay.addWidget(self._komut_panel_yap())
        return lay

    def _sensor_panel_yap(self) -> QGroupBox:
        g = QGroupBox("  📊  Anlık Telemetri Değerleri")
        lay = QGridLayout(g)
        lay.setVerticalSpacing(2)
        lay.setHorizontalSpacing(15)
        lay.setContentsMargins(10, 6, 10, 6)

        self.val_lbls = {}
        items = [
            ("Paket No",      "paket_no",     "-",   0, 0),
            ("Saat",          "saat",         "-",   1, 0),
            ("Yükseklik",     "yukseklik",    "m",   2, 0),
            ("İniş Hızı",     "inis_hizi",    "m/s", 3, 0),
            ("Sıcaklık",      "sicaklik",     "°C",  4, 0),
            ("Basınç",        "basinc",       "Pa",  5, 0),
            ("Pil Gerilimi",  "pil_gerilimi", "V",   6, 0),
            ("Uydu Statüsü",  "uydu_status",  "-",   7, 0),
            ("GPS Latitude",  "gps_lat",      "°",   0, 4),
            ("GPS Longitude", "gps_lon",      "°",   1, 4),
            ("GPS Altitude",  "gps_alt",      "m",   2, 4),
            ("Pitch",         "pitch",        "°",   3, 4),
            ("Roll",          "roll",         "°",   4, 4),
            ("Yaw",           "yaw",          "°",   5, 4),
            ("Hata Kodu",     "hata_kodu",    "-",   6, 4),
            ("S2D Şifresi",   "rhrhrh",       "-",   7, 4),
        ]

        for ad, key, birim, satir, sutun in items:
            lbl_ad = QLabel(f"{ad}:")
            lbl_ad.setStyleSheet("color:#94a3b8;font-size:10px;")

            lbl_val = QLabel("—")
            lbl_val.setStyleSheet("color:#f1f5f9;font-family:Consolas;font-weight:bold;font-size:11px;")
            lbl_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lbl_val.setMinimumWidth(65)

            lbl_birim = QLabel(birim)
            lbl_birim.setStyleSheet("color:#64748b;font-size:9px;")

            lay.addWidget(lbl_ad,    satir, sutun)
            lay.addWidget(lbl_val,   satir, sutun + 1)
            lay.addWidget(lbl_birim, satir, sutun + 2)
            self.val_lbls[key] = lbl_val

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color:#3d1f6e;")
        lay.addWidget(sep, 0, 3, 8, 1)

        lay.setColumnStretch(1, 1)
        lay.setColumnStretch(3, 1)
        lay.setColumnStretch(5, 1)
        return g

    def _gps_durum_panel_yap(self) -> QGroupBox:
        g = QGroupBox("  📍  GPS Konumu & Uydu Durumu")
        lay = QVBoxLayout(g)
        lay.setSpacing(3)
        lay.setContentsMargins(6, 5, 6, 5)

        self.lbl_gps_konum = QLabel("Konum: —")
        self.lbl_gps_konum.setStyleSheet("color:#38bdf8;font-family:Consolas;font-size:10px;background:transparent;")
        self.lbl_gps_konum.setWordWrap(True)

        self.lbl_inis_yeri = QLabel("İniş Yeri: Henüz inmedi")
        self.lbl_inis_yeri.setStyleSheet("color:#4ade80;font-family:Consolas;font-size:10px;background:transparent;")

        self.lbl_uydu_durum = QLabel("Uydu Durumu: —")
        self.lbl_uydu_durum.setStyleSheet("color:#fbbf24;font-family:Consolas;font-size:11px;font-weight:bold;background:transparent;")

        for w in [self.lbl_gps_konum, self.lbl_inis_yeri, self.lbl_uydu_durum]:
            lay.addWidget(w)
        return g

    def _aras_panel_yap(self) -> QGroupBox:
        g = QGroupBox("  ⚠  ARAS — Arayüz Alarm Sistemi")
        g.setStyleSheet(
            "QGroupBox{color:#fbbf24;font-weight:bold;"
            "border:1px solid #78350f;border-radius:5px;"
            "margin-top:8px;padding-top:5px;}"
            "QGroupBox::title{subcontrol-origin:margin;left:8px;}")
        lay = QVBoxLayout(g)
        lay.setSpacing(4)
        lay.setContentsMargins(6, 5, 6, 5)

        alarm_lay = QHBoxLayout()
        alarm_lay.setSpacing(2)
        self.alarm_hiz  = AlarmKutu("HIZ\n(8-10 m/s)")
        self.alarm_gps  = AlarmKutu("GPS\nKONUM")
        self.alarm_ayr  = AlarmKutu("AYRILMA")
        self.alarm_para = AlarmKutu("ACİL\nPARAŞÜT")

        for a in [self.alarm_hiz, self.alarm_gps, self.alarm_ayr, self.alarm_para]:
            alarm_lay.addWidget(a)
        lay.addLayout(alarm_lay)

        self.lbl_hata_kodu = QLabel("HATA KODU:  < 0 0 0 0 >")
        self.lbl_hata_kodu.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_hata_kodu.setStyleSheet(
            "color:#22c55e;font-family:Consolas;font-size:12px;"
            "font-weight:bold;background:transparent;letter-spacing:2px;")
        lay.addWidget(self.lbl_hata_kodu)

        return g

    def _bonus_panel_yap(self) -> QGroupBox:
        """
        BONUS GÖREVLERİ paneli — hakemin kolayca görebilmesi için
        ARAS panelinin hemen altına, vurgulu kenarlıkla yerleştirildi.

        • BONUS-1 (Konum Koruma): Şartname Md.36'ya göre TAMAMEN
          OTONOMDUR — yer istasyonu komut GÖNDERMEZ. Burada sadece
          200 m AGL / ~0 dikey hız koşulunun telemetriden İZLENDİĞİ
          bir gösterge vardır (komut kutusu YOK — gerekmiyor).
        • BONUS-2 (S2D-IoT Telekomut): Şartname Md.2.3/37'ye göre yer
          istasyonundan uyduya 6 haneli [0-2]R[0-2]G[0-2]B komutu
          GÖNDERİLİR. Bu yüzden burada gerçek bir komut giriş kutusu
          ve gönder butonu vardır.
        """
        g = QGroupBox("  🎯  BONUS GÖREVLERİ")
        g.setStyleSheet(
            "QGroupBox{color:#c084fc;font-weight:bold;"
            "border:2px solid #7e22ce;border-radius:6px;"
            "margin-top:8px;padding-top:5px;}"
            "QGroupBox::title{subcontrol-origin:margin;left:8px;}")
        lay = QVBoxLayout(g)
        lay.setSpacing(4)
        lay.setContentsMargins(8, 5, 8, 5)

        # ── BONUS-1: Konum Koruma (OTONOM — sadece İZLEME) ────────
        b1_baslik = QLabel("BONUS-1 — Konum Koruma (Station Keeping)")
        b1_baslik.setStyleSheet("color:#93c5fd;font-size:10px;font-weight:bold;background:transparent;")
        lay.addWidget(b1_baslik)

        self.lbl_bonus1_durum = QLabel("BONUS-1 Konum Koruma: Bekleniyor")
        self.lbl_bonus1_durum.setStyleSheet(
            "color:#94a3b8;font-family:Consolas;font-size:10px;background:transparent;font-weight:bold;")
        lay.addWidget(self.lbl_bonus1_durum)

        b1_not = QLabel("(Otonom — komut gerekmez, 10 sn sabitlenme otomatik doğrulanır)")
        b1_not.setStyleSheet("color:#64748b;font-size:8px;background:transparent;")
        b1_not.setWordWrap(True)
        lay.addWidget(b1_not)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#4c1d95;")
        lay.addWidget(sep)

        # ── BONUS-2: S2D-IoT Telekomut (KOMUT GÖNDERİLİR) ──────────
        b2_baslik = QLabel("BONUS-2 — S2D-IoT Telekomut Gönder")
        b2_baslik.setStyleSheet("color:#93c5fd;font-size:10px;font-weight:bold;background:transparent;")
        lay.addWidget(b2_baslik)

        self.txt_s2d = QLineEdit()
        self.txt_s2d.setPlaceholderText("örn: 2R0G1B")
        self.txt_s2d.setMaxLength(6)
        self.txt_s2d.setToolTip("Format: [0-2]R[0-2]G[0-2]B  (örn: 2R0G1B)\n0=OPEN 1=CLOSE 2=FLASHING")
        self.txt_s2d.setMinimumHeight(30)
        self.txt_s2d.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.txt_s2d.setStyleSheet(
            "font-family:Consolas;font-size:13px;font-weight:bold;"
            "background:#1a0b2e;color:#facc15;border:1px solid #7e22ce;"
            "border-radius:4px;padding:5px;")
        lay.addWidget(self.txt_s2d)

        self.btn_s2d = QPushButton("  📡  BONUS-2 KOMUTUNU GÖNDER")
        self.btn_s2d.setMinimumHeight(34)
        self.btn_s2d.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_s2d.setStyleSheet(
            "background:#7e22ce;color:white;font-weight:bold;font-size:12px;"
            "border-radius:4px;padding:6px 10px;border:none;")
        self.btn_s2d.clicked.connect(self._komut_s2d)
        lay.addWidget(self.btn_s2d)

        self.lbl_s2d_son = QLabel("Son gönderilen BONUS-2 kodu: —")
        self.lbl_s2d_son.setStyleSheet("color:#c084fc;font-family:Consolas;font-size:10px;font-weight:bold;background:transparent;")
        lay.addWidget(self.lbl_s2d_son)

        return g

    def _terminal_yap(self) -> QGroupBox:
        g = QGroupBox("  📋  Telemetri Akış Satırı  (Son Paketler)")
        lay = QVBoxLayout(g)
        lay.setContentsMargins(4, 4, 4, 4)
        self.terminal = QTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setMinimumHeight(90)
        lay.addWidget(self.terminal)
        return g


    def _komut_panel_yap(self) -> QGroupBox:
        g = QGroupBox("  🎮  Komut Merkezi")
        lay = QVBoxLayout(g)
        lay.setSpacing(4)
        lay.setContentsMargins(6, 4, 6, 4)

        # ── Uçuş öncesi kalibrasyon: Yükseklik Sıfırlama (Md. 4.4/4) ──
        r0 = QHBoxLayout()
        self.btn_zero = QPushButton("  📏  Yükseklik Sıfırla (0 m)")
        self.btn_zero.setStyleSheet("background:#1e3a8a;color:white;font-weight:bold;border-radius:4px;padding:6px;border:none;")
        self.btn_zero.clicked.connect(self._komut_yukseklik_sifirla)
        r0.addWidget(self.btn_zero)
        lay.addLayout(r0)

        r1 = QHBoxLayout()
        self.btn_ayr = QPushButton("  ✂  Manuel Ayrılma")
        self.btn_ayr.setStyleSheet("background:#92400e;color:white;font-weight:bold;border-radius:4px;padding:6px;border:none;")
        self.btn_ayr.clicked.connect(self._komut_ayrilma)

        self.btn_para = QPushButton("  🪂  Acil Paraşüt Aç")
        self.btn_para.setStyleSheet("background:#991b1b;color:white;font-weight:bold;border-radius:4px;padding:6px;border:none;")
        self.btn_para.clicked.connect(self._komut_parasut)

        r1.addWidget(self.btn_ayr)
        r1.addWidget(self.btn_para)
        lay.addLayout(r1)

        return g

    # ───────────────────────────────────────────────────────────────
    #  BAĞLANTI DURUMU MANTIĞI (VERİ AKIŞ KONTROLÜ)
    # ───────────────────────────────────────────────────────────────
    def _baglanti_durumu_guncelle(self):
        if not self.bagli and not self.mock_aktif:
            self.lbl_baglanti.setText(" 🔴  BAĞLI DEĞİL")
            self.lbl_baglanti.setStyleSheet("color:#ef4444;font-weight:bold;background:transparent;border:none;")
            return

        gecen_sure = time.time() - self.son_veri_zamani
        if gecen_sure > 2.0:
            self.lbl_baglanti.setText(" 🟡  VERİ YOK")
            self.lbl_baglanti.setStyleSheet("color:#facc15;font-weight:bold;background:transparent;border:none;")
        elif self.mock_aktif and not self.bagli:
            self.lbl_baglanti.setText(" 🟢  BAĞLI (SİMÜLASYON)")
            self.lbl_baglanti.setStyleSheet("color:#22c55e;font-weight:bold;background:transparent;border:none;")
        else:
            self.lbl_baglanti.setText(" 🟢  BAĞLI")
            self.lbl_baglanti.setStyleSheet("color:#22c55e;font-weight:bold;background:transparent;border:none;")

    # ───────────────────────────────────────────────────────────────
    #  VERİ İŞLEME
    #  Hata kodu artık TEK doğruluk kaynağından okunuyor: paketin
    #  kendisinden (d["hata_kodu"]). Ground station burada YENİDEN
    #  HESAPLAMIYOR — sadece güvenli biçimde ayrıştırıp gösteriyor.
    # ───────────────────────────────────────────────────────────────
    def _veri_isle(self, d: dict):
        self.son_veri_zamani = time.time()

        if self.zaman_referans is None:
            self.zaman_referans = time.time()

        t_gecen = time.time() - self.zaman_referans

        if d["uydu_status"] >= 3:
            self.ayrildi = True

        # ── Video: Yükselmeye (statü 1) geçişte otomatik kayıt başlat ──
        if (self._onceki_uydu_status != 1 and d["uydu_status"] == 1
                and not self.kayit_aktif and CV2_OK
                and self.kamera is not None and self.kamera.isOpened()):
            self._video_kayit_toggle()
        self._onceki_uydu_status = d["uydu_status"]

        # ── Hata kodunu GÜVENLİ şekilde ayrıştır (uzunluk/karakter
        #    doğrulaması — bozuk seri veri programı çökertmesin) ────
        kod = re.sub(r"[^01]", "0", str(d.get("hata_kodu", "0000")))
        kod = (kod + "0000")[:4]
        hiz_err, gps_err, ayr_err, para_err = (int(c) for c in kod)
        d["hata_kodu"] = kod

        self._aras_guncelle(hiz_err, gps_err, ayr_err, para_err, kod)

        # ── BONUS-1: Md.36'nın "200 m'de 10 sn KESİNTİSİZ sabit kalma"
        #    koşulunu otomatik doğrular. Bant içinde kalınan süre
        #    zamanla (time.time()) ölçülür; bant terk edilirse sayaç
        #    sıfırlanır. 10 sn dolunca BAŞARILI kalıcı olarak işaretlenir
        #    (uçuşun geri kalanında bu durum asla geri alınmaz).
        self._bonus1_guncelle(d)

        if kod != "0000" and kod != self.onceki_hata_kodu:
            if WINSOUND_OK:
                winsound.Beep(1000, 600)
            else:
                QApplication.beep()
        self.onceki_hata_kodu = kod

        self.lbl_paket_no.setText(f"PKT: {d['paket_no']}")
        saat_str = d["saat"]
        self.lbl_saat_hdr.setText(saat_str[-8:] if len(saat_str) >= 8 else saat_str)

        durum_txt, durum_renk = UYDU_DURUM.get(d["uydu_status"], ("Bilinmiyor", "#fff"))
        self.lbl_durum.setText(f"DURUM: {d['uydu_status']} — {durum_txt}")
        self.lbl_durum.setStyleSheet(f"color:{durum_renk};font-family:Consolas;background:transparent;border:none;")

        fmt_map = {
            "paket_no":     str(d['paket_no']),
            "saat":         saat_str[-8:] if len(saat_str) >= 8 else saat_str,
            "uydu_status":  str(d['uydu_status']),
            "hata_kodu":    kod,
            "rhrhrh":       d.get('rhrhrh', '000000'),
            "yaw":          f"{d['yaw']:.1f}",
            "yukseklik":    f"{d['yukseklik']:.1f}",
            "inis_hizi":    f"{d['inis_hizi']:.2f}",
            "sicaklik":     f"{d['sicaklik']:.1f}",
            "basinc":       f"{d['basinc']:.0f}",
            "pil_gerilimi": f"{d['pil_gerilimi']:.2f}",
            "gps_lat":      f"{d['gps_lat']:.5f}",
            "gps_lon":      f"{d['gps_lon']:.5f}",
            "gps_alt":      f"{d['gps_alt']:.1f}",
            "pitch":        f"{d['pitch']:.1f}",
            "roll":         f"{d['roll']:.1f}",
        }

        for key, txt in fmt_map.items():
            if key in self.val_lbls:
                self.val_lbls[key].setText(txt)

        self.lbl_gps_konum.setText(f"Konum: {d['gps_lat']:.5f}°N,  {d['gps_lon']:.5f}°E\nGPS Yükseklik: {d['gps_alt']:.1f} m")

        if d["uydu_status"] == 5 and self.son_inis_konum is None:
            self.son_inis_konum = (d["gps_lat"], d["gps_lon"])
            self.lbl_inis_yeri.setText(f"İniş Yeri: {d['gps_lat']:.5f}°N, {d['gps_lon']:.5f}°E")

        self.lbl_uydu_durum.setText(f"Uydu: {d['uydu_status']} — {durum_txt}")

        self.gyro.guncelle(d["pitch"], d["roll"], d["yaw"])

        self.t_eksen.append(t_gecen)
        for k in self.grafik_data:
            self.grafik_data[k].append(d.get(k, 0.0))

        if len(self.t_eksen) > MAX_NOKTA:
            self.t_eksen.pop(0)
            for k in self.grafik_data:
                self.grafik_data[k].pop(0)

        self.c_alt.setData(self.t_eksen, self.grafik_data["yukseklik"])
        self.c_hiz.setData(self.t_eksen, self.grafik_data["inis_hizi"])
        self.c_basinc.setData(self.t_eksen, self.grafik_data["basinc"])
        self.c_sicaklik.setData(self.t_eksen, self.grafik_data["sicaklik"])
        self.c_pil.setData(self.t_eksen, self.grafik_data["pil_gerilimi"])
        self.c_pitch.setData(self.t_eksen, self.grafik_data["pitch"])
        self.c_roll.setData(self.t_eksen, self.grafik_data["roll"])
        self.c_yaw.setData(self.t_eksen, self.grafik_data["yaw"])

        self._csv_kaydet(d)
        if d.get("rhrhrh") and d["rhrhrh"] not in ("000000", "0"):
            self.lbl_s2d_son.setText(f"Son gönderilen BONUS-2 kodu: {d['rhrhrh']}")

    def _aras_guncelle(self, hiz, gps, ayr, para, kod: str):
        if hiz: self.alarm_hiz.set_hata()
        else:   self.alarm_hiz.set_ok()
        if gps: self.alarm_gps.set_hata()
        else:   self.alarm_gps.set_ok()
        if ayr: self.alarm_ayr.set_hata()
        else:   self.alarm_ayr.set_ok()
        if para: self.alarm_para.set_hata()
        else:    self.alarm_para.set_ok()

        renk = "#ef4444" if kod != "0000" else "#22c55e"
        self.lbl_hata_kodu.setText(f"HATA KODU:  < {kod[0]} {kod[1]} {kod[2]} {kod[3]} >")
        self.lbl_hata_kodu.setStyleSheet(f"color:{renk};font-family:Consolas;font-size:12px;font-weight:bold;background:transparent;letter-spacing:2px;")

    def _bonus1_guncelle(self, d: dict):
        """
        BONUS-1 (Konum Koruma) OTOMATİK doğrulaması.
        Şartname Md.36: "...bulunduğu irtifada 10 saniye boyunca askıda
        kalarak... irtifasını korumalıdır." Burada koşul (200 m AGL,
        ~0 dikey hız) her paket geldiğinde kontrol edilir; koşul
        KESİNTİSİZ 10 saniye sağlanırsa görev BAŞARILI sayılır ve bu
        durum uçuşun geri kalanında SABİT kalır (grafiği/telemetriyi
        elle takip etmeye gerek kalmaz).
        """
        if self.bonus1_basarili:
            self.lbl_bonus1_durum.setText("BONUS-1 Konum Koruma: ✓ BAŞARILI (10+ sn sabitlendi)")
            self.lbl_bonus1_durum.setStyleSheet(
                "color:#4ade80;font-family:Consolas;font-size:10px;background:transparent;font-weight:bold;")
            return

        if not self.ayrildi:
            self.bonus1_hover_baslangic = None
            self.lbl_bonus1_durum.setText("BONUS-1 Konum Koruma: Bekleniyor (ayrılma henüz yok)")
            renk = "#94a3b8"
        else:
            yukseklik  = d.get("yukseklik", -1)
            hiz_mutlak = abs(d.get("inis_hizi", 99))
            banda_girdi = (190 <= yukseklik <= 210) and (hiz_mutlak <= 1.5)

            if banda_girdi:
                if self.bonus1_hover_baslangic is None:
                    self.bonus1_hover_baslangic = time.time()
                sure = time.time() - self.bonus1_hover_baslangic
                if sure >= 10.0:
                    self.bonus1_basarili = True
                    self.lbl_bonus1_durum.setText("BONUS-1 Konum Koruma: ✓ BAŞARILI (10+ sn sabitlendi)")
                    renk = "#4ade80"
                else:
                    self.lbl_bonus1_durum.setText(f"BONUS-1 Konum Koruma: İzleniyor... {sure:.1f} / 10 sn")
                    renk = "#facc15"
            else:
                self.bonus1_hover_baslangic = None
                self.lbl_bonus1_durum.setText("BONUS-1 Konum Koruma: Koşul sağlanmadı (200 m / ~0 m/s bekleniyor)")
                renk = "#94a3b8"

        self.lbl_bonus1_durum.setStyleSheet(
            f"color:{renk};font-family:Consolas;font-size:10px;background:transparent;font-weight:bold;")

    def _ham_goster(self, line: str):
        self.terminal.append(line)
        doc = self.terminal.document()
        while doc.blockCount() > 25:
            cur = self.terminal.textCursor()
            cur.movePosition(cur.MoveOperation.Start)
            cur.select(cur.SelectionType.LineUnderCursor)
            cur.removeSelectedText()
            cur.deleteChar()

    def _baglanti_hatasi(self, msg: str):
        # v1.4: kopukluk sürdüğü sürece her 2 sn'lik yeniden deneme
        # denemesinde tekrar tekrar hata basılıp terminal spam olmasın
        # diye SADECE kesintinin başında bir kez gösteriliyor.
        if not self._baglanti_hata_gosterildi:
            self.terminal.append(
                f"<font color='#ef4444'>● HATA: {msg[:60]} — otomatik yeniden "
                f"bağlanma deneniyor...</font>")
            self._baglanti_hata_gosterildi = True

    def _baglanti_kuruldu(self):
        # v1.4: hem ilk bağlantıda hem otomatik yeniden bağlanma
        # başarılı olduğunda tetiklenir.
        if self._baglanti_hata_gosterildi:
            self.terminal.append("<font color='#4ade80'>✓ Bağlantı yeniden kuruldu.</font>")
            self._baglanti_hata_gosterildi = False
        self.son_veri_zamani = time.time()

    def _portlari_yenile(self):
        self.combo_port.clear()
        if SERIAL_OK:
            portlar = [p.device for p in serial.tools.list_ports.comports()]
        else:
            portlar = []
        self.combo_port.addItems(portlar if portlar else ["Port Yok"])

    # ───────────────────────────────────────────────────────────────
    #  BAĞLANTI — Mock ve gerçek seri artık AYNI ANDA çalışamaz
    # ───────────────────────────────────────────────────────────────
    def _baglan_kes(self):
        if self.bagli:
            if self.serial_okuyucu:
                self.serial_okuyucu.dur()
                self.serial_okuyucu = None
            self.bagli = False
            self.zaman_referans = None
            self.btn_baglan.setText("  🔌  BAĞLAN")
            self.btn_baglan.setStyleSheet("background:#0369a1;color:white;font-weight:bold;border-radius:4px;padding:4px 12px;border:none;")
        else:
            port = self.combo_port.currentText()
            if not SERIAL_OK or port in ("Port Yok", ""):
                self.terminal.append("<font color='#ef4444'>Seri port bulunamadı (Simülasyon modunu kullanın)</font>")
                return

            if self.mock_aktif:
                self.mock_timer.stop()
                self.mock_aktif = False
                self.btn_mock.setText("  📡  SİMÜLASYON: KAPALI")
                self.btn_mock.setStyleSheet("background:#7f1d1d;color:white;font-weight:bold;border-radius:4px;padding:4px 10px;border:none;")
                self.terminal.append("<font color='#facc15'>  ⚠  Gerçek bağlantı kurulacağı için simülasyon otomatik kapatıldı.</font>")

            self._baglanti_hata_gosterildi = False
            self.serial_okuyucu = SerialOkuyucu(port, BAUD_RATE, self.kopru)
            self.serial_okuyucu.start()
            self.bagli = True
            self.zaman_referans = time.time()
            self.son_veri_zamani = time.time()

            self.btn_baglan.setText("  🔌  KES")
            self.btn_baglan.setStyleSheet("background:#dc2626;color:white;font-weight:bold;border-radius:4px;padding:4px 12px;border:none;")

    def _mock_toggle(self):
        if not self.mock_aktif and self.bagli:
            self.terminal.append("<font color='#facc15'>  ⚠  Gerçek seri bağlantı açıkken simülasyon başlatılamaz. Önce bağlantıyı kesin.</font>")
            return

        self.mock_aktif = not self.mock_aktif
        if self.mock_aktif:
            # Yeni bir test uçuşu — durum sıfırlanır, grafikler temizlenir.
            self.paket_sayac         = 0
            self.ayrildi             = False
            self.parasut_aktif       = False
            self.son_inis_konum      = None
            self.onceki_hata_kodu    = "0000"
            self._onceki_uydu_status = None
            self.bonus1_basarili         = False
            self.bonus1_hover_baslangic  = None
            self.t_eksen.clear()
            for k in self.grafik_data:
                self.grafik_data[k].clear()
            self.zaman_referans  = time.time()
            self.son_veri_zamani = time.time()
            self.mock_timer.start(1000)
            self.btn_mock.setText("  📡  SİMÜLASYON: AÇIK")
            self.btn_mock.setStyleSheet("background:#166534;color:white;font-weight:bold;border-radius:4px;padding:4px 10px;border:none;")
        else:
            self.mock_timer.stop()
            self.btn_mock.setText("  📡  SİMÜLASYON: KAPALI")
            self.btn_mock.setStyleSheet("background:#7f1d1d;color:white;font-weight:bold;border-radius:4px;padding:4px 10px;border:none;")

    def _komut_gonder(self, komut: str, renk: str = "#fbbf24"):
        """komut, çağıran taraftan '\\n' ile biten protokole uygun tam
        satır olarak gelir (örn. 'CMD,SEP\\n'). Terminalde gösterirken
        satır sonu görünmesin diye .strip() ile kesilir."""
        ts = datetime.now().strftime("%H:%M:%S")
        self.terminal.append(f"<font color='{renk}'>[{ts}]  ▶▶  {komut.strip()}</font>")
        if self.serial_okuyucu:
            self.serial_okuyucu.gonder(komut)

    def _komut_yukseklik_sifirla(self):
        self._komut_gonder("CMD,ZERO\n", "#38bdf8")
        self.terminal.append(
            "<font color='#38bdf8'>  → Yükseklik referansı 0 m olarak ayarlandı "
            "(uçuş öncesi kalibrasyon — Uçuş Günü Planı Md.4.4/4)</font>")

    def _komut_ayrilma(self):
        # NOT: Bu sadece KOMUTU gönderir. Gerçek ayrılma onayı, ARAS'ın
        # "AYRILMA" kutusunun yeşile dönmesiyle (yani telemetriden gelen
        # uydu statüsü >= 3 / hata kodu bitiyle) doğrulanmalıdır. Buton
        # tıklaması, gerçekleşmemiş bir ayrılmayı asla yeşil göstermez.
        self._komut_gonder("CMD,SEP\n", "#fb923c")
        self.terminal.append(
            "<font color='#fb923c'>  → Ayrılma komutu gönderildi — onay için ARAS "
            "AYRILMA kutusunun yeşile dönmesini bekleyin</font>")

    def _komut_parasut(self):
        # NOT: parasut_aktif bayrağı SADECE mock (simülasyon) modunda
        # ARAS hata koduna yansıtılır. Gerçek uçuşta bu bit doğrudan
        # uydudan gelen telemetriden okunur, buton tıklamasından değil.
        self._komut_gonder("CMD,PARA\n", "#ef4444")
        self.parasut_aktif = True
        self.terminal.append(
            "<font color='#ef4444'>  → ACİL PARAŞÜT AÇMA komutu gönderildi — onay için "
            "ARAS ACİL PARAŞÜT bitini telemetriden kontrol edin</font>")

    def _komut_s2d(self):
        if not self.ayrildi:
            self.terminal.append("<font color='#ef4444'>  ✗  HATA: Taşıyıcıdan ayrılma gerçekleşmeden S2D komutu gönderilemez!</font>")
            return
        kod = self.txt_s2d.text().upper().strip()
        # Şartname sabit yapı: [0-2]R[0-2]G[0-2]B — rakamlar sadece 0/1/2,
        # harfler sabit R/G/B (herhangi bir harf DEĞİL).
        if re.match(r"^[0-2]R[0-2]G[0-2]B$", kod):
            komut = f"CMD,S2D,{kod}\n"
            self._komut_gonder(komut, "#a78bfa")
            self.lbl_s2d_son.setText(f"Son gönderilen BONUS-2 kodu: {kod}")
            self.terminal.append(f"<font color='#a78bfa'>  → S2D şifresi: {kod}</font>")
        else:
            self.terminal.append("<font color='#ef4444'>  ✗  HATA: Şifre [0-2]R[0-2]G[0-2]B formatında olmalıdır! (Örn: 2R0G1B)</font>")

    # ───────────────────────────────────────────────────────────────
    #  MOCK VERİ ÜRETECİ
    #  Hata kodu artık burada (uydunun firmware'i gibi) hesaplanıp
    #  pakete gömülüyor; hem ham satır hem panel hem CSV AYNI değeri
    #  gösteriyor.
    # ───────────────────────────────────────────────────────────────
    def _mock_veri_uret(self):
        if not self.mock_aktif:
            return
        self.paket_sayac += 1
        p = self.paket_sayac

        dongu_p = p % 150

        if dongu_p < 10:
            uydu_status = 0
            yukseklik = random.uniform(0, 1)
            hiz = random.uniform(-0.1, 0.1)
        elif dongu_p < 40:
            uydu_status = 1
            yukseklik = (dongu_p - 10) * 23.0 + random.uniform(-1, 1)
            hiz = -23.0 + random.uniform(-1, 1)
        elif dongu_p < 50:
            uydu_status = 2
            yukseklik = 690.0 - (dongu_p - 40) * 13.0 + random.uniform(-1, 1)
            hiz = -13.0 + random.uniform(-0.5, 0.5)
        elif dongu_p < 110:
            uydu_status = 4
            yukseklik = max(0.0, 540.0 - (dongu_p - 50) * 9.0 + random.uniform(-0.5, 0.5))
            hiz = -9.0 + random.uniform(-0.5, 0.5)
        else:
            uydu_status = 5
            yukseklik = random.uniform(0, 1)
            hiz = random.uniform(-0.1, 0.1)

        sicaklik = 25.0 - (yukseklik / 100.0) * 0.65 + random.uniform(-0.1, 0.1)
        basinc   = 101325.0 * ((1 - 2.25577e-5 * yukseklik) ** 5.25588) + random.uniform(-5, 5)
        pil      = max(6.0, 8.4 - dongu_p * 0.015) + random.uniform(-0.02, 0.02)

        if uydu_status in (1, 2, 4):
            pitch = 15.0 * math.sin(dongu_p * 0.3) + random.uniform(-2, 2)
            roll  = 15.0 * math.cos(dongu_p * 0.3) + random.uniform(-2, 2)
            yaw   = (dongu_p * 8) % 360
        else:
            pitch = random.uniform(-1, 1)
            roll  = random.uniform(-1, 1)
            yaw   = 0.0

        gps_lat = 39.9255 + (dongu_p * 0.00002)
        gps_lon = 32.8367 + (dongu_p * 0.00002)

        d = {
            "paket_no":     p,
            "uydu_status":  uydu_status,
            "hata_kodu":    "0000",   # aşağıda gerçek değerle güncellenecek
            "saat":         datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "basinc":       basinc,
            "yukseklik":    yukseklik,
            "inis_hizi":    hiz,
            "sicaklik":     sicaklik,
            "pil_gerilimi": pil,
            "gps_lat":      gps_lat,
            "gps_lon":      gps_lon,
            "gps_alt":      yukseklik,
            "pitch":        pitch,
            "roll":         roll,
            "yaw":          yaw,
            "rhrhrh":       "000000",
            "takim_no":     self.takim_no,
        }

        # Uydunun (mock) uçuş bilgisayarı gibi hata kodunu HESAPLA ve
        # doğrudan pakete göm — ham satır ve işlenmiş veri artık
        # birbirini tutuyor.
        ayrildi_mock = uydu_status >= 3
        d["hata_kodu"] = _hesapla_hata_kodu(d, uydu_status, ayrildi_mock, self.parasut_aktif)

        ham = (f"{d['paket_no']},{d['uydu_status']},{d['hata_kodu']},"
               f"{d['saat']},{d['basinc']:.1f},{d['yukseklik']:.1f},"
               f"{d['inis_hizi']:.2f},{d['sicaklik']:.1f},"
               f"{d['pil_gerilimi']:.2f},{d['gps_lat']:.6f},"
               f"{d['gps_lon']:.6f},{d['gps_alt']:.1f},"
               f"{d['pitch']:.2f},{d['roll']:.2f},{d['yaw']:.2f},"
               f"{d['rhrhrh']},{d['takim_no']}")

        self._ham_goster(ham)
        self._veri_isle(d)

    # ───────────────────────────────────────────────────────────────
    #  KAMERA SEÇİMİ
    #  v1.3: Kamera artık başlangıçta otomatik açılmıyor. Yarışma
    #  laptopunda dahili webcam varsa (çoğu dizüstüde vardır), sabit
    #  index 0 EWRF OTG video alıcısı yerine o dahili kamerayı
    #  yakalayabilir — bu da yarışma günü telemetri görüntüsü yerine
    #  boş oda görüntüsü kaydetme riski demektir. Bu yüzden kullanıcı
    #  cihazı tarayıp/deneyip elle seçiyor.
    # ───────────────────────────────────────────────────────────────
    def _kameralari_tara(self):
        """0..KAMERA_MAX_INDEX arası indexleri dener, açılabilenleri
        combo kutusuna 'X (bulundu)' etiketiyle işaretler. Kısa süreli
        bir tarama olduğu için UI birkaç saniye donabilir — bu kabul
        edilebilir çünkü kullanıcı zaten bilinçli olarak tetikliyor."""
        if not CV2_OK:
            self.terminal.append("<font color='#ef4444'>opencv-python kurulu değil — kamera taranamıyor.</font>")
            return
        self.combo_kamera.clear()
        bulunanlar = []
        for i in range(KAMERA_MAX_INDEX + 1):
            test = cv2.VideoCapture(i)
            if test is not None and test.isOpened():
                ret, _ = test.read()
                etiket = f"{i} (bulundu)" if ret else f"{i} (açıldı, görüntü yok)"
                bulunanlar.append(etiket)
                test.release()
            else:
                bulunanlar.append(f"{i} (yok)")
        self.combo_kamera.addItems(bulunanlar)
        self.terminal.append("<font color='#38bdf8'>Kamera taraması tamamlandı — doğru cihazı seçip 'Kamerayı Aç' deyin.</font>")

    def _kamera_sec(self):
        """Combo kutusunda seçili index'i açar. Önceki kamera (varsa)
        önce serbest bırakılır ki iki VideoCapture aynı anda cihazı
        kilitlemesin."""
        if not CV2_OK:
            self.terminal.append("<font color='#ef4444'>opencv-python kurulu değil — video pasif.</font>")
            return

        secim = self.combo_kamera.currentText()
        try:
            index = int(secim.split()[0])
        except (ValueError, IndexError):
            self.terminal.append("<font color='#ef4444'>Geçersiz kamera seçimi.</font>")
            return

        # Önceki okuma thread'ini ve kamerayı düzgün kapat (iki thread
        # aynı anda farklı VideoCapture nesnelerini okumaya çalışmasın).
        if self.video_okuyucu is not None:
            self.video_okuyucu.dur()
            self.video_okuyucu.join(timeout=1.0)
            self.video_okuyucu = None
        if self.kamera is not None:
            self.kamera.release()
            self.kamera = None

        self._kamera_hata_gosterildi = False

        yeni_kamera = cv2.VideoCapture(index)
        if not yeni_kamera.isOpened():
            self.terminal.append(f"<font color='#ef4444'>✗ Kamera {index} açılamadı.</font>")
            self.video_label.setText("  📷  Kamera açılamadı")
            return

        self.kamera = yeni_kamera
        self.kamera_index = index
        self.video_label.setText("  📷  Bağlanıyor...")

        # v1.5: okuma artık ayrı bir thread'de — GUI donmasın.
        self.video_okuyucu = VideoOkuyucu(self.kamera, self.kopru, hedef_fps=30.0)
        self.video_okuyucu.kayit_aktif = self.kayit_aktif
        self.video_okuyucu.video_kayit = self.video_kayit
        self.video_okuyucu.start()

        self.terminal.append(f"<font color='#4ade80'>✓ Kamera {index} açıldı.</font>")

    # ───────────────────────────────────────────────────────────────
    #  VİDEO
    #  v1.5: Okuma (cv2.read) ve kayıt (VideoWriter.write) artık
    #  VideoOkuyucu thread'inde. Buradaki slot'lar SADECE hazır bir
    #  frame'i ekrana basar (hafif işlem) veya hata durumunu gösterir
    #  — ana GUI thread'i asla bloklayıcı bir kamera/disk çağrısı
    #  yapmaz.
    # ───────────────────────────────────────────────────────────────
    def _frame_goster(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(img).scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        self.video_label.setPixmap(pix)

    def _kamera_hatasi_bildir(self):
        self.video_label.setText("  📷  Kamera bulunamadı / erişilemiyor")
        if not self._kamera_hata_gosterildi:
            self.terminal.append(
                "<font color='#ef4444'>✗ Kamera görüntü veremedi (başka bir uygulama "
                "kullanıyor olabilir, kamera izni kapalı olabilir, ya da kamera yok). "
                "Telemetri/CSV kaydı ETKİLENMEDİ, normal devam ediyor.</font>")
            self._kamera_hata_gosterildi = True

    def _video_kayit_toggle(self):
        if not CV2_OK or self.kamera is None or self.video_okuyucu is None:
            self.terminal.append(
                "<font color='#facc15'>Önce bir kamera seçip 'Kamerayı Aç' deyin.</font>")
            return

        if self.kayit_aktif:
            self.kayit_aktif = False
            self.video_okuyucu.kayit_aktif = False   # thread'e bildir
            if self.video_kayit:
                self.video_kayit.release()
            self.video_kayit = None
            self.video_okuyucu.video_kayit = None
            self.btn_kayit.setText("  ⏺  VİDEO KAYIT BAŞLAT")
            self.btn_kayit.setStyleSheet(
                "background:#7f1d1d;color:white;font-weight:bold;"
                "border-radius:4px;padding:4px;border:none;")
        else:
            dosya = f"TMUY2026_{self.takim_no}_VIDEO.avi"
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            w = int(self.kamera.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(self.kamera.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.video_kayit = cv2.VideoWriter(dosya, fourcc, 30.0, (w, h))
            self.kayit_aktif = True
            # v1.5: gerçek disk yazımı VideoOkuyucu thread'inde olacak,
            # burada sadece nesneyi/bayrağı thread'e devrediyoruz.
            self.video_okuyucu.video_kayit = self.video_kayit
            self.video_okuyucu.kayit_aktif = True

            self.btn_kayit.setText("  ⏹  KAYIT DURDUR")
            self.btn_kayit.setStyleSheet(
                "background:#b91c1c;color:white;font-weight:bold;"
                "border-radius:4px;padding:4px;border:none;")
            self.terminal.append(
                f"<font color='#ef4444'>  📹  Video kaydı başladı → {dosya}</font>")

    def closeEvent(self, event):
        if self.serial_okuyucu:
            self.serial_okuyucu.dur()
        if self.video_okuyucu:
            self.video_okuyucu.dur()
            self.video_okuyucu.join(timeout=1.0)
        if self.kayit_aktif and self.video_kayit:
            self.video_kayit.release()
        if CV2_OK and self.kamera and self.kamera.isOpened():
            self.kamera.release()
        event.accept()

# ═══════════════════════════════════════════════════════════════════
#  GİRİŞ NOKTASI
# ═══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    pencere = YerIstasyonu()
    pencere.showMaximized()   # program her zaman tam ekran açılır
    sys.exit(app.exec())

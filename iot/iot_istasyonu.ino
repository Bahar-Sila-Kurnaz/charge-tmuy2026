/*
 * CHARGE — TÜRKSAT TMUY 2026 SİGMA — IoT İstasyonu (BONUS-2: S2D-IoT)
 * Arduino Nano — LoRa üzerinden gelen "S2D,<kod>" mesajını çözüp
 * Robo90 4 kanal röle kartı üzerinden LED'leri sürer.
 *
 * Donanım:
 *   - LoRa modülü (MRTK-Q868-40 anten + Ebyte E22-900T UART modülü),
 *     SoftwareSerial ile D2(RX) / D3(TX) pinlerine bağlı. Nano'nun
 *     donanımsal Serial'i (D0/D1) USB/debug çıktısı için ayrılıyor.
 *   - Robo90 röle kartı: 3 kanal kullanılıyor (Kırmızı/Yeşil/Mavi).
 *     Çoğu röle kartı AKTİF-LOW çalışır (LOW = röle çeker). Kartınız
 *     farklıysa aşağıdaki RELE_AKTIF_LOW sabitini false yapın.
 *
 * Protokol (bkz. CHARGE_yazilim_tasarim_dokumani.md, Bölüm 1.4):
 *   Uydudan gelen satır: "S2D,<kod>\n"
 *   <kod> formatı: [0-2]R[0-2]G[0-2]B   örnek: "2R0G1B"
 *     0 = OPEN      (LED söner)
 *     1 = CLOSE     (LED sürekli yanar)
 *     2 = FLASHING  (LED ~1.5 sn aralıklı yanıp söner)
 *   Şartname: "Bu durum yeni bir şifre gelinceye kadar devam
 *   ettirilmelidir." — bu yüzden son geçerli kod, yenisi gelene kadar
 *   korunur (EEPROM'a yazılmıyor; Nano resetlenirse durum sıfırlanır,
 *   bu normal kabul edildi çünkü IoT istasyonu sabit/masaüstü bir
 *   düğüm, uçuş bilgisayarı gibi süreklilik zorunluluğu yok).
 *
 * NOT: Arduino IDE'de ilk açtığınızda "sketch dosyası kendi adıyla
 * aynı isimli bir klasörde olmalı" uyarısı gelirse IDE'nin otomatik
 * taşıma teklifini kabul edin (iot_istasyonu/iot_istasyonu.ino).
 *
 * DURUM: Henüz gerçek donanımda (LoRa modülü + Robo90 kart) test
 * edilmedi — Arduino/donanım elinize geçince yükleyip doğrulayın.
 * Bu ortamda Arduino derleyicisi bulunmadığı için sözdizimi elle
 * gözden geçirilerek yazıldı; Arduino IDE kurulunca "Doğrula" (✓)
 * ile derleme kontrolü yapabilirsiniz (yükleme için kart gerekmez).
 */

#include <SoftwareSerial.h>

// ── Pin tanımları ──────────────────────────────────────────────
const uint8_t LORA_RX_PIN = 2;   // Nano RX  <- LoRa modül TX
const uint8_t LORA_TX_PIN = 3;   // Nano TX  -> LoRa modül RX
const uint8_t RELE_KIRMIZI_PIN = 5;
const uint8_t RELE_YESIL_PIN   = 6;
const uint8_t RELE_MAVI_PIN    = 7;

const bool RELE_AKTIF_LOW = true;   // Robo90 kartınız farklıysa değiştirin
const long LORA_BAUD = 9600;         // LoRa modül UART hızı (modül konfigürasyonuyla eşleşmeli)

const unsigned long FLASH_PERIYODU_MS = 1500;  // "1-2 sn aralıklı" (şartname örneği) ortası

SoftwareSerial loraSerial(LORA_RX_PIN, LORA_TX_PIN);

// ── Her renk kanalı için durum ─────────────────────────────────
enum LedModu : uint8_t { LED_KAPALI = 0, LED_SABIT_ACIK = 1, LED_YANIP_SONUYOR = 2 };

struct RoleKanali {
  uint8_t pin;
  LedModu mod;
  bool flashDurumu;
  unsigned long sonDegisimMs;
};

RoleKanali kirmizi = { RELE_KIRMIZI_PIN, LED_KAPALI, false, 0 };
RoleKanali yesil   = { RELE_YESIL_PIN,   LED_KAPALI, false, 0 };
RoleKanali mavi    = { RELE_MAVI_PIN,    LED_KAPALI, false, 0 };

// ── Seri satır tamponu (non-blocking okuma) ────────────────────
String satirTamponu = "";
const uint8_t MAKS_SATIR_UZUNLUGU = 32;  // bozuk/aşırı uzun veriye karşı koruma

// ── İleri bildirimler ───────────────────────────────────────────
void seriVeriOku();
void satiriIsle(const String &satir);
bool kodGecerliMi(const String &kod);
void moduUygula(RoleKanali &kanal, LedModu yeniMod);
void flashDongusunuGuncelle(RoleKanali &kanal);
void releyiAc(const RoleKanali &kanal);
void releyiKapat(const RoleKanali &kanal);

void setup() {
  Serial.begin(9600);          // USB üzerinden debug çıktısı
  loraSerial.begin(LORA_BAUD);

  pinMode(RELE_KIRMIZI_PIN, OUTPUT);
  pinMode(RELE_YESIL_PIN, OUTPUT);
  pinMode(RELE_MAVI_PIN, OUTPUT);
  releyiKapat(kirmizi);
  releyiKapat(yesil);
  releyiKapat(mavi);

  Serial.println(F("CHARGE IoT istasyonu hazir. 'S2D,<kod>' bekleniyor..."));
}

void loop() {
  seriVeriOku();
  flashDongusunuGuncelle(kirmizi);
  flashDongusunuGuncelle(yesil);
  flashDongusunuGuncelle(mavi);
}

// ── LoRa'dan gelen karakterleri satır satır topla ──────────────
void seriVeriOku() {
  while (loraSerial.available()) {
    char c = loraSerial.read();
    if (c == '\n') {
      satirTamponu.trim();
      if (satirTamponu.length() > 0) {
        satiriIsle(satirTamponu);
      }
      satirTamponu = "";
    } else if (c != '\r') {
      satirTamponu += c;
      if (satirTamponu.length() > MAKS_SATIR_UZUNLUGU) {
        satirTamponu = "";  // taşma koruması — bozuk veri birikip kilitlenmesin
      }
    }
  }
}

// ── "S2D,<kod>" satırını doğrula ve uygula ─────────────────────
void satiriIsle(const String &satir) {
  if (!satir.startsWith("S2D,")) {
    return;  // bizi ilgilendirmeyen satır (telemetri/CMD vb.), yok say
  }
  String kod = satir.substring(4);
  kod.trim();

  if (!kodGecerliMi(kod)) {
    Serial.print(F("Gecersiz kod, yok sayildi: "));
    Serial.println(kod);
    return;
  }

  // kod formatı: [0-2] 'R' [0-2] 'G' [0-2] 'B'  ->  index: 0 1 2 3 4 5
  uint8_t rDeger = kod.charAt(0) - '0';
  uint8_t gDeger = kod.charAt(2) - '0';
  uint8_t bDeger = kod.charAt(4) - '0';

  moduUygula(kirmizi, (LedModu)rDeger);
  moduUygula(yesil,   (LedModu)gDeger);
  moduUygula(mavi,    (LedModu)bDeger);

  Serial.print(F("Uygulanan kod: "));
  Serial.println(kod);
}

bool kodGecerliMi(const String &kod) {
  if (kod.length() != 6) return false;
  if (kod.charAt(0) < '0' || kod.charAt(0) > '2') return false;
  if (kod.charAt(1) != 'R') return false;
  if (kod.charAt(2) < '0' || kod.charAt(2) > '2') return false;
  if (kod.charAt(3) != 'G') return false;
  if (kod.charAt(4) < '0' || kod.charAt(4) > '2') return false;
  if (kod.charAt(5) != 'B') return false;
  return true;
}

void moduUygula(RoleKanali &kanal, LedModu yeniMod) {
  kanal.mod = yeniMod;
  kanal.sonDegisimMs = millis();
  kanal.flashDurumu = false;
  if (yeniMod == LED_SABIT_ACIK) {
    releyiAc(kanal);
  } else if (yeniMod == LED_KAPALI) {
    releyiKapat(kanal);
  } else {
    releyiKapat(kanal);  // LED_YANIP_SONUYOR: kapalı başlar, flashDongusunuGuncelle() anahtarlar
  }
}

void flashDongusunuGuncelle(RoleKanali &kanal) {
  if (kanal.mod != LED_YANIP_SONUYOR) return;
  unsigned long simdi = millis();
  if (simdi - kanal.sonDegisimMs >= FLASH_PERIYODU_MS) {
    kanal.flashDurumu = !kanal.flashDurumu;
    kanal.sonDegisimMs = simdi;
    if (kanal.flashDurumu) releyiAc(kanal); else releyiKapat(kanal);
  }
}

void releyiAc(const RoleKanali &kanal) {
  digitalWrite(kanal.pin, RELE_AKTIF_LOW ? LOW : HIGH);
}

void releyiKapat(const RoleKanali &kanal) {
  digitalWrite(kanal.pin, RELE_AKTIF_LOW ? HIGH : LOW);
}

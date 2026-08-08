/*
 * ══════════════════════════════════════════════════════════════════
 * CHARGE — TÜRKSAT TMUY 2026 SİGMA — YER İSTASYONU LoRa KÖPRÜSÜ
 * Takım No: 782777
 * Donanım : Arduino Nano V3.0 (ATmega328P) + E22-900T22D LoRa modülü
 *           (Arkış 868/915 MHz Yagi-Uda Anten Seti içinden)
 * ══════════════════════════════════════════════════════════════════
 *
 * NE İŞE YARAR
 * ------------
 * Bu sketch, Nano'yu dizüstü bilgisayar ile LoRa modülü arasında
 * ŞEFFAF bir köprüye dönüştürür:
 *
 *     yer_istasyonu.py  <--USB-->  Nano  <--UART-->  E22 LoRa  ))) anten
 *
 *   - LoRa'dan gelen her byte olduğu gibi USB'ye yazılır  (telemetri)
 *   - USB'den gelen her byte olduğu gibi LoRa'ya yazılır  (komutlar)
 *
 * Sketch veriyi YORUMLAMAZ, ayrıştırmaz, değiştirmez. Protokolün
 * tamamı (telemetri paketi, CMD komutları) yer_istasyonu.py ve
 * ucus_yazilimi.py arasında konuşulur; bu kart sadece kabloyu uzatır.
 * Bu bilinçli bir tercih: köprüye mantık koymak, hata ayıklaması zor
 * bir ara katman yaratır ve protokol değişince burayı da güncellemek
 * gerekirdi.
 *
 * BAUD RATE
 * ---------
 * Her iki taraf da 9600 8N1. Bu değer tasarım dokümanı Bölüm 1.1'de
 * kesinleştirildi ve tam olarak BU senaryo gerekçe gösterilmişti:
 * yer istasyonu köprüsü SoftwareSerial kullanacağı için 115200 gibi
 * hızlar AVR'de güvenilir değil. E22 modülü de 9600'e konfigüre edildi
 * (Channel 18, transparent mod — bkz. Bölüm 1.6).
 *
 * İki tarafın hızı EŞİT olduğu için tampon taşması riski yok: LoRa'dan
 * ne hızda byte geliyorsa USB'ye o hızda çıkıyor.
 *
 * ══════════════════════════════════════════════════════════════════
 * PIN BAĞLANTISI — DOĞRULANDI (7 Ağustos 2026)
 * ══════════════════════════════════════════════════════════════════
 * Arkış'ın kendi dokümantasyonundan (arkis.com.tr — "Lora Kullanımı
 * ve Konfigürasyonu" sayfası) alındı:
 *
 *   LoRa RXD  <-- Nano D11   (22K/10K gerilim bölücü ile 5V→3.3V)
 *   LoRa TXD  --> Nano D10
 *   LoRa M0   <-- Nano D7
 *   LoRa M1   <-- Nano D6
 *   LoRa VCC  <-- Nano 5V
 *   LoRa GND  <-- Nano GND
 *
 * ⚠ M0/M1'İ SÜRMEK ZORUNLUDUR — EN KRİTİK NOKTA
 * ---------------------------------------------
 * Arkış dokümanı aynen şöyle diyor: "Geliştirme kitinde pinlerin yeri
 * değiştirilemeyeceği için, kodlamada ilave olarak M0 ve M1 pinlerinin
 * Low olduğu belirtilir."
 *
 * Sebebi: D6/D7 varsayılan olarak GİRİŞ (yüksek empedans) modundadır.
 * O haldeyken E22'nin dahili yukarı çekme dirençleri M0 ve M1'i HIGH
 * yapar. M0=1, M1=1 kombinasyonu ise E22'de DERİN UYKU modudur —
 * modül ne alır ne gönderir, tamamen sessizdir.
 *
 * Bu sketch'in ilk sürümünde D6/D7 sürülmüyordu ve tam olarak bu
 * yüzden hiç veri akmadı (7 Ağustos 2026 tezgah testi). Anten, kanal,
 * port, kablolama hepsi doğruydu; modül uyuyordu.
 *
 * M0/M1 tablosu (E22):
 *   M0=0, M1=0  →  Normal mod (yayın/alım)      ← köprü için bu
 *   M0=1, M1=0  →  WOR modu
 *   M0=0, M1=1  →  Konfigürasyon modu           ← RF_Setting için bu
 *   M0=1, M1=1  →  Derin uyku (sessiz)
 *
 * ══════════════════════════════════════════════════════════════════
 * KONFİGÜRASYON MODU — modülün kanalını okumak/değiştirmek için
 * ══════════════════════════════════════════════════════════════════
 * Aşağıdaki KONFIG_MODU sabitini true yapıp sketch'i yüklersen kart
 * konfigürasyon moduna girer ve Ebyte'ın RF_Setting programı Nano
 * üzerinden modüle ulaşabilir. Kanal/baud okuma-yazma işi bitince
 * tekrar false yapıp yükle.
 *
 * Arkış'ın verdiği RF_Setting sürümü:
 *   https://arkis.com.tr/dosyalar/lora/RF_SettingE22-E90SLV2.0.zip
 *
 * Hedef ayarlar (tasarım dokümanı Bölüm 1.6):
 *   Channel 18, 9600 8N1, Transparent mod — ÜÇ modülde de aynı olmalı.
 * ══════════════════════════════════════════════════════════════════
 */

#include <SoftwareSerial.h>

// ── ÇALIŞMA MODU ────────────────────────────────────────────────────
// false → normal köprü (M0=0, M1=0). Günlük kullanım bu.
// true  → konfigürasyon modu (M0=0, M1=1). Sadece RF_Setting ile
//         modülün ayarlarını okuyup değiştirirken kullanılır.
const bool KONFIG_MODU = false;

// ── Pin tanımları (Arkış LoRa-Nano Geliştirme Kiti V3) ──────────────
const uint8_t LORA_RX_PIN = 10;  // Nano D10 <-- LoRa modülünün TXD'si
const uint8_t LORA_TX_PIN = 11;  // Nano D11 --> LoRa modülünün RXD'si
const uint8_t LORA_M0_PIN = 7;   // Nano D7  --> LoRa modülünün M0'ı
const uint8_t LORA_M1_PIN = 6;   // Nano D6  --> LoRa modülünün M1'i

// ── Hızlar ──────────────────────────────────────────────────────────
const long LORA_BAUD = 9600;     // E22 modülüne yazılan değerle aynı olmalı
const long USB_BAUD  = 
9600;     // yer_istasyonu.py'deki BAUD_RATE ile aynı olmalı

// ── Durum LED'i ─────────────────────────────────────────────────────
// Nano'nun dahili LED'i (D13). Veri aktığında yanar, akış durunca
// söner. Yarışma günü "hat çalışıyor mu" sorusunun en hızlı cevabı:
// telemetri geliyorsa bu LED saniyede bir kırpar.
const uint8_t DURUM_LED_PIN = 13;
const unsigned long LED_YANIK_KALMA_MS = 60;   // her aktivitede bu kadar yanık kalır

SoftwareSerial lora(LORA_RX_PIN, LORA_TX_PIN);

unsigned long ledSonrmeZamani = 0;
bool ledYanik = false;

void ledYak() {
  if (!ledYanik) {
    digitalWrite(DURUM_LED_PIN, HIGH);
    ledYanik = true;
  }
  ledSonrmeZamani = millis() + LED_YANIK_KALMA_MS;
}

void ledGuncelle() {
  // millis() tabanlı, bloklamayan söndürme. delay() KULLANILMIYOR —
  // köprüde bir milisaniyelik bekleme bile byte kaybına yol açabilir.
  if (ledYanik && (long)(millis() - ledSonrmeZamani) >= 0) {
    digitalWrite(DURUM_LED_PIN, LOW);
    ledYanik = false;
  }
}

void setup() {
  pinMode(DURUM_LED_PIN, OUTPUT);
  digitalWrite(DURUM_LED_PIN, LOW);

  // ── M0/M1'i SÜR — bu satırlar olmadan modül uyur ve hiçbir şey
  //    yapmaz. Detaylı gerekçe için başlıktaki uyarıya bak.
  pinMode(LORA_M0_PIN, OUTPUT);
  pinMode(LORA_M1_PIN, OUTPUT);
  digitalWrite(LORA_M0_PIN, LOW);                      // M0 her iki modda da LOW
  digitalWrite(LORA_M1_PIN, KONFIG_MODU ? HIGH : LOW); // M1: konfigde HIGH, normalde LOW
  delay(50);   // modülün mod değişimini oturtması için kısa bekleme

  Serial.begin(USB_BAUD);
  lora.begin(LORA_BAUD);

  // Açılış işareti. Kaç kez kırptığı hangi modda olduğunu söyler:
  //   3 kırpma → NORMAL köprü modu
  //   6 kırpma → KONFİGÜRASYON modu (RF_Setting için)
  // Böylece yanlış modda kaldığını gözle fark edersin.
  uint8_t kirpmaSayisi = KONFIG_MODU ? 6 : 3;
  for (uint8_t i = 0; i < kirpmaSayisi; i++) {
    digitalWrite(DURUM_LED_PIN, HIGH);
    delay(120);
    digitalWrite(DURUM_LED_PIN, LOW);
    delay(120);
  }

  // NOT: Buraya "Kopru hazir" gibi bir mesaj YAZMIYORUZ. Hat şeffaf
  // olmalı; yer_istasyonu.py'nin ayrıştırıcısına telemetri olmayan
  // bir satır göndermek gereksiz gürültü yaratır.
}

void loop() {
  // ── LoRa → USB (telemetri akışı, ~1 Hz) ──────────────────────────
  while (lora.available()) {
    Serial.write(lora.read());
    ledYak();
  }

  // ── USB → LoRa (komutlar: CMD,ZERO / CMD,SEP / CMD,PARA / CMD,S2D) ─
  while (Serial.available()) {
    lora.write(Serial.read());
    ledYak();
  }

  ledGuncelle();
}

/*
 * ══════════════════════════════════════════════════════════════════
 * BİLİNEN SINIRLAMA (kabul edildi, riski düşük)
 * ══════════════════════════════════════════════════════════════════
 * SoftwareSerial aynı anda hem gönderip hem alamaz — gönderim
 * sırasında gelen byte'lar kaçabilir. Bizim trafik desenimizde bu
 * risk çok düşük: telemetri saniyede bir kısa paket, komutlar ise
 * operatörün elle bastığı anlarda tek satır. İkisinin tam olarak
 * çakışma olasılığı küçük, çakışırsa da kaybolan tek bir pakettir;
 * bir sonraki saniye yenisi gelir.
 *
 * Eğer sahada beklenmedik şekilde sık paket kaybı görülürse çözüm
 * sırası: (1) LoRa'nın TXD/RXD uçlarını karttan ayırıp Nano'nun
 * donanımsal UART'ına (D0/D1) kablolamak — o zaman bu sketch'e gerek
 * kalmaz, Nano pasif USB-seri köprüsü gibi çalışır (ama kod yüklerken
 * kablo çıkarılmalı), (2) AltSoftSerial kütüphanesi — ancak o D8/D9
 * kullanıyor, Arkış kartı D10/D11'e sabitlediği için doğrudan
 * uygulanamaz.
 * ══════════════════════════════════════════════════════════════════
 */

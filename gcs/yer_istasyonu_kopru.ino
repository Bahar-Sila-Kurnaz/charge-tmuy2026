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
 * KURULUM ÖNCESİ KONTROL — ÖNEMLİ
 * ══════════════════════════════════════════════════════════════════
 * Arkış'ın hazır devre kartı, LoRa modülünü Nano'nun HANGİ pinlerine
 * bağlamış? İki ihtimal var ve doğru olanı bilmeden bu sketch çalışmaz:
 *
 *  DURUM A — LoRa, D2/D3'e bağlı (SoftwareSerial)  → EN OLASI
 *     Bu sketch olduğu gibi çalışır. Aşağıdaki pin tanımlarını
 *     kartın gerçek bağlantısıyla eşleştir (D2/D3 değilse değiştir).
 *
 *  DURUM B — LoRa, D0/D1'e bağlı (donanımsal UART)
 *     Bu durumda Nano'nun USB-seri çipi ile LoRa AYNI pinleri paylaşır.
 *     O zaman bu sketch'e GEREK YOKTUR — Nano zaten pasif bir
 *     USB-seri dönüştürücü gibi davranır, yer_istasyonu.py doğrudan
 *     Nano'nun COM portuna bağlanır. Ancak dikkat: bu düzende Nano'ya
 *     kod yüklerken LoRa modülünün bağlantısını kesmek gerekir, aksi
 *     halde yükleme başarısız olur.
 *
 * Nasıl anlarsın: kartın üzerindeki izleri takip et ya da Arkış'ın
 * belgesine bak. Emin olamazsan önce DURUM B'yi dene (hiç kod
 * yüklemeden yer_istasyonu.py ile bağlanmayı dene) — çalışıyorsa
 * DURUM B'dir, çalışmıyorsa bu sketch'i yükle.
 * ══════════════════════════════════════════════════════════════════
 */

#include <SoftwareSerial.h>

// ── Pin tanımları (Arkış kartının gerçek bağlantısına göre AYARLA) ──
const uint8_t LORA_RX_PIN = 2;   // Nano D2  <-- LoRa modülünün TXD'si
const uint8_t LORA_TX_PIN = 3;   // Nano D3  --> LoRa modülünün RXD'si

// ── Hızlar ──────────────────────────────────────────────────────────
const long LORA_BAUD = 9600;     // E22 modülüne yazılan değerle aynı olmalı
const long USB_BAUD  = 9600;     // yer_istasyonu.py'deki BAUD_RATE ile aynı olmalı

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

  Serial.begin(USB_BAUD);
  lora.begin(LORA_BAUD);

  // Açılış işareti: LED üç kez kırpar. Böylece kartın gerçekten bu
  // sketch'i çalıştırdığını (eski/boş bir program değil) gözle
  // doğrulayabilirsin.
  for (uint8_t i = 0; i < 3; i++) {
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
 * sırası: (1) AltSoftSerial kütüphanesine geçmek (D8/D9 pinlerini
 * kullanır, donanımsal zamanlayıcı tabanlı, çok daha güvenilir),
 * (2) LoRa'yı donanımsal UART'a (D0/D1) taşıyıp bu sketch'i tamamen
 * kaldırmak (yukarıdaki DURUM B).
 * ══════════════════════════════════════════════════════════════════
 */

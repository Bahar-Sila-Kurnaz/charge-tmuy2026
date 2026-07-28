# CHARGE — QR / FRR Yazılım Test Senaryoları ve Kontrol Listesi

Takım No: 782777 | Kapsam: yer_istasyonu.py + ucus_yazilimi.py + iot_istasyonu.ino
Amaç: QR ve FRR aşamalarında hakemlerin canlı test edeceği maddelerin yazılım
tarafında önceden doğrulanması — sürprizle karşılaşmamak için.

---

## 0. Zaman Çizelgesi Hatırlatması
- QR Sunumları (Online): 10-14 Ağustos 2026 — sistem seviyesi haberleşme testi, telekonferans.
- FRR: Uçuştan bir gün önce, uçuş alanında — 6 aşamalı fiziksel kontrol.

---

## 1. QR — Sistem Seviyesi Haberleşme Testi

Şartname 3.5: "...sistem seviyesi haberleşme testlerinin yapıldığı ve sunulduğu aşama... hakemler ile telekonferans gerçekleştirilecektir."

- [ ] Uydu açılır açılmaz yer istasyonu 1 Hz'de telemetri almaya başlıyor, bağlantı göstergesi 🟢 BAĞLI'ya dönüyor.
- [ ] Manuel komutlar (ayrılma, acil paraşüt, S2D, yükseklik sıfırla) gönderiliyor ve uydu tarafında doğru işleniyor.
- [ ] ARAS panelindeki 4 alarm kutusu gerçek veriyle doğru tepki veriyor (kırmızı/yeşil).
- [ ] Ekran düzeni telekonferansta paylaşılan ekranda (screen share / HDMI) okunaklı — `showMaximized()` zaten aktif.

**Durum:** Yazılım tarafı (mock modda) hazır. Gerçek LoRa linki kurulunca uçtan uca doğrulanacak (Görev #23).

---

## 2. FRR Aşama 2 — Titreşim Testi (150-200 Hz)

Şartname 4.2: "...model uydunun açık ve yer istasyonuna veri iletiminin devam etmesi gerekmektedir."

- [ ] Titreşim boyunca telemetri KESİNTİSİZ akmalı.
- [ ] **Risk:** `SerialOkuyucu` şu an bağlantı hatasında (`baglanti_hatasi` sinyali) otomatik yeniden bağlanmıyor — titreşimden kaynaklı geçici bir USB/kablo sarsıntısı olursa elle "KES" + "BAĞLAN" gerekebilir. Bkz. Bölüm 7 (öneri).
- [ ] Bağlantı durumu göstergesi 2 saniye veri gelmezse 🟡 VERİ YOK'a dönüyor (zaten var, `_baglanti_durumu_guncelle`) — bu, testte kesinti olup olmadığını hemen fark etmemizi sağlıyor.

---

## 3. FRR Aşama 3 — Düşme Testi

Şartname 4.2: "...görev yükünün taşıyıcıdan/ısıl koruyucudan ayrılmaması ve sistemin hasarsız kalma gerekliliği kontrol edilir. ...veri iletiminin devam etmesi gerekmektedir."

- [ ] Veri iletimi kesintisiz devam etmeli (Bölüm 2'deki risk burada da geçerli).
- [ ] Ayrılma sistemi bu test sırasında **yanlışlıkla tetiklenmemeli**. `ucus_yazilimi.py`'deki otonom tetikleyici sadece irtifa 1000 m ±10 m aralığındayken çalışıyor (`_durumu_guncelle`) — düşme testi irtifası bu aralıkta olmayacağı için güvenli. Yine de test öncesi doğrulayın.
- [ ] Manuel ayrılma komutu test sırasında yanlışlıkla gönderilmemeli (operasyonel disiplin — komut panelini test sırasında kimse tıklamamalı).

---

## 4. FRR Aşama 4 — Haberleşme Testi (en kritik, doğrudan yazılımı ilgilendiriyor)

Şartname 4.2, madde 4: telemetrinin bilgisayara iletilmesi / SD karta kaydedilmesi / gerçek zamanlı çizdirilmesi + video paketinin SD karta kaydedilmesi kontrolü.

| Kontrol maddesi | Karşılığı | Durum |
|---|---|---|
| Telemetri bilgisayara iletiliyor | `SerialOkuyucu` + `LoRaBaglantisi` | Mock'ta TAMAM, gerçek UART donanım bekliyor |
| Telemetri SD karta kaydediliyor (uydu) | `ucus_yazilimi.py _sd_log_yaz` | TAMAM, test edildi |
| Telemetri kaydediliyor (yer istasyonu CSV) | `yer_istasyonu.py _csv_kaydet` | TAMAM |
| Gerçek zamanlı grafik çiziliyor | `pyqtgraph` grafikleri | TAMAM |
| Video SD karta kaydediliyor | RPi Zero 2W video zinciri | BEKLEMEDE — Görev #13, donanım gerekiyor |

---

## 5. FRR Aşama 5 — Ayrılma Testi

Şartname: "Görev yüküne yer istasyonundan ayrılma komutu gönderilecektir... ayrılmanın gerçekleşmesi gerekliliğinin kontrolü yapılacaktır."

- [x] Yer istasyonu "Manuel Ayrılma" butonu → `CMD,SEP\n` gönderiyor — TAMAM, test edildi.
- [x] Uçuş yazılımı `CMD,SEP` komutunu alınca ayrılmayı gerçekleştiriyor — TAMAM, mock'ta test edildi.
- [x] Ayrılma gerçekleşince ARAS "AYRILMA" kutusu yeşile dönüyor (hata kodu 3. hane → 0) — TAMAM.
- [ ] Gerçek donanımda MG90S servo fiilen tetikleniyor — BEKLEMEDE, Görev #8'in donanım kısmı.

---

## 6. Testlerden Önce Kendi Başımıza Doğrulayabileceklerimiz (donanımsız)

- [ ] Yer istasyonu simülasyon modunda kesintisiz en az 60+ saniye (tam bir mock "uçuş" döngüsü) çökmeden çalışıyor.
- [ ] CSV dosyası Türkçe Excel'de doğru açılıyor (sütunlar ayrı, hata kodu baştaki sıfırları kaybetmiyor, tarih sütunu yanlış yorumlanmıyor).
- [ ] Kamera seçim/tarama özelliği laptopta doğru cihazı buluyor (yarışma günü asıl laptopla önceden denenmeli).
- [ ] Takım no her yerde (`TAKIM_NO`, dosya adları, kod) 782777 olarak tutarlı.
- [ ] `BAUD_RATE` gerçek LoRa modül ayarıyla eşleşiyor — AÇIK NOKTA, modüller elinize geçince kontrol edilecek.

---

## 7. Test Sırasında Bulunan Risk / Öneri

**[DÜZELTİLDİ]** `SerialOkuyucu` artık bağlantı koparsa 2 sn aralıklarla otomatik yeniden bağlanmayı deniyor (kullanıcı elle "KES" demediği sürece sonsuza kadar). Gerçek bir pyserial bağlantısıyla (socat pseudo-terminal çifti üzerinden bağlantıyı fiilen koparıp/tekrar kurarak) test edildi: kopma algılandı, yeniden deneme yapıldı, port tekrar açılınca otomatik bağlandı, veri akışı sorunsuz devam etti, temiz kapanış çalıştı. Detaylar için `yer_istasyonu.py` v1.4 not defteri.

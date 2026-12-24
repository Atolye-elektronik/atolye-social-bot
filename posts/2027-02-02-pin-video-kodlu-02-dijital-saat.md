---
platforms: [pinterest_studio]
media: posts/media/video-proje/kodlu-02-dijital-saat.mp4
publish_at: 2027-02-02 09:00
baslik: Arduino ile Dijital Saat ve Takvim - DS1302 + LCD | Arduino Proje 02
link: https://atolyeelektronik.com/products/dijital-saat-takvim-projesi-kiti-ds1302-lcd-arduino
---
Kendi dijital saatini yap. Elektrik kesilse bile saati unutmaz. ⏰

Arduino Proje serisinin 2. bölümü. Gerekenler: Arduino Uno R3, DS1302 gerçek zamanlı saat modülü (pili dahil), 16x2 LCD (I2C), jumper kablo.

Bağlantı: DS1302 DAT → D4, CLK → D5, RST → D2 · LCD SDA → A4, SCL → A5 · 5V ve GND ortak hat.

DS1302 kendi pilinden beslenen bir saat çipidir; Arduino kapansa da zamanı saymaya devam eder. Kodda Rtc.GetDateTime() o anki saati ve tarihi okur, LCD her saniye yenilenir. İlk yüklemede kod saati bilgisayardan alır. Lehim yok.

📐 A4 renkli şema kutuda, kod ve Türkçe anlatım kutudaki QR kodda.
Satın almak için profildeki ve hikayedeki linke tıkla 👉 https://atolyeelektronik.com/products/dijital-saat-takvim-projesi-kiti-ds1302-lcd-arduino

Sıradaki bölüm: yakında 🔧

#arduino #arduinoprojeleri #elektronik #ds1302 #kodlama #atolyeelektronik

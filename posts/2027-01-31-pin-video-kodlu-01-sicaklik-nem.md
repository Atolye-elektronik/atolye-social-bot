---
platforms: [pinterest_studio]
media: posts/media/video-proje/kodlu-01-sicaklik-nem.mp4
publish_at: 2027-01-31 09:00
baslik: Arduino ile Sıcaklık ve Nem Ölçme - DHT11 + LCD | Arduino Proje 01
link: https://atolyeelektronik.com/products/sicaklik-nem-izleme-ekran-kiti-dht11-lcd-arduino
---
Odanın sıcaklığını ekrana yazdır. Sırrı tek satırda. 🌡️

Arduino Proje serisinin 1. bölümü. Gerekenler: Arduino Uno R3, DHT11 sıcaklık-nem sensörü, 16x2 LCD (I2C), jumper kablo.

Bağlantı: DHT11 DATA → D7 · LCD SDA → A4, SCL → A5 · 5V ve GND ortak hat.

DHT11 ölçtüğü sıcaklığı ve nemi dijital olarak gönderir. Kodda dht.readTemperature() ve dht.readHumidity() bu değerleri okur, LCD her 2 saniyede bir yenilenir. Lehim yok, montaj yaklaşık 2 dakika.

📐 A4 renkli şema kutuda, kod ve Türkçe anlatım kutudaki QR kodda.
Satın almak için profildeki ve hikayedeki linke tıkla 👉 https://atolyeelektronik.com/products/sicaklik-nem-izleme-ekran-kiti-dht11-lcd-arduino

Sıradaki bölüm: Dijital Saat ve Takvim ⏰

#arduino #arduinoprojeleri #elektronik #dht11 #kodlama #atolyeelektronik

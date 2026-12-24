---
platforms: [pinterest_studio]
media: posts/media/video-proje/sicaklik-nem-kurulum-yavas.mp4
publish_at: 2026-12-31 09:00
baslik: Arduino Sıcaklık ve Nem Ekranı Yapımı: Adım Adım Şema ve Kod (DHT11 + LCD)
link: https://atolyeelektronik.com/products/sicaklik-nem-izleme-ekran-kiti-dht11-lcd-arduino
---
Arduino ile sıcaklık ve nem ekranı yapımı, acele etmeden, baştan sona.

Bu videoda adım adım:
1. DHT11 sensörüne 3 kablo
2. Sensörün Arduino'ya bağlanması
3. 16x2 LCD ekran (I2C) ve 4 kablosu
4. Kod: pinler, ölçüm ve ekrana yazma

Bağlantılar şema üzerinde tek tek çizilerek gösteriliyor: DATA → D7, SDA → A4, SCL → A5, iki modül de 5V ve GND.

İpucu: UNO'da 5V ucu bir tane. İkinci modülün VCC kablosunu IOREF'e takabilirsin, UNO'da o da 5V verir.
Ekranda yazı görünmüyorsa arkadaki mavi ayarı çevir; yine çıkmazsa koddaki 0x27 adresini 0x3F yap.

Hazır kod ve yazılı anlatım: https://atolyeelektronik.com/blogs/haberler/arduino-ile-mini-hava-istasyonu-nasil-yapilir
Kit: https://atolyeelektronik.com/products/sicaklik-nem-izleme-ekran-kiti-dht11-lcd-arduino

🎁 İlk siparişe %5 indirim: sepette ATOLYE5 kodunu yaz.

#arduino #dht11 #lcd #kodlama #atolyeelektronik

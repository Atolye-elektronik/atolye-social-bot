---
platforms: [pinterest_studio]
media: posts/media/video-proje/kodlu-04-bluetooth-robot.mp4
publish_at: 2026-12-28 09:00
baslik: Bluetooth Kontrollü Robot Araba - Telefonla Sür | Arduino Proje 04
link: https://atolyeelektronik.com/products/bluetooth-kontrollu-robot-kiti-3-7v-li-ion-sarjli-tam-set-arduino-motor-surucu-dahil
---
Robotu telefonla sür. 📱🤖

Arduino Proje serisinin 4. bölümü. Gerekenler: 2WD robot şasi, Arduino Uno R3, L298N motor sürücü, HC-06 Bluetooth modülü, 18650 pil yuvası, jumper kablo.

Bağlantı: HC-06 TXD → D0, RXD → D1 · L298N ENA → D5, ENB → D6, IN1-IN4 → D4, D7, D8, D9 (ENA/ENB jumper'ları çıkarılır) · pil + → VIN, GND'ler ortak. Kod yüklerken D0/D1 kablolarını çıkarın.

Kodun mantığı: telefondaki uygulama her tuşta bir harf yollar (F ileri, B geri, L sol, R sağ, S dur). HC-06 bu harfi Arduino'ya iletir, Arduino da motorları ona göre çevirir.

📐 A4 renkli şema kutuda, kod ve Türkçe anlatım kutudaki QR kodda.
Satın almak için profildeki ve hikayedeki linke tıkla 👉 https://atolyeelektronik.com/products/bluetooth-kontrollu-robot-kiti-3-7v-li-ion-sarjli-tam-set-arduino-motor-surucu-dahil

#arduino #robotik #robotaraba #bluetooth #kodlama #atolyeelektronik

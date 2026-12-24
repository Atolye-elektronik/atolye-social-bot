---
platforms: [pinterest_studio]
media: posts/media/video-proje/kodlu-03-engelden-kacan-robot.mp4
publish_at: 2027-01-01 09:00
baslik: Engelden Kaçan Robot Araba - Arduino Kodu ve Bağlantı | Arduino Proje 03
link: https://atolyeelektronik.com/products/arduino-2wd-servolu-engelden-kacan-robot-araba-kiti-3-7v-li-ion-sarjli-set
---
Duvara çarpmayan robot yap. 🤖

Arduino Proje serisinin 3. bölümü. Gerekenler: 2WD robot şasi, Arduino Uno R3, L298N motor sürücü, HC-SR04 mesafe sensörü, SG90 servo, 18650 pil yuvası, jumper kablo.

Bağlantı: HC-SR04 TRIG → A0, ECHO → A1 · Servo → D3 · L298N ENA → D5, ENB → D6, IN1-IN4 → D4, D7, D8, D12 (ENA/ENB jumper'ları çıkarılır) · pil + → VIN, GND'ler ortak.

Kodun mantığı: önü 25 cm'den uzaksa ileri gider. Engel görünce durur, biraz geri çekilir, servo kafayı sağa ve sola çevirip iki tarafı ölçer, hangisi boşsa oraya döner.

📐 A4 renkli şema kutuda, kod ve Türkçe anlatım kutudaki QR kodda.
Satın almak için profildeki ve hikayedeki linke tıkla 👉 https://atolyeelektronik.com/products/arduino-2wd-servolu-engelden-kacan-robot-araba-kiti-3-7v-li-ion-sarjli-set

Sıradaki bölüm: Bluetooth ile telefondan sürülen robot 📱

#arduino #robotik #robotaraba #engeldenkacanrobot #kodlama #atolyeelektronik

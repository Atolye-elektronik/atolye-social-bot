/*
  Atölye Elektronik - DFPlayer Mini MP3 + Hoparlör Seti (AEDFPSET)
  Micro SD karttaki MP3 dosyalarını çalar; Seri Port Ekranı'ndan kontrol edilir.

  Bağlantı (bağlantı şemasıyla aynı):
    DFPlayer VCC -> 5V,  GND -> GND
    Arduino D11 -> 1 kOhm direnç -> DFPlayer RX
    DFPlayer TX -> Arduino D10
    Hoparlör (3W 8 ohm) -> SPK_1 ve SPK_2

  SD kart: FAT32, kök klasöre 0001.mp3, 0002.mp3, 0003.mp3 ... (ilk 4 hane numara olmalı)
  Kütüphane: Araçlar > Kütüphaneleri Yönet > "DFRobotDFPlayerMini" kur.

  Seri Port Ekranı (9600 baud, "Satır sonu yok" ya da "Yeni satır"):
    n = sonraki parça      p = önceki parça
    + = sesi aç            - = sesi kıs
    s = durdur             d = devam et
    1..9 = o numaralı parçayı çal
*/

#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>

SoftwareSerial mp3Seri(10, 11);   // RX = D10 (DFPlayer TX'ten), TX = D11 (1k direnç -> DFPlayer RX)
DFRobotDFPlayerMini mp3;

int ses = 20;                      // 0-30 arası başlangıç ses seviyesi

void setup() {
  Serial.begin(9600);
  mp3Seri.begin(9600);
  Serial.println(F("DFPlayer baslatiliyor..."));

  if (!mp3.begin(mp3Seri)) {
    Serial.println(F("HATA: DFPlayer bulunamadi!"));
    Serial.println(F("1) RX/TX kablolarini kontrol et (D11->1k->RX, TX->D10)"));
    Serial.println(F("2) SD kart takili mi, FAT32 mi?"));
    while (true) delay(100);
  }

  Serial.print(F("Hazir. SD karttaki dosya sayisi: "));
  Serial.println(mp3.readFileCounts());
  mp3.volume(ses);
  mp3.play(1);                     // 0001.mp3 ile başla
  Serial.println(F("Komutlar: n p + - s d 1..9"));
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'n') { mp3.next(); Serial.println(F("Sonraki parca")); }
    else if (c == 'p') { mp3.previous(); Serial.println(F("Onceki parca")); }
    else if (c == '+') { ses = min(ses + 2, 30); mp3.volume(ses); Serial.print(F("Ses: ")); Serial.println(ses); }
    else if (c == '-') { ses = max(ses - 2, 0);  mp3.volume(ses); Serial.print(F("Ses: ")); Serial.println(ses); }
    else if (c == 's') { mp3.pause(); Serial.println(F("Durduruldu")); }
    else if (c == 'd') { mp3.start(); Serial.println(F("Devam")); }
    else if (c >= '1' && c <= '9') { mp3.play(c - '0'); Serial.print(F("Calan parca: ")); Serial.println(c); }
  }

  // Parça bitince otomatik sonrakine geç
  if (mp3.available() && mp3.readType() == DFPlayerPlayFinished) {
    mp3.next();
  }
}

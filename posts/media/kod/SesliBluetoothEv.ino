/*
  Atölye Elektronik - SESLİ Bluetooth Ev Otomasyonu Kiti (AEBTEVPS-SES)
  Her komutta hoparlörden "Lamba bir açıldı" gibi sesli geri bildirim verilir.
  Telefondaki Bluetooth terminal uygulamasından gelen tek harfli komutlarla
  2 röle ve 3 LED kontrol edilir.

  Komutlar:  1 = Röle 1 aç   0 = Röle 1 kapat
             2 = Röle 2 aç   3 = Röle 2 kapat
             K / Y / M = kırmızı / yeşil / mavi LED aç-kapa
             A = hepsini aç  X = hepsini kapat   ? = durum

  Bağlantı:
    HC-06 VCC -> 5V, GND -> GND, TXD -> D2, RXD -> D3
      (RXD 3.3V'tur: D3 ile RXD arasına 1k, RXD ile GND arasına 2k direnç önerilir)
    Röle 1 IN -> D7, Röle 2 IN -> D8 (VCC 5V, GND GND)
    LED'ler 330 ohm ile: kırmızı D4, yeşil D5, mavi D6
  SoftwareSerial kullanıldığı için kod yüklerken HC-06'yı sökmeye gerek yoktur.
    DFPlayer VCC -> 5V, GND -> GND ; Arduino A1 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> A0
    Hoparlör -> DFPlayer SPK_1 ve SPK_2
    (İki SoftwareSerial aynı anda dinleyemez: DFPlayer'a yalnız komut gönderilir, dinleme Bluetooth'tadır.)
  Micro SD (FAT32) "mp3" klasörü: 0001 "Lamba bir açıldı", 0002 "Lamba bir kapandı", 0003 "Lamba iki açıldı",
    0004 "Lamba iki kapandı", 0005 "Tüm cihazlar açıldı", 0006 "Tüm cihazlar kapatıldı", 0007 "Ev otomasyonu hazır"
  Kütüphane: DFRobotDFPlayerMini
*/
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>

SoftwareSerial mp3Seri(A0, A1);   // RX=A0 (DFPlayer TX), TX=A1 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;
SoftwareSerial bt(2, 3);      // RX = D2 (HC-06 TXD), TX = D3 (HC-06 RXD)

const int ROLE1 = 7;
const int ROLE2 = 8;
const int LED_K = 4;
const int LED_Y = 5;
const int LED_M = 6;
const bool ROLE_AKTIF = LOW;   // röle modülün HIGH ile çekiyorsa HIGH yap

bool r1 = false, r2 = false, lk = false, ly = false, lm = false;

void guncelle() {
  digitalWrite(ROLE1, r1 ? ROLE_AKTIF : !ROLE_AKTIF);
  digitalWrite(ROLE2, r2 ? ROLE_AKTIF : !ROLE_AKTIF);
  digitalWrite(LED_K, lk);
  digitalWrite(LED_Y, ly);
  digitalWrite(LED_M, lm);
}

void durumYaz() {
  bt.print("Role1:"); bt.print(r1 ? "ACIK" : "KAPALI");
  bt.print(" Role2:"); bt.print(r2 ? "ACIK" : "KAPALI");
  bt.print(" K:"); bt.print(lk);
  bt.print(" Y:"); bt.print(ly);
  bt.print(" M:"); bt.println(lm);
}

void setup() {
  pinMode(ROLE1, OUTPUT);
  pinMode(ROLE2, OUTPUT);
  pinMode(LED_K, OUTPUT);
  pinMode(LED_Y, OUTPUT);
  pinMode(LED_M, OUTPUT);
  guncelle();
  mp3Seri.begin(9600);
  mp3.begin(mp3Seri, false, true);   // ACK beklenmez (dinleme Bluetooth'ta)
  mp3.volume(SES);
  delay(200);
  mp3.playMp3Folder(7);
  bt.begin(9600);              // HC-06 fabrika ayarı 9600
  bt.listen();
  Serial.begin(9600);
  Serial.println("Bluetooth ev otomasyonu hazir");
}

void loop() {
  if (bt.available()) {
    char c = bt.read();
    if (c >= 'a' && c <= 'z') c = c - 32;   // küçük harfi büyüğe çevir
    switch (c) {
      case '1': r1 = true; mp3.playMp3Folder(1); break;
      case '0': r1 = false; mp3.playMp3Folder(2); break;
      case '2': r2 = true; mp3.playMp3Folder(3); break;
      case '3': r2 = false; mp3.playMp3Folder(4); break;
      case 'K': lk = !lk; break;
      case 'Y': ly = !ly; break;
      case 'M': lm = !lm; break;
      case 'A': r1 = r2 = lk = ly = lm = true; mp3.playMp3Folder(5); break;
      case 'X': r1 = r2 = lk = ly = lm = false; mp3.playMp3Folder(6); break;
      case '?': break;
      default: return;            // satır sonu vb. karakterleri yok say
    }
    guncelle();
    durumYaz();
    Serial.print("Komut: ");
    Serial.println(c);
  }
}

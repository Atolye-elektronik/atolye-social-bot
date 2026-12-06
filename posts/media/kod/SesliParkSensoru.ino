/*
  Atölye Elektronik - SESLİ Park Sensörü Proje Kiti (AEPARKPS-SES)
  Bölge değişince hoparlörden "Engel yaklaşıyor" / "Dur, çok yakın" uyarısı verilir.
  HC-SR04 ile mesafe ölçülür; engel yaklaştıkça buzzer sıklaşır,
  LED'ler yeşil -> mavi -> kırmızı olur.

  Bağlantı (bağlantı şemasıyla aynı):
    HC-SR04 VCC -> 5V, GND -> GND, TRIG -> D9, ECHO -> D10
    Buzzer (+) -> D8, (-) -> GND
    Yeşil LED -> 330 ohm -> D5   (kısa bacak GND)
    Mavi  LED -> 330 ohm -> D6
    Kırmızı LED -> 330 ohm -> D7
    DFPlayer VCC -> 5V, GND -> GND ; Arduino D3 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> D2
    Hoparlör -> DFPlayer SPK_1 ve SPK_2
  Micro SD (FAT32) "mp3" klasörü: 0001 "Park sensörü hazır", 0002 "Engel yaklaşıyor", 0003 "Dur, çok yakın"
  Kütüphane: DFRobotDFPlayerMini
*/
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>
SoftwareSerial mp3Seri(2, 3);   // RX=D2 (DFPlayer TX), TX=D3 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;
const int SES_HAZIR = 1, SES_YAKLASIYOR = 2, SES_DUR = 3;
int sonBolge = 0;   // 0 güvenli, 1 yaklaşıyor, 2 çok yakın

void bolgeSesi(int bolge) {
  if (bolge != sonBolge && bolge > 0) mp3.playMp3Folder(bolge == 2 ? SES_DUR : SES_YAKLASIYOR);
  sonBolge = bolge;
}

const int TRIG = 9;
const int ECHO = 10;
const int BUZZER = 8;
const int LED_YESIL = 5;
const int LED_MAVI = 6;
const int LED_KIRMIZI = 7;

// Mesafe eşikleri (cm) - kendi aracına göre değiştirebilirsin
const int UZAK = 50;     // 50 cm üstü: güvenli, ses yok
const int ORTA = 25;     // 25-50 cm: mavi, yavaş bip
const int YAKIN = 10;    // 10 cm altı: sürekli ses

long mesafeOlc() {
  digitalWrite(TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  long sure = pulseIn(ECHO, HIGH, 30000);   // 30 ms = yaklaşık 5 m
  if (sure == 0) return 999;                // yankı gelmedi: çok uzak
  return sure / 58;                         // mikrosaniye -> cm
}

void ledler(bool y, bool m, bool k) {
  digitalWrite(LED_YESIL, y);
  digitalWrite(LED_MAVI, m);
  digitalWrite(LED_KIRMIZI, k);
}

void setup() {
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);
  pinMode(BUZZER, OUTPUT);
  pinMode(LED_YESIL, OUTPUT);
  pinMode(LED_MAVI, OUTPUT);
  pinMode(LED_KIRMIZI, OUTPUT);
  Serial.begin(9600);
  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi (kablo / SD kart?)"));
  mp3.volume(SES);
  delay(200);
  mp3.playMp3Folder(SES_HAZIR);
  Serial.println("Park sensoru hazir");
}

void loop() {
  long cm = mesafeOlc();
  Serial.print("Mesafe: ");
  Serial.print(cm);
  Serial.println(" cm");

  if (cm > UZAK) {                 // güvenli
    bolgeSesi(0);
    ledler(HIGH, LOW, LOW);
    digitalWrite(BUZZER, LOW);
    delay(150);
  } else if (cm <= YAKIN) {        // çok yakın: sürekli ses
    bolgeSesi(2);
    ledler(LOW, LOW, HIGH);
    digitalWrite(BUZZER, HIGH);
    delay(100);
  } else {                         // yaklaşıyor: mesafe azaldıkça bip sıklaşır
    bolgeSesi(1);
    if (cm > ORTA) ledler(LOW, HIGH, LOW);
    else ledler(LOW, LOW, HIGH);
    int bekle = map(cm, YAKIN, UZAK, 60, 600);
    digitalWrite(BUZZER, HIGH);
    delay(60);
    digitalWrite(BUZZER, LOW);
    delay(bekle);
  }
}

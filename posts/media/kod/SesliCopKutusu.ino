/*
  Atölye Elektronik - SESLİ Radar ve Akıllı Çöp Kutusu Kiti (AERADARPS-SES)
  PROJE 2: SESLİ AKILLI ÇÖP KUTUSU — kapak açılırken ve kapanırken konuşur
  El sensörün önüne yaklaşınca servo kapağı açar, el çekilince 3 sn sonra kapatır.
  Bağlantı radar projesiyle AYNI:
    HC-SR04 TRIG -> D10, ECHO -> D11 ; SG90 sinyal -> D9
  Sensör kapağın önüne, servo kapağın menteşe tarafına yerleştirilir.
    DFPlayer VCC -> 5V, GND -> GND ; Arduino D3 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> D2
    Hoparlör -> DFPlayer SPK_1 ve SPK_2
  Micro SD (FAT32) "mp3" klasörü: 0001 "Kapak açılıyor", 0002 "Teşekkürler, çevreyi temiz tuttuğunuz için",
    0003 "Akıllı çöp kutusu hazır"
  Kütüphaneler: Servo, DFRobotDFPlayerMini
*/
#include <Servo.h>
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>
SoftwareSerial mp3Seri(2, 3);   // RX=D2 (DFPlayer TX), TX=D3 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;
const int SES_ACILIYOR = 1, SES_TESEKKUR = 2, SES_HAZIR = 3;

const int TRIG = 10;
const int ECHO = 11;
const int SERVO_PIN = 9;

const int ACIK_ACI = 100;     // kapak açık açısı (kutuna göre ayarla)
const int KAPALI_ACI = 0;     // kapak kapalı açısı
const int ALGILAMA_CM = 20;   // bu mesafeden yakın el algılanır
const unsigned long BEKLEME = 3000;   // el çekildikten sonra açık kalma süresi (ms)

Servo kapak;
bool acik = false;
unsigned long sonGorulme = 0;

int mesafeOlc() {
  digitalWrite(TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  long sure = pulseIn(ECHO, HIGH, 30000);
  if (sure == 0) return 999;
  return sure / 58;
}

void kapakAc() {
  if (!acik) {
    kapak.write(ACIK_ACI);
    mp3.playMp3Folder(SES_ACILIYOR);
    acik = true;
    Serial.println("Kapak acildi");
  }
}

void kapakKapat() {
  if (acik) {
    // yavaş kapanış: parmak sıkışmasın
    for (int a = ACIK_ACI; a >= KAPALI_ACI; a -= 2) {
      kapak.write(a);
      delay(15);
    }
    acik = false;
    mp3.playMp3Folder(SES_TESEKKUR);
    Serial.println("Kapak kapandi");
  }
}

void setup() {
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);
  kapak.attach(SERVO_PIN);
  kapak.write(KAPALI_ACI);
  Serial.begin(9600);
  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi (kablo / SD kart?)"));
  mp3.volume(SES);
  delay(200);
  mp3.playMp3Folder(SES_HAZIR);
}

void loop() {
  int cm = mesafeOlc();
  if (cm < ALGILAMA_CM) {
    sonGorulme = millis();
    kapakAc();
  } else if (acik && millis() - sonGorulme > BEKLEME) {
    kapakKapat();
  }
  delay(100);
}

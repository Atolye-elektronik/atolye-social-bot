/*
  Atölye Elektronik - SESLİ Trafik Lambası ve Yaya Butonu Kiti (AETRAFIKPS-SES)
  Görme engelli yayalar için sesli yönlendirme: istek alındı / geçebilirsiniz / süre bitiyor anonsları.
  Araç lambası yeşil yanar; yaya butona basınca sarı -> kırmızı olur,
  yaya için yeşil yanar ve buzzer bip sesiyle geçişi bildirir,
  süre bitmeden yaya yeşili yanıp söner, sonra araçlara geçiş verilir.

  Bağlantı (Arduino Nano, her LED 330 ohm dirençle, LED'in kısa bacağı GND):
    Araç kırmızı -> D2, araç sarı -> D3, araç yeşil -> D4
    Yaya kırmızı -> D5, yaya yeşil -> D6
    Buton: bir ucu D7, diğer ucu GND
      (INPUT_PULLUP: Arduino'nun içindeki direnç kullanılır, 10k direnç GEREKMEZ)
    Buzzer (+) -> D8, (-) -> GND
    DFPlayer VCC -> 5V, GND -> GND ; Nano D10 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> D9
    Hoparlör -> DFPlayer SPK_1 ve SPK_2
  Micro SD (FAT32) "mp3" klasörü: 0001 "İsteğiniz alındı, lütfen bekleyiniz", 0002 "Yeşil ışık yandı, karşıya geçebilirsiniz",
    0003 "Dikkat, süre bitiyor", 0004 "Lütfen bekleyiniz, araçlar geçiyor"
  Kütüphane: DFRobotDFPlayerMini
*/
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>
SoftwareSerial mp3Seri(9, 10);   // RX=D9 (DFPlayer TX), TX=D10 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;
const int SES_ISTEK = 1, SES_GEC = 2, SES_BITIYOR = 3, SES_BEKLE = 4;

const int ARAC_KIRMIZI = 2;
const int ARAC_SARI = 3;
const int ARAC_YESIL = 4;
const int YAYA_KIRMIZI = 5;
const int YAYA_YESIL = 6;
const int BUTON = 7;
const int BUZZER = 8;

const unsigned long MIN_ARAC_YESIL = 5000;   // araçlar en az bu kadar yeşil görsün (ms)
const unsigned long YAYA_SURESI = 6000;      // yaya geçiş süresi (ms)

unsigned long yesilBaslangic = 0;
bool istekVar = false;

void aracYesil() {
  digitalWrite(ARAC_KIRMIZI, LOW);
  digitalWrite(ARAC_SARI, LOW);
  digitalWrite(ARAC_YESIL, HIGH);
  digitalWrite(YAYA_KIRMIZI, HIGH);
  digitalWrite(YAYA_YESIL, LOW);
  yesilBaslangic = millis();
}

void yayaGecisi() {
  // araç: yeşil -> sarı -> kırmızı
  digitalWrite(ARAC_YESIL, LOW);
  digitalWrite(ARAC_SARI, HIGH);
  delay(2000);
  digitalWrite(ARAC_SARI, LOW);
  digitalWrite(ARAC_KIRMIZI, HIGH);
  delay(1000);
  // yaya: yeşil + sesli uyarı
  digitalWrite(YAYA_KIRMIZI, LOW);
  digitalWrite(YAYA_YESIL, HIGH);
  mp3.playMp3Folder(SES_GEC);
  unsigned long bas = millis();
  while (millis() - bas < YAYA_SURESI) {
    digitalWrite(BUZZER, HIGH); delay(80);
    digitalWrite(BUZZER, LOW);  delay(420);
  }
  // süre bitiyor: yaya yeşili yanıp söner, ses hızlanır
  mp3.playMp3Folder(SES_BITIYOR);
  for (int i = 0; i < 6; i++) {
    digitalWrite(YAYA_YESIL, LOW);  digitalWrite(BUZZER, HIGH); delay(150);
    digitalWrite(YAYA_YESIL, HIGH); digitalWrite(BUZZER, LOW);  delay(150);
  }
  digitalWrite(YAYA_YESIL, LOW);
  digitalWrite(YAYA_KIRMIZI, HIGH);
  mp3.playMp3Folder(SES_BEKLE);
  delay(1000);
  // araç: kırmızı + sarı -> yeşil
  digitalWrite(ARAC_SARI, HIGH);
  delay(1500);
  aracYesil();
}

void setup() {
  int cikislar[] = {ARAC_KIRMIZI, ARAC_SARI, ARAC_YESIL, YAYA_KIRMIZI, YAYA_YESIL, BUZZER};
  for (int i = 0; i < 6; i++) pinMode(cikislar[i], OUTPUT);
  pinMode(BUTON, INPUT_PULLUP);   // butona basılınca LOW okunur
  Serial.begin(9600);
  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi (kablo / SD kart?)"));
  mp3.volume(SES);
  delay(200);
  aracYesil();
}

void loop() {
  if (digitalRead(BUTON) == LOW && !istekVar) {   // butona basıldı
    istekVar = true;
    digitalWrite(BUZZER, HIGH); delay(50); digitalWrite(BUZZER, LOW);   // istek alındı sesi
    mp3.playMp3Folder(SES_ISTEK);
  }
  if (istekVar && millis() - yesilBaslangic >= MIN_ARAC_YESIL) {
    yayaGecisi();
    istekVar = false;
  }
}

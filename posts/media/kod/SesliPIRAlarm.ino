/*
  Atölye Elektronik - SESLİ Hareket Algılayan Alarm Kiti (AEHSPS-SES)
  Hareket algılanınca röle çeker, buzzer öter ve hoparlörden sesli uyarı verilir.

  Bağlantı (bağlantı şemasıyla aynı):
    PIR OUT -> D7, Röle IN -> D8, Buzzer (+) -> D9 ; PIR, röle 5V'tan beslenir, GND ortak
    DFPlayer VCC -> 5V, GND -> GND
    Arduino D11 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> Arduino D10
    Hoparlör -> DFPlayer SPK_1 ve SPK_2

  Micro SD (FAT32): "mp3" adlı klasör açıp kit sayfasındaki ses dosyalarını kopyalayın:
    mp3/0001.mp3 "Alarm sistemi hazır..."   mp3/0002.mp3 "Dikkat! Hareket algılandı..."
    mp3/0003.mp3 "Sensör hazırlanıyor..."
  Kütüphane: DFRobotDFPlayerMini (Araçlar > Kütüphaneleri Yönet)
*/
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>

#define PIR_PIN 7
#define ROLE_PIN 8
#define BUZZER_PIN 9
#define ROLE_AKTIF HIGH                       // röle ters çalışıyorsa LOW yapın
#define ROLE_PASIF (ROLE_AKTIF == HIGH ? LOW : HIGH)

SoftwareSerial mp3Seri(10, 11);               // RX=D10 (DFPlayer TX), TX=D11 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;                           // 0-30

const int SES_HAZIR = 1, SES_HAREKET = 2, SES_ISINIYOR = 3;

void setup() {
  Serial.begin(9600);
  pinMode(PIR_PIN, INPUT);
  digitalWrite(ROLE_PIN, ROLE_PASIF);
  pinMode(ROLE_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi (kablo / SD kart?) - alarm sessiz calisir"));
  mp3.volume(SES);
  delay(200);

  mp3.playMp3Folder(SES_ISINIYOR);
  Serial.println(F("Sensor isiniyor, 30 sn bekleyin..."));
  delay(30000);                               // PIR'in kararlı hale gelmesi
  mp3.playMp3Folder(SES_HAZIR);
  Serial.println(F("Sistem hazir."));
}

void loop() {
  if (digitalRead(PIR_PIN) == HIGH) {
    Serial.println(F("Hareket algilandi! Alarm tetiklendi."));
    digitalWrite(ROLE_PIN, ROLE_AKTIF);
    digitalWrite(BUZZER_PIN, HIGH); delay(300); digitalWrite(BUZZER_PIN, LOW);
    mp3.playMp3Folder(SES_HAREKET);           // sesli uyarı
    delay(5000);                              // alarm süresi
    digitalWrite(ROLE_PIN, ROLE_PASIF);
  }
}

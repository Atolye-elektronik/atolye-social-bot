/*
  Atölye Elektronik - SESLİ RFID Kartlı Akıllı Kilit Kiti (AERFIDPS-SES)
  Yetkili kartta kilit açılır ve "Kapı açıldı, hoş geldiniz" denir;
  yetkisiz kartta "Erişim reddedildi" uyarısı verilir.

  Bağlantı (bağlantı şemasıyla aynı):
    RC522: SDA(SS) -> D10, SCK -> D13, MOSI -> D11, MISO -> D12, RST -> D9, 3.3V -> 3.3V (5V'a BAĞLAMAYIN), GND -> GND
    Servo sinyal -> D6, kırmızı -> 5V, kahverengi -> GND
    DFPlayer VCC -> 5V, GND -> GND
    Arduino D3 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> Arduino D2
    Hoparlör -> DFPlayer SPK_1 ve SPK_2

  Micro SD (FAT32) "mp3" klasörü: 0001 "Kapı açıldı, hoş geldiniz", 0002 "Erişim reddedildi",
    0003 "Kapı kilitlendi", 0004 "Kartınızı okutunuz"
  İLK KULLANIM: kartı okutun, Seri Port Ekranı'nda (9600) çıkan UID'yi yetkiliUID satırına yazın.
  Kütüphaneler: MFRC522, Servo, DFRobotDFPlayerMini
*/
#include <SPI.h>
#include <MFRC522.h>
#include <Servo.h>
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>

#define SS_PIN 10
#define RST_PIN 9
MFRC522 mfrc522(SS_PIN, RST_PIN);
Servo kilitServo;
SoftwareSerial mp3Seri(2, 3);                 // RX=D2 (DFPlayer TX), TX=D3 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;
const int SES_ACILDI = 1, SES_RED = 2, SES_KILITLENDI = 3, SES_HAZIR = 4;

byte yetkiliUID[4] = {0xDE, 0xAD, 0xBE, 0xEF};  // kendi kartınızın UID'si

bool kartEslesiyorMu() {
  if (mfrc522.uid.size != 4) return false;
  for (byte i = 0; i < 4; i++) if (mfrc522.uid.uidByte[i] != yetkiliUID[i]) return false;
  return true;
}

void setup() {
  Serial.begin(9600);
  SPI.begin();
  mfrc522.PCD_Init();
  kilitServo.attach(6);
  kilitServo.write(0);                        // kilitli
  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi - kilit sessiz calisir"));
  mp3.volume(SES);
  delay(200);
  mp3.playMp3Folder(SES_HAZIR);
  Serial.println(F("Kartinizi okutun..."));
}

void loop() {
  if (!mfrc522.PICC_IsNewCardPresent() || !mfrc522.PICC_ReadCardSerial()) return;

  Serial.print(F("Kart UID: {"));
  for (byte i = 0; i < mfrc522.uid.size; i++) {
    Serial.print(F("0x"));
    if (mfrc522.uid.uidByte[i] < 0x10) Serial.print('0');
    Serial.print(mfrc522.uid.uidByte[i], HEX);
    if (i < mfrc522.uid.size - 1) Serial.print(F(", "));
  }
  Serial.println('}');

  if (kartEslesiyorMu()) {
    Serial.println(F("Yetkili kart! Kilit aciliyor..."));
    kilitServo.write(90);
    mp3.playMp3Folder(SES_ACILDI);
    delay(4000);
    kilitServo.write(0);
    mp3.playMp3Folder(SES_KILITLENDI);
    delay(1500);
  } else {
    Serial.println(F("Yetkisiz kart!"));
    mp3.playMp3Folder(SES_RED);
    delay(2000);
  }
  mfrc522.PICC_HaltA();
  mfrc522.PCD_StopCrypto1();
}

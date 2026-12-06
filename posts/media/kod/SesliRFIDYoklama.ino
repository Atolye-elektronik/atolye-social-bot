/*
  Atölye Elektronik - SESLİ RFID Kartlı Geçiş ve Yoklama Kiti (AERFIDLCD-SES)
  Kart okutulunca hoparlörden "Hoş geldiniz, yoklamanız alındı" ya da "Kayıtsız kart" anonsu yapılır.
  Kayıtlı kart okutulunca LCD'de isim yazar, yeşil LED yanar, servo kilidi açar
  ve o kişinin "geldi" sayısı artar. Kayıtsız kartta kırmızı LED + 3 bip.

  İLK KULLANIM: kodu yükle, Seri Monitör'ü (9600) aç, kartları okut.
  Ekrana çıkan satırı (ör. {0xA1,0xB2,0xC3,0xD4}, "Ayse") aşağıdaki KARTLAR listesine yapıştır.

  Bağlantı:
    RC522: SDA->D10, SCK->D13, MOSI->D11, MISO->D12, RST->D9, 3.3V->3.3V (5V'a BAĞLAMA!), GND->GND
    LCD (I2C): SDA->A4, SCL->A5, VCC->5V, GND->GND
    Servo sinyal -> D6 ; Buzzer (+) -> D5 ; Yeşil LED -> 330R -> D3 ; Kırmızı LED -> 330R -> D4
    DFPlayer VCC -> 5V, GND -> GND ; Arduino D8 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> D7
    Hoparlör -> DFPlayer SPK_1 ve SPK_2
  Micro SD (FAT32) "mp3" klasörü: 0001 "Hoş geldiniz, yoklamanız alındı", 0002 "Kayıtsız kart, giriş reddedildi",
    0003 "Yoklama sistemi hazır, kartınızı okutunuz" (dosyalar kit sayfasında)
  Kütüphaneler: MFRC522, LiquidCrystal I2C, Servo, DFRobotDFPlayerMini
*/
#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <Servo.h>
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>

const int SS_PIN = 10, RST_PIN = 9;
const int SERVO_PIN = 6, BUZZER = 5, LED_YESIL = 3, LED_KIRMIZI = 4;
const int KILIT_KAPALI = 0, KILIT_ACIK = 90;

struct Kart { byte uid[4]; const char* isim; };
// --- Kendi kartlarını buraya ekle (Seri Monitör'den kopyala) ---
Kart KARTLAR[] = {
  {{0xDE, 0xAD, 0xBE, 0xEF}, "Ornek Ogrenci"},
};
const int KART_SAYISI = sizeof(KARTLAR) / sizeof(KARTLAR[0]);
int geldi[10];   // en fazla 10 kayıtlı kart için sayaç

MFRC522 rfid(SS_PIN, RST_PIN);
LiquidCrystal_I2C lcd(0x27, 16, 2);   // ekran boşsa 0x3F dene
Servo kilit;
SoftwareSerial mp3Seri(7, 8);   // RX=D7 (DFPlayer TX), TX=D8 (1k -> DFPlayer RX)
DFRobotDFPlayerMini mp3;
const int SES = 25;
const int SES_HOSGELDIN = 1, SES_KAYITSIZ = 2, SES_HAZIR = 3;

void bip(int adet, int sure) {
  for (int i = 0; i < adet; i++) {
    digitalWrite(BUZZER, HIGH); delay(sure);
    digitalWrite(BUZZER, LOW); delay(sure);
  }
}

void bekleEkrani() {
  lcd.clear();
  lcd.setCursor(0, 0); lcd.print("Kartinizi");
  lcd.setCursor(0, 1); lcd.print("okutunuz...");
}

int kartBul() {
  for (int i = 0; i < KART_SAYISI; i++) {
    bool ayni = true;
    for (int b = 0; b < 4; b++) if (rfid.uid.uidByte[b] != KARTLAR[i].uid[b]) ayni = false;
    if (ayni) return i;
  }
  return -1;
}

void uidYaz() {
  Serial.print("{{");
  for (byte i = 0; i < 4; i++) {
    Serial.print("0x");
    if (rfid.uid.uidByte[i] < 0x10) Serial.print("0");
    Serial.print(rfid.uid.uidByte[i], HEX);
    if (i < 3) Serial.print(", ");
  }
  Serial.println("}, \"Isim\"},");
}

void setup() {
  pinMode(BUZZER, OUTPUT);
  pinMode(LED_YESIL, OUTPUT);
  pinMode(LED_KIRMIZI, OUTPUT);
  Serial.begin(9600);
  SPI.begin();
  rfid.PCD_Init();
  kilit.attach(SERVO_PIN);
  kilit.write(KILIT_KAPALI);
  lcd.init();
  lcd.backlight();
  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi (kablo / SD kart?)"));
  mp3.volume(SES);
  delay(200);
  mp3.playMp3Folder(SES_HAZIR);
  bekleEkrani();
  Serial.println("Kart okutun; UID asagida yazilir:");
}

void loop() {
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;

  uidYaz();
  int k = kartBul();
  lcd.clear();
  if (k >= 0) {
    if (k < 10) geldi[k]++;
    lcd.setCursor(0, 0); lcd.print("Hosgeldin");
    lcd.setCursor(0, 1); lcd.print(KARTLAR[k].isim);
    digitalWrite(LED_YESIL, HIGH);
    bip(1, 120);
    mp3.playMp3Folder(SES_HOSGELDIN);
    kilit.write(KILIT_ACIK);
    Serial.print(KARTLAR[k].isim);
    Serial.print(" geldi. Toplam: ");
    Serial.println(k < 10 ? geldi[k] : 0);
    delay(3000);
    kilit.write(KILIT_KAPALI);
    digitalWrite(LED_YESIL, LOW);
  } else {
    lcd.setCursor(0, 0); lcd.print("Yetkisiz kart!");
    lcd.setCursor(0, 1); lcd.print("Giris reddedildi");
    digitalWrite(LED_KIRMIZI, HIGH);
    bip(1, 100);
    mp3.playMp3Folder(SES_KAYITSIZ);
    delay(2500);
    digitalWrite(LED_KIRMIZI, LOW);
  }
  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();
  bekleEkrani();
}

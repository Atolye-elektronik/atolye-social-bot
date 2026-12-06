/*
  Atölye Elektronik - SESLİ Dijital Saat & Takvim Kiti (AERTCPS-SES)
  LCD'de saat ve tarih gösterir; her saat başı saati sesli söyler.
  Seri Port Ekranı'ndan "s" gönderirseniz o anki saati hemen söyler.

  Bağlantı (bağlantı şemasıyla aynı):
    DS1302: DAT -> D4, CLK -> D5, RST -> D2 ; LCD (I2C): SDA -> A4, SCL -> A5 ; 5V / GND ortak
    DFPlayer VCC -> 5V, GND -> GND
    Arduino D11 -> 1 kOhm direnç -> DFPlayer RX ; DFPlayer TX -> Arduino D10
    Hoparlör -> DFPlayer SPK_1 ve SPK_2

  Micro SD (FAT32) "mp3" klasörü: 0001.mp3 = "Saat sıfır" ... 0024.mp3 = "Saat yirmi üç",
    0025.mp3 = "Saat sistemi hazır". Dosyalar kit sayfasında hazır.
  Kütüphaneler: Rtc by Makuna, LiquidCrystal I2C, DFRobotDFPlayerMini
*/
#include <ThreeWire.h>
#include <RtcDS1302.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <SoftwareSerial.h>
#include <DFRobotDFPlayerMini.h>

ThreeWire myWire(4, 5, 2);                    // DAT, CLK, RST
RtcDS1302<ThreeWire> Rtc(myWire);
LiquidCrystal_I2C lcd(0x27, 16, 2);           // ekran boşsa 0x3F deneyin
SoftwareSerial mp3Seri(10, 11);
DFRobotDFPlayerMini mp3;
const int SES = 22;
const int SES_HAZIR = 25;
int sonSoylenenSaat = -1;

void saatiSoyle(int saat) { mp3.playMp3Folder(saat + 1); }   // 0 -> 0001.mp3

void setup() {
  Serial.begin(9600);
  lcd.init(); lcd.backlight();
  Rtc.Begin();
  RtcDateTime derleme = RtcDateTime(__DATE__, __TIME__);
  if (Rtc.GetIsWriteProtected()) Rtc.SetIsWriteProtected(false);
  if (!Rtc.GetIsRunning()) Rtc.SetIsRunning(true);
  if (!Rtc.IsDateTimeValid() || Rtc.GetDateTime() < derleme) Rtc.SetDateTime(derleme);

  mp3Seri.begin(9600);
  if (!mp3.begin(mp3Seri)) Serial.println(F("UYARI: DFPlayer bulunamadi - saat sessiz calisir"));
  mp3.volume(SES);
  delay(200);
  mp3.playMp3Folder(SES_HAZIR);
  sonSoylenenSaat = Rtc.GetDateTime().Hour();  // açılışta tekrar söylemesin
}

void loop() {
  RtcDateTime simdi = Rtc.GetDateTime();
  char satir[17];
  if (!Rtc.IsDateTimeValid()) {
    lcd.setCursor(0, 0); lcd.print("RTC okunamadi!  ");
    lcd.setCursor(0, 1); lcd.print("Kablo/pil bakin ");
    delay(1000);
    return;
  }
  snprintf(satir, sizeof(satir), "%02d:%02d:%02d        ", (int)simdi.Hour(), (int)simdi.Minute(), (int)simdi.Second());
  lcd.setCursor(0, 0); lcd.print(satir);
  snprintf(satir, sizeof(satir), "%02d/%02d/%04d      ", (int)simdi.Day(), (int)simdi.Month(), (int)simdi.Year());
  lcd.setCursor(0, 1); lcd.print(satir);

  if (simdi.Minute() == 0 && simdi.Hour() != sonSoylenenSaat) {   // saat başı anonsu
    saatiSoyle(simdi.Hour());
    sonSoylenenSaat = simdi.Hour();
  }
  if (Serial.available() && Serial.read() == 's') saatiSoyle(simdi.Hour());
  delay(500);
}

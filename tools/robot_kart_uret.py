# -*- coding: utf-8 -*-
# 20.12: robot kartlari + ESP kapaklari. Sasi kucuk resminde pil yuvasi YOK (yuva ayri satirda).
import sys,os,asyncio,json,re
E='D:/Masaustu/ESP32-SETLERI/arac'; P2='D:/Masaustu/YENI-KITLER-22KASIM/arac/parca/'
sys.path.insert(0,E)
import gen_esp as g
from PIL import Image,ImageDraw
g.OUT=os.path.abspath('yeni')
def sil(kaynak,kutu):
    im=Image.open(kaynak).convert('RGB'); ImageDraw.Draw(im).rectangle(kutu,fill='white'); return im
BOS={'sasi2bos':sil(P2+'sasi2wd.img',(1240,470,1500,744)),'sasi4bos':sil(P2+'sasi4wd.img',(745,170,1180,292))}
_r=g.resim
def resim(k):
    if k in BOS: return g.kirp(BOS[k].copy())
    if k in('sasi2aa',): return g.kirp(Image.open(P2+'sasi2wd.img').convert('RGB'))
    if k in('srsg',): return g.kirp(Image.open(P2+'srsg.img').convert('RGB'))
    if k=='l298n': return g.kirp(Image.open(P2+'l298n.img').convert('RGB'))
    return _r(k)
g.resim=resim
g.AD.update({
 'sasi2bos':('2WD Robot Araba Kiti','Demonte gövde · 2 DC motor · teker · sarhoş teker'),
 'sasi4bos':('4WD Robot Araba Kiti','2 kat gövde · 4 DC motor · 4 teker · anahtar'),
 'sasi2aa':('2WD Robot Araba Kiti',"Demonte gövde · 2 DC motor · teker · 4'lü AA yuva"),
 'py18650':("18650 Pil Yuvası (2'li)",'Kablolu · piller dahil değildir'),
 'l298n':('L298N Motor Sürücü','Çift DC motor kontrolü'),
 'irkmnd':('IR Kumanda Seti','17 tuşlu kumanda + alıcı'),
 'srsg':('HC-SR04 + SG90 Servo + Tutucu','Engeli gören dönen kafa · sensör tutucu dahil'),
 'cizgi4':('4 Kanal Çizgi İzleme Sensörü','Kontrol kartı + 4 prob + kablolar'),
 'bb170y':('Mini Breadboard','170 delikli · 5V/GND dağıtımı'),
 'jumperde':('Dişi-Erkek Jumper Kablo',"40'lı · modül bağlantıları"),
})
J=['bb170y','jumperde','jumperee']; U=['uno','l298n']
L2=['sasi2bos','py18650']; L4=['sasi4bos','py18650']; A=['sasi2aa']
def K(b,s,f,k): return dict(baslik=b,slogan=s,alt=f,kalem=[(x,1) for x in k])
D={
'AE4WD3IN1-LI':K("4WD 3'ü 1 Arada Robot Araba Kiti","Bluetooth + IR Kumanda + Engelden Kaçan · 4 motorlu · 18650 yuvalı","Tek gövdeyle 3 proje · kod desteği bizden",L4+U+['hc06','irkmnd','srsg']+J),
'AE4WDIRRAK-LI':K("4WD IR Kumandalı Robot Araba Kiti","Kumandayla kontrol · Tam set · 4 motorlu · 18650 yuvalı","Kutudan çıkar, kur, kumandayla sür · kod desteği bizden",L4+U+['irkmnd','bb170y','jumperde']),
'AE4WD4IN1-LI':K("4WD 4'ü 1 Arada Robot Araba Kiti","Bluetooth + IR + Engelden Kaçan + Çizgi İzleyen · 4 motorlu · 18650 yuvalı","Tek gövdeyle 4 proje · kod desteği bizden",L4+U+['hc06','irkmnd','srsg','cizgi4']+J),
'AE4WDEKRBT-LI':K("4WD Engelden Kaçan Robot Araba Kiti","HC-SR04 + Servo ile otonom · 4 motorlu · 18650 yuvalı","Kur, aç, engelleri kendisi aşsın · kod desteği bizden",L4+U+['srsg']+J),
'AE4WDCIZGI-LI':K("4WD Çizgi İzleyen Robot Araba Kiti","Siyah çizgiyi kendi takip eder · 4 motorlu · 18650 yuvalı","Kutudan çıkar, kur, piste bırak · kod desteği bizden",L4+U+['cizgi4']+J),
'AE4WDHC06-LI':K("4WD Bluetooth Kontrollü Robot Kiti","Telefon uygulamasıyla kontrol · Tam set · 4 motorlu · 18650 yuvalı","Kutudan çıkar, kur, telefondan sür · kod desteği bizden",L4+U+['hc06','bb170y','jumperde']),
'AE4IN1ROBOT-LI':K("4'ü 1 Arada Robot Araba Kiti","Bluetooth + IR + Engelden Kaçan + Çizgi İzleyen · 2WD · 18650 yuvalı","Tek gövdeyle 4 proje · kod desteği bizden",L2+U+['hc06','irkmnd','srsg','cizgi4']+J),
'AE4IN1ROBOT':K("4'ü 1 Arada Robot Araba Kiti","Bluetooth + IR + Engelden Kaçan + Çizgi İzleyen · 2WD","Tek gövdeyle 4 proje · kod desteği bizden",A+U+['hc06','irkmnd','srsg','cizgi4']+J),
'AE3IN1ROBOT-LI':K("3'ü 1 Arada Robot Araba Kiti","Bluetooth + IR Kumanda + Engelden Kaçan · 2WD · 18650 yuvalı","Tek gövdeyle 3 proje · kod desteği bizden",L2+U+['hc06','irkmnd','srsg']+J),
'AE3IN1ROBOT':K("3'ü 1 Arada Robot Araba Kiti","Bluetooth + IR Kumanda + Engelden Kaçan · 2WD","Tek gövdeyle 3 proje · kod desteği bizden",A+U+['hc06','irkmnd','srsg']+J),
'AECIZGIRBT-LI':K("Çizgi İzleyen Robot Araba Kiti","Siyah çizgiyi kendi takip eder · 2WD · 18650 yuvalı","Kutudan çıkar, kur, çizgiye bırak · kod desteği bizden",L2+['cizgi4']+U+J),
'AECIZGIRBT':K("Çizgi İzleyen Robot Araba Kiti","Siyah çizgiyi kendi takip eder · Tam set · 2WD","Kutudan çıkar, kur, çizgiye bırak · kod desteği bizden",A+['cizgi4']+U+J),
'AE2WDEKRBT-LI':K("Engelden Kaçan Robot Araba Kiti","HC-SR04 + Servo ile otonom · 2WD · 18650 yuvalı","Kur, aç, engelleri kendisi aşsın · kod desteği bizden",L2+U+['srsg']+J),
'AE2WDEKRBT':K("Engelden Kaçan Robot Araba Kiti","HC-SR04 + Servo ile otonom · 2WD · 4'lü AA pil yuvalı","Kur, aç, engelleri kendisi aşsın · kod desteği bizden",A+U+['srsg']+J),
'AEIRRAK-LI':K("IR Kumandalı Robot Araba Kiti","Kumandayla kontrol · Tam set · 2WD · 18650 yuvalı","Kutudan çıkar, kur, kumandayla sür · kod desteği bizden",L2+U+['irkmnd','bb170y','jumperde']),
'AEHC06RAK-LI':K("Bluetooth Kontrollü Robot Kiti","Telefon uygulamasıyla kontrol · Tam set · 2WD · 18650 yuvalı","Kutudan çıkar, kur, telefondan sür · kod desteği bizden",L2+U+['hc06','bb170y','jumperde']),
'AET2WDRBT-LI':K("2WD Robot Araba Kiti - 18650","Demonte robot gövdesi · 18650 yuva · mini breadboard","Kendi robotunu kur · Arduino / ESP32 uyumlu",L2+['bb170y']),
}
import PIL
# kapaklar
for kod,bos in(('AEESP4WD-LI','sasi4bos'),('AEESP2WD-LI','sasi2bos')):
    k=g.KITLER[kod]; k['ana']=bos; k['kalem'][0]=(bos,1)
    g.kapak(kod,k)
    im=Image.open(f'yeni/{kod}-kapak.png').convert('RGB'); t=Image.new('RGB',(1200,1800),'white'); r=im.resize((1200,800),Image.LANCZOS); t.paste(r,(0,500)); t.save(f'yeni/{kod}-kapak-ty.jpg',quality=93)
    c=Image.new('RGB',(1800,1800),'white'); c.paste(im,(0,300)); c.save(f'yeni/{kod}-kapak-kare.jpg',quality=93)
ESPAD={'sasi2bos':('2WD Robot Şasisi','2 motor + 2 tekerlek + sarhoş teker + gövde'),'sasi4bos':('4WD Robot Şasisi','4 motor + 4 tekerlek + gövde'),'jumperde':('Dişi-Erkek Jumper Kablo',"40'lı · ESP32 ↔ breadboard"),'r10k':('10 kΩ Direnç','Sinyal direnci')}
async def main():
    g.KITLER.update(D); await g.icerikler(list(D))
    for kod,a in(('AEESP4WD-LI','4 motoru sürer · 5V çıkışlı'),('AEESP2WD-LI','2 motoru sürer · 5V çıkışlı')):
        g.AD.update(ESPAD); g.AD['l298n']=('L298N Motor Sürücü',a); await g.icerikler([kod])
asyncio.run(main())

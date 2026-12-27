# -*- coding: utf-8 -*-
# 27.12 "Videolu Kurulum" ürün görseli — r3d ham kareleri (filigransız), URL/QR/logo yok → tüm pazaryerleri.
import glob, random, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
R='D:/Masaustu/ROBOT-KURULUM-20ARALIK/viral/cikti/r3d/'
F='D:/Masaustu/atolye-temiz/assets/fonts/'
OUT='D:/Masaustu/VIDEOLU-KURULUM-KART/cikti'; os.makedirs(OUT,exist_ok=True)
def f(w,s): return ImageFont.truetype(F+f'Montserrat-{w}.ttf',s)
NAVY1,NAVY2=(9,24,48),(18,46,86); GOLD=(232,186,88); ORANGE=(242,122,26); WHITE=(255,255,255)
def kare(d,p): fs=sorted(glob.glob(R+d+'/*.jpg')); return Image.open(fs[min(len(fs)-1,int(len(fs)*p))]).convert('RGB')
def zemin(W,H,seed=3):
    im=Image.new('RGB',(W,H)); px=ImageDraw.Draw(im)
    for y in range(H):
        t=y/H; px.line([(0,y),(W,y)],fill=tuple(int(NAVY1[i]*(1-t)+NAVY2[i]*t) for i in range(3)))
    random.seed(seed); d=ImageDraw.Draw(im,'RGBA')
    for _ in range(26):
        x,y=random.randint(0,W),random.randint(0,H); pts=[(x,y)]
        for _ in range(3):
            if random.random()<.5: x+=random.choice([-1,1])*random.randint(60,220)
            else: y+=random.choice([-1,1])*random.randint(60,220)
            pts.append((x,y))
        d.line(pts,fill=(90,140,210,38),width=3); d.ellipse([x-6,y-6,x+6,y+6],outline=(90,140,210,60),width=3)
    return im
def yuvarlak(im,r):
    m=Image.new('L',im.size,0); ImageDraw.Draw(m).rounded_rectangle([0,0,*im.size],r,fill=255); return m
def yerlestir(c,img,box,r=28,golge=True):
    x0,y0,x1,y1=box; w,h=x1-x0,y1-y0
    if golge:
        g=Image.new('RGBA',c.size,(0,0,0,0)); ImageDraw.Draw(g).rounded_rectangle([x0+6,y0+14,x1+6,y1+14],r,fill=(0,0,0,120))
        g=g.filter(ImageFilter.GaussianBlur(16)); c.paste(g,(0,0),g)
    img=img.resize((w,h),Image.LANCZOS); c.paste(img,(x0,y0),yuvarlak(img,r))
    ImageDraw.Draw(c).rounded_rectangle(box,r,outline=(255,255,255),width=4)
def etiket_y(img):
    import numpy as np
    a=np.asarray(img.resize((270,480))).astype(int); m=(a[...,0]>215)&(a[...,1]>185)&(a[...,2]<120)
    ys=np.nonzero(m)[0]; return (np.median(ys)/480+0.06) if len(ys)>40 else 0.40
def kirp(img,cy,oran):  # portre kareden yatay kesit, cy merkez (0-1)
    W,H=img.size; h=int(W/oran); y=int(H*cy-h/2); y=max(0,min(H-h,y)); return img.crop((0,y,W,y+h))
def play(c,cx,cy,r):
    d=ImageDraw.Draw(c,'RGBA'); d.ellipse([cx-r-10,cy-r-10,cx+r+10,cy+r+10],fill=(255,255,255,70))
    d.ellipse([cx-r,cy-r,cx+r,cy+r],fill=ORANGE+(255,))
    d.polygon([(cx-r*.32,cy-r*.45),(cx-r*.32,cy+r*.45),(cx+r*.5,cy)],fill=WHITE)
def pil(c,xy,metin,fnt,fill=(20,44,82),txt=WHITE,ol=GOLD,pad=(26,12)):
    d=ImageDraw.Draw(c); b=d.textbbox((0,0),metin,font=fnt); w,h=b[2]-b[0],b[3]-b[1]
    x,y=xy; box=[x,y,x+w+2*pad[0],y+h+2*pad[1]]; d.rounded_rectangle(box,(box[3]-box[1])//2,fill=fill,outline=ol,width=3)
    d.text((x+pad[0]-b[0],y+pad[1]-b[1]),metin,font=fnt,fill=txt); return box
def ortala(d,y,metin,fnt,fill,W):
    b=d.textbbox((0,0),metin,font=fnt); d.text(((W-(b[2]-b[0]))//2-b[0],y),metin,font=fnt,fill=fill); return b[3]-b[1]

def kart(ad,hero,k1,k2,alt='Montaj · Kablolama · Kod yükleme'):
    W=H=1500; c=zemin(W,H); d=ImageDraw.Draw(c)
    ortala(d,70,'VİDEOLU KURULUM',f('ExtraBold',112),WHITE,W)
    d.rounded_rectangle([W//2-90,206,W//2+90,214],4,fill=GOLD)
    ortala(d,240,'Her adım Türkçe anlatımlı videoda',f('SemiBold',46),(205,220,240),W)
    # büyük video karesi
    B=(80,330,1420,1000); yerlestir(c,hero,B)
    ov=Image.new('RGBA',c.size,(0,0,0,0)); od=ImageDraw.Draw(ov)
    for i in range(140): od.line([(B[0]+4,B[3]-i),(B[2]-4,B[3]-i)],fill=(0,0,0,int(150*(1-i/140))))
    c.paste(ov,(0,0),ov); d=ImageDraw.Draw(c,'RGBA')
    play(c,(B[0]+B[2])//2,(B[1]+B[3])//2-10,78)
    d.rounded_rectangle([B[0]+40,B[3]-46,B[2]-40,B[3]-36],5,fill=(255,255,255,90))
    d.rounded_rectangle([B[0]+40,B[3]-46,B[0]+40+int((B[2]-B[0]-80)*.38),B[3]-36],5,fill=ORANGE)
    d.ellipse([B[0]+40+int((B[2]-B[0]-80)*.38)-13,B[3]-54,B[0]+40+int((B[2]-B[0]-80)*.38)+13,B[3]-28],fill=WHITE)
    # iki küçük kare
    S1=(80,1040,735,1340); S2=(765,1040,1420,1340)
    yerlestir(c,k1,S1,24); yerlestir(c,k2,S2,24)
    fe=f('Bold',34) if os.path.exists(F+'Montserrat-Bold.ttf') else f('SemiBold',34)
    pil(c,(S1[0]+22,S1[3]-78),'Kablo kablo bağlantı',fe)
    pil(c,(S2[0]+22,S2[3]-78),'Pin pin etiketli',fe)
    # alt şerit
    fa2=f('SemiBold',38); d=ImageDraw.Draw(c)
    parca=['Türkçe anlatım','Montaj','Kablolama','Kod yükleme']
    ws=[d.textbbox((0,0),p,font=fa2)[2]-d.textbbox((0,0),p,font=fa2)[0]+66+28 for p in parca]
    gap=(W-160-sum(ws))/(len(parca)-1); x=80
    for p,w in zip(parca,ws):
        b=d.textbbox((0,0),p,font=fa2); box=[int(x),1385,int(x)+w,1385+(b[3]-b[1])+30]
        d.rounded_rectangle(box,(box[3]-box[1])//2,fill=(20,44,82),outline=GOLD,width=3)
        d.text((box[0]+66-b[0],box[1]+15-b[1]),p,font=fa2,fill=WHITE)
        my=(box[1]+box[3])//2; d.line([(box[0]+24,my),(box[0]+34,my+10),(box[0]+50,my-10)],fill=GOLD,width=6,joint='curve')
        x+=w+gap
    c.save(f'{OUT}/{ad}-video.jpg',quality=92)
    # TY 2:3 sürümü (1200x1800), lacivert dolgu
    t=zemin(1200,1800,seed=7); t.paste(c.resize((1200,1200),Image.LANCZOS),(0,300)); t.save(f'{OUT}/{ad}-video-ty.jpg',quality=92)

M=lambda s:kare(s,0.999)
ROB={ # sku: (hero_kaynak, (kablo,p1,p2))
'AE2WDEKRBT-LI':('montaj-engel',('kablo-engel-2',.8,.9)),
'AE2WDEKRBT':(('montaj-engel',.3),('kablo-engel-2',.8,.9)),
'AEIRRAK-LI':('montaj-ir',('kablo-ir-2',.5,.8)),
'AECIZGIRBT-LI':('montaj-cizgi',('kablo-cizgi-2',.6,.9)),
'AECIZGIRBT':(('montaj-engel',.3),('kablo-cizgi-2',.6,.9)),
'AEHC06RAK':(('montaj-engel',.3),('kablo-bt-2',.6,.8)),
'AEIRRAK':(('montaj-engel',.3),('kablo-ir-2',.5,.8)),
'AEHC06RAK-LI':('montaj-bt',('kablo-bt-2',.6,.8)),
'AE3IN1ROBOT-LI':('montaj-3u1',('kablo-3u1-2',.8,.97)),
'AE3IN1ROBOT':(('montaj-engel',.3),('kablo-3u1-2',.8,.97)),
'AE4IN1ROBOT-LI':(('montaj-engel',.3),('kablo-4u1-2',.8,.9)),
'AE4IN1ROBOT':(('montaj-engel',.3),('kablo-4u1-2',.8,.9)),
'AE4WDEKRBT-LI':('montaj-engel-4',('kablo-engel-4',.2,.97)),
'AE4WDIRRAK-LI':('montaj-ir-4',('kablo-ir-4',.9,.97)),
'AE4WDCIZGI-LI':('montaj-cizgi-4',('kablo-cizgi-4',.5,.6)),
'AE4WDHC06-LI':('montaj-bt-4',('kablo-bt-4',.2,.8)),
'AE4WD3IN1-LI':('montaj-3u1-4',('kablo-3u1-4',.35,.5)),
'AE4WD4IN1-LI':('montaj-4u1',('kablo-4u1-4',.8,.9)),
'AEESP2WD-LI':(('montaj-engel',.3),('kablo-wifi-2',.6,.9)),
'AEESP4WD-LI':(('montaj-engel-4',.24),('kablo-wifi-4',.7,.97)),
}
if __name__=='__main__' and sys.argv[1:2]!=['proje']:
    sec=sys.argv[1:] or list(ROB)
    for sku in sec:
        h,(kb,p1,p2)=ROB[sku]
        if isinstance(h,str): hero=kirp(M(h),0.5,1.9)
        else: hero=kirp(kare(*h),0.5,1.9)
        kart(sku,hero,kirp(a:=kare(kb,p1),etiket_y(a),2.18),kirp(b:=kare(kb,p2),etiket_y(b),2.18)); print(sku)

# 27.12 hazır proje kitleri (sesli dahil) + ESP32 projeleri: hero = proje-<k> son karesi, kablo = pkablo-<k>
PROJE={'AEPARKPS':'park','AERADARPS':'radar','AETRAFIKPS':'trafik','AEHSPS':'alarm','AEFANPS':'fan','AESTEPPS':'step',
'AERFIDPS':'kilit','AERFIDLCD':'yoklama','AEBTEVPS':'ev','AEESPEVPS':'esp-ev','AEESPHAVAPS':'esp-hava','AEGUNESPS':'gunes',
'AEDFPUNOSET':'mp3','AEDHT11PS':'nem','AERTCPS':'saat','AEPARKPS-SES':'s-park','AERADARPS-SES':'s-radar',
'AETRAFIKPS-SES':'s-trafik','AEHSPS-SES':'s-alarm','AERFIDPS-SES':'s-kilit','AERFIDLCD-SES':'s-yoklama',
'AEBTEVPS-SES':'s-ev','AERTCPS-SES':'s-saat'}
def etiketli(d):
    """kablo karelerinden sarı etiketi en belirgin iki kare (biri ilk yarı, biri ikinci yarı)"""
    import numpy as np
    fs=sorted(glob.glob(R+d+'/*.jpg')); n=len(fs); sk=[]
    for i in range(int(n*.15),n,max(1,n//60)):
        a=np.asarray(Image.open(fs[i]).resize((135,240))).astype(int)
        m=int(((a[...,0]>215)&(a[...,1]>185)&(a[...,2]<120)).sum()); sk.append((m if 300<m<6000 else 0,i))
    y1=max(x for x in sk if x[1]<n*.6); y2=max(x for x in sk if x[1]>=n*.6)
    return Image.open(fs[y1[1]]).convert('RGB'),Image.open(fs[y2[1]]).convert('RGB')
def proje_kart(sku, hp=0.999):
    k=PROJE[sku]; hero=kirp(kare('proje-'+k,hp),0.5,1.9)
    a,b=etiketli('pkablo-'+k)
    kart(sku,hero,kirp(a,etiket_y(a),2.18),kirp(b,etiket_y(b),2.18))

if __name__=='__main__' and sys.argv[1:2]==['proje']:
    for sku in (sys.argv[2:] or list(PROJE)): proje_kart(sku); print(sku)

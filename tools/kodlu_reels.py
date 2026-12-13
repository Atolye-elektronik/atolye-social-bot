# -*- coding: utf-8 -*-
"""Kodlu proje reels'i ("Arduino Proje · NN" dizisi) — BlueGrays tarzı, kendi ürünümüzle.

Sahneler: kanca (gerçek çekim) → Gerekenler (montaj + çipler) → Bağlantı (şema SVG'si, kablolar sırayla çizilir)
→ Kod (satırlar yazılır, kilit satır vurgulanır) → Sonuç (gerçek çekim + ölçüm rozetleri) → son kart (ürün, fiyat, CTA).
Kurallar: AI görsel yok (şema kodla çizilir, çekim bizim), logo her sahnede, müzik −14 LUFS, kit içeriği ürün metninden.

Kullanım:  python tools/kodlu_reels.py 02            # content/kodlu_reels.json'daki bölümü üretir
           python tools/kodlu_reels.py 02 --test     # yalnız 8 test karesi (kontrol için)
Çıktı:     posts/media/video-proje/kodlu-NN-<slug>.mp4  (+ --post ile posts/<tarih>-video-kodlu-NN-<slug>.md)
Ağır geçici dosyalar D:/Masaustu/URUN-VIDEOLARI/reel-uretici/tmp altında (C diski dolmasın).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import sema_uret  # noqa: E402

TMP = Path("D:/Masaustu/URUN-VIDEOLARI/reel-uretici/tmp")
FPS = 30
DUR = 29.0
MUZIK = ROOT / "content" / "muzik"
RENK2AD = {v.lower(): k for k, v in sema_uret.RENK.items()}
TEMEL = ["red", "blk"]          # güç hattı en sona


UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}


def indir(url: str) -> bytes:
    """Shopify mağaza uç noktaları urllib'i 429 ile kesiyor; curl sorunsuz."""
    r = subprocess.run(["curl", "-sfL", "--retry", "3", "-A", UA["User-Agent"], url], capture_output=True, check=True)
    return r.stdout


def canli_fiyat(handle: str):
    d = json.loads(indir(f"https://atolyeelektronik.com/products/{handle}.js"))
    tl = d["price"] / 100
    return f"{tl:,.0f}".replace(",", ".") + " TL", d


def kareler(kaynak: str, kirp_y: int, t0: float, sure: float, hedef: Path, cx: float = 0.5) -> list[str]:
    """Çekimden sahne kutusuna kare üretir. Dikey (9:16) kaynak: 1080x740 bant (kirp_y'den).
    Yatay kaynak: 1080x972'ye ölçekle, cx (0-1) yatay odak. Fotoğraf (jpg/png): tek kare."""
    hedef.mkdir(parents=True, exist_ok=True)
    for f in hedef.glob("*.jpg"):
        f.unlink()
    if kaynak.lower().endswith((".jpg", ".jpeg", ".png")):
        from PIL import Image, ImageOps
        ImageOps.fit(Image.open(kaynak).convert("RGB"), (1080, 972), centering=(cx, 0.5)).save(hedef / "0001.jpg", quality=92)
    else:
        wh = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                             "-of", "csv=p=0", kaynak], capture_output=True, text=True, check=True).stdout.strip().split(",")
        w, h = int(wh[0]), int(wh[1])
        vf = (f"scale=-2:972,crop=1080:972:(iw-1080)*{cx}:0,fps={FPS}" if w > h
              else f"scale=1080:-2,crop=1080:740:0:{kirp_y},fps={FPS}")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t0), "-t", str(sure), "-i", kaynak,
                        "-vf", vf, "-q:v", "3", str(hedef / "%04d.jpg")], check=True)
    return sorted(f"{hedef.name}/{x.name}" for x in hedef.glob("*.jpg"))


HTML = r"""<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#0d1830;--sari:#ffc83d;--beyaz:#f4f7fc;--gri:#9fb0cc;--teal:#33c3b6}
body{width:1080px;height:1920px;overflow:hidden;background:var(--bg);font-family:'Segoe UI',Arial,sans-serif;color:var(--beyaz)}
#bg{position:absolute;inset:0;background:radial-gradient(1200px 900px at 50% 38%,#1a2f5e 0%,var(--bg) 70%)}
#dots{position:absolute;inset:0;background-image:radial-gradient(#2a3f6c 1.6px,transparent 1.7px);background-size:36px 36px;opacity:.55}
#ust{position:absolute;left:60px;right:60px;top:70px;display:flex;align-items:center;gap:22px}
.pill{border:3px solid var(--teal);color:var(--teal);border-radius:40px;padding:8px 24px;font-weight:800;font-size:30px;letter-spacing:3px}
.zor{display:flex;align-items:center;gap:8px;font-weight:800;font-size:28px;color:var(--sari);letter-spacing:2px}
.zor i{display:inline-block;width:12px;height:30px;border-radius:3px;background:var(--sari)}.zor i.b{background:#3a4c72}
#logo{position:absolute;right:52px;top:44px;width:132px;height:132px;border-radius:50%;opacity:.95}
#baslik{position:absolute;left:60px;right:60px;top:190px;font-weight:900;font-size:96px;line-height:1.04;letter-spacing:-1px;text-wrap:balance}
#baslik em{font-style:normal;color:var(--sari)}
#sahne{position:absolute;left:40px;right:40px;top:470px;height:900px;border-radius:34px;overflow:hidden;background:#000;box-shadow:0 30px 80px rgba(0,0,0,.45)}
#sahne img.vid{width:100%;height:100%;object-fit:cover}
#sema{position:absolute;inset:0;background:#f7f9fc;padding:20px}
#kod{position:absolute;inset:0;background:#0a1222;padding:34px 30px;font-family:Consolas,'Cascadia Mono',monospace;font-size:__KODFONT__px;line-height:1.62}
#kod .bar{display:flex;gap:12px;align-items:center;margin-bottom:22px;color:#7f8fb0;font-size:26px}
#kod .bar b{width:18px;height:18px;border-radius:50%;display:inline-block}
#kod .ln{white-space:pre;color:#e6ecf7;position:relative;padding-left:62px}
#kod .ln::before{content:attr(data-n);position:absolute;left:0;width:44px;text-align:right;color:#3d4d6e}
.kw{color:#ff7a90}.ty{color:#56d4c8}.fn{color:#ffd166}
#vurgu{position:absolute;left:18px;right:18px;height:56px;border:4px solid var(--sari);border-radius:12px;background:rgba(255,200,61,.10);opacity:0}
#cip{position:absolute;left:24px;right:24px;bottom:24px;display:flex;flex-wrap:wrap;gap:12px}
#cip span{background:rgba(10,18,34,.82);border:2px solid var(--teal);border-radius:30px;padding:10px 22px;font-weight:700;font-size:31px}
#olcum{position:absolute;right:26px;top:26px;display:flex;flex-direction:column;gap:12px;align-items:flex-end}
#olcum span{background:var(--sari);color:#14213d;font-weight:900;font-size:46px;border-radius:18px;padding:8px 24px}
#alt{position:absolute;left:60px;right:60px;top:1420px;font-weight:800;font-size:58px;line-height:1.18;text-wrap:balance}
#alt .w{opacity:.28}#alt .w.on{opacity:1}#alt .w.now{color:var(--sari)}
#son{position:absolute;inset:0;background:var(--bg);display:none}
#son .kart{position:absolute;left:60px;right:60px;top:300px;background:#fff;border-radius:34px;padding:30px;color:#14213d}
#son .kart img{width:100%;height:520px;object-fit:contain}
#son h2{font-size:54px;font-weight:900;line-height:1.08;margin-top:10px;text-wrap:balance}
#son .fiyat{font-size:96px;font-weight:900;color:#c8102e;margin-top:8px}
#son ul{list-style:none;margin-top:12px;font-size:36px;font-weight:600;color:#33415c}
#son li::before{content:"✓  ";color:#1a9e9a;font-weight:900}
#cta{position:absolute;left:60px;right:60px;top:1490px;background:var(--sari);color:#14213d;border-radius:30px;padding:30px 20px;text-align:center;font-weight:900;font-size:50px;line-height:1.12}
#cta small{display:block;font-size:32px;font-weight:700;margin-top:8px}
#son .ust2{position:absolute;left:60px;top:200px;font-size:44px;font-weight:800;color:var(--sari)}
#site{position:absolute;left:0;right:0;top:1740px;text-align:center;font-size:34px;font-weight:700;color:var(--gri)}
</style></head><body>
<div id="bg"></div><div id="dots"></div>
<div id="ust"><span class="pill">ARDUINO PROJE · __NO__</span><span class="zor">__ZOR__&nbsp;__ZORAD__</span></div>
<img id="logo" src="logo.png">
<div id="baslik"></div>
<div id="sahne"><img class="vid" id="vid"><div id="sema">__SVG__</div>
 <div id="kod"><div class="bar"><b style="background:#ff5f57"></b><b style="background:#febc2e"></b><b style="background:#28c840"></b>&nbsp; __INO__ — kodun özü</div><div id="satirlar"></div><div id="vurgu"></div></div>
 <div id="cip"></div><div id="olcum"></div></div>
<div id="alt"></div>
<div id="son"><div class="ust2">Bu kiti kutudan çıkar, aynısını kur:</div>
 <div class="kart"><img src="urun.png"><h2>__URUN__</h2><div class="fiyat">__FIYAT__</div><ul>__MADDE__</ul></div>
 <div id="cta">SATIN ALMAK İÇİN<br>PROFİLDEKİ LİNKE TIKLA<small>Kaydet, hafta sonu kurarsın</small></div>
 <div id="site">atolyeelektronik.com</div></div>
<script>
const C=__C__, FPS=30;
const $=s=>document.querySelector(s);
const RENK=C.renk2ad;
const tel=[];document.querySelectorAll('#sema path').forEach(p=>{const c=RENK[(p.getAttribute('stroke')||'').toLowerCase()];if(!c)return;const L=p.getTotalLength();p.style.strokeDasharray=L;p.style.strokeDashoffset=L;tel.push({p,c,L})});
const dug=[];document.querySelectorAll('#sema circle').forEach(c=>{const k=RENK[(c.getAttribute('fill')||'').toLowerCase()];if(k&&C.plan[k]){dug.push({c,k});c.style.opacity=0}});
tel.forEach(o=>{if(!C.plan[o.c]){o.p.style.strokeDashoffset=0}});
const KOD=C.kod;const sat=$('#satirlar');KOD.forEach((l,i)=>{const d=document.createElement('div');d.className='ln';d.dataset.n=i+1;sat.appendChild(d)});
const toplam=KOD.reduce((a,l)=>a+l[0].length+l[2].length,0);
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;')}
function kodYaz(n){let k=n;KOD.forEach((l,i)=>{const el=sat.children[i];const a=l[0],b=l[2];const ta=Math.max(0,Math.min(a.length,k));k-=ta;const tb=Math.max(0,Math.min(b.length,k));k-=tb;
 el.innerHTML=(l[1]?`<span class="${l[1]}">`:'<span>')+esc(a.slice(0,ta))+'</span>'+esc(b.slice(0,tb))});}
function baslik(h){if($('#baslik').dataset.h!==h){$('#baslik').innerHTML=h;$('#baslik').dataset.h=h}}
function alt(metin,t0,t){const w=metin.split(' ');const n=Math.floor((t-t0)/0.22);
 $('#alt').innerHTML=w.map((x,i)=>`<span class="w${i<=n?' on':''}${i===Math.min(n,w.length-1)?' now':''}">${x}</span>`).join(' ');}
function vid(seg,t,t0){const f=C.seg[seg];const i=Math.min(f.length-1,Math.max(0,Math.floor((t-t0)*FPS)));$('#vid').src=f[i];}
function show(id,on){$(id).style.display=on?'block':'none'}
window.render=function(t){
 show('#son',t>=25);show('#sema',t>=6.5&&t<14.5);show('#kod',t>=14.5&&t<21.5);$('#cip').innerHTML='';$('#olcum').innerHTML='';
 if(t<3.0){baslik(C.hook);vid('hook',t,0);alt(C.alt_hook,0.4,t);$('#vid').style.transform=`scale(${1+0.03*t})`;}
 else if(t<6.5){baslik('<em>Gerekenler</em>');vid('mont',t,3.0);$('#vid').style.transform='';
   const n=Math.floor((t-3.2)/0.35);$('#cip').innerHTML=C.cip.filter((x,i)=>i<=n).map(x=>`<span>${x}</span>`).join('');alt(C.alt_mont,3.3,t);}
 else if(t<14.5){baslik('<em>Bağlantı:</em> '+C.kablo_baslik);
   tel.forEach(o=>{const pl=C.plan[o.c];if(!pl)return;const k=Math.max(0,Math.min(1,(t-pl[0])/(pl[1]-pl[0])));o.p.style.strokeDashoffset=o.L*(1-k)});
   dug.forEach(o=>{o.c.style.opacity=t>=C.plan[o.k][1]-0.1?1:0});
   let a=C.grup[0];C.grup.forEach(g=>{if(t>=g.t0-0.1)a=g});alt(a.yazi,a.t0,t);}
 else if(t<21.5){baslik('<em>Kod:</em> özü bu kadar');kodYaz(Math.floor(toplam*Math.min(1,(t-14.6)/3.6)));
   const v=$('#vurgu');if(t>=18.6){const el=sat.children[C.vurgu];v.style.top=(el.offsetTop-4)+'px';v.style.opacity=Math.min(1,(t-18.6)*3)}else v.style.opacity=0;
   if(t<18.6)alt(C.alt_kod1,14.7,t);else alt(C.alt_kod2,18.7,t);}
 else if(t<25){baslik('<em>Sonuç</em>');let s=21.5,ad=null,bas=0;for(const [k,d] of C.sonuc){if(t<s+d){ad=k;bas=s;break}s+=d}if(!ad){ad=C.sonuc[C.sonuc.length-1][0];bas=s-C.sonuc[C.sonuc.length-1][1]}
   vid(ad,t,bas);if(ad===C.sonuc[C.sonuc.length-1][0]){$('#olcum').innerHTML=C.olcum.filter((x,i)=>t>bas+0.2+0.5*i).map(x=>`<span>${x}</span>`).join('')}
   alt(C.alt_sonuc,21.7,t);}
 else{baslik('');$('#alt').innerHTML='';$('#cta').style.transform=`scale(${1+0.025*Math.sin((t-25)*6)})`;}
};
</script></body></html>"""


def kablo_plani(gruplar):
    """gruplar: [[renkler], altyazı] → {renk: [t0,t1]} ve grup listesi (6.8–14.0 sn arası eşit bölünür)."""
    plan, grup = {}, []
    t, toplam = 6.8, 14.0 - 6.8
    pay = toplam / len(gruplar)
    for renkler, yazi in gruplar:
        grup.append({"t0": t, "yazi": yazi})
        adim = (pay - 0.3) / len(renkler)
        for i, r in enumerate(renkler):
            plan[r] = [t + i * adim, t + (i + 1) * adim]
        t += pay
    return plan, grup


def uret(no: str, test: bool = False, post_tarih: str | None = None):
    cfg = json.loads((ROOT / "content" / "kodlu_reels.json").read_text(encoding="utf-8"))[no]
    is_dir = TMP / f"kodlu-{no}"
    is_dir.mkdir(parents=True, exist_ok=True)
    fiyat, urun = canli_fiyat(cfg["handle"])
    if cfg.get("fiyat_beklenen") and cfg["fiyat_beklenen"] != fiyat:
        print(f"UYARI: canlı fiyat {fiyat}, ayardaki {cfg['fiyat_beklenen']} — videoda canlı fiyat kullanılıyor")
    seg = {}
    for ad, k in cfg["kesitler"].items():   # [t0, süre] ya da [t0, süre, kaynak, yatay_odak]
        kaynak = k[2] if len(k) > 2 else cfg["kaynak_video"]
        seg[ad] = kareler(kaynak, cfg.get("kirp_y", 590), k[0], k[1], is_dir / ad, k[3] if len(k) > 3 else 0.5)
    shutil.copy(ROOT / "posts" / "media" / "marka" / "logo.png", is_dir / "logo.png")
    gorsel = cfg.get("urun_gorsel") or ("https:" + urun["featured_image"] if urun["featured_image"].startswith("//") else urun["featured_image"])
    (is_dir / "urun.png").write_bytes(indir(gorsel + ("&" if "?" in gorsel else "?") + "width=900"))

    svg = getattr(sema_uret, cfg["sema"])().svg()
    svg = svg.replace('viewBox="0 0 1600 1000"', f'viewBox="{cfg.get("viewbox", "185 150 900 800")}"').replace('width="1600" height="1000"', 'width="100%" height="100%"')
    plan, grup = kablo_plani(cfg["kablolar"])
    zor = int(cfg.get("zorluk", 1))
    C = {"renk2ad": RENK2AD, "plan": plan, "grup": grup, "kod": cfg["kod"], "vurgu": cfg["vurgu_satir"], "seg": seg,
         "hook": cfg["hook"], "alt_hook": cfg["alt_hook"], "cip": cfg["cipler"], "alt_mont": cfg["alt_mont"],
         "kablo_baslik": cfg["kablo_baslik"], "alt_kod1": cfg["alt_kod1"], "alt_kod2": cfg["alt_kod2"],
         "sonuc": cfg["sonuc"], "olcum": cfg["olcum"], "alt_sonuc": cfg["alt_sonuc"]}
    uzun = max(len(a) + len(b) for a, _, b in cfg["kod"])
    html = (HTML.replace("__SVG__", svg).replace("__C__", json.dumps(C, ensure_ascii=False)).replace("__NO__", no)
            .replace("__ZOR__", "".join("<i></i>" if i < zor else '<i class="b"></i>' for i in range(3)))
            .replace("__ZORAD__", ["KOLAY", "ORTA", "ZOR"][zor - 1]).replace("__INO__", cfg["ino"])
            .replace("__URUN__", cfg["urun_adi"]).replace("__FIYAT__", fiyat)
            .replace("__MADDE__", "".join(f"<li>{m}</li>" for m in cfg["maddeler"]))
            .replace("__KODFONT__", str(33 if uzun <= 46 else max(26, int(33 * 46 / uzun)))))
    (is_dir / "reel.html").write_text(html, encoding="utf-8")

    from playwright.sync_api import sync_playwright
    kare = is_dir / "kare"
    kare.mkdir(exist_ok=True)
    for f in kare.glob("*.jpg"):
        f.unlink()
    zamanlar = [1.5, 4.8, 9.0, 13.9, 17.0, 20.0, 23.8, 26.5] if test else [i / FPS for i in range(int(DUR * FPS))]
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto((is_dir / "reel.html").as_uri())
        pg.wait_for_load_state("networkidle")
        for i, t in enumerate(zamanlar):
            pg.evaluate(f"render({t})")
            pg.wait_for_function("document.querySelector('#vid').complete")
            pg.screenshot(path=str(kare / f"{i:04d}.jpg"), type="jpeg", quality=92)
        br.close()
    if test:
        from PIL import Image
        ims = [Image.open(kare / f"{i:04d}.jpg").resize((270, 480)) for i in range(len(zamanlar))]
        S = Image.new("RGB", (270 * len(ims), 480))
        for i, im in enumerate(ims):
            S.paste(im, (i * 270, 0))
        S.save(is_dir / "test_sheet.jpg", quality=88)
        print("test:", is_dir / "test_sheet.jpg")
        return
    cikti = ROOT / "posts" / "media" / "video-proje" / f"kodlu-{no}-{cfg['slug']}.mp4"
    muzik = MUZIK / cfg.get("muzik", "The Theme.mp3")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(kare / "%04d.jpg"),
                    "-ss", str(cfg.get("muzik_bas", 8)), "-i", str(muzik), "-filter_complex",
                    f"[1:a]atrim=0:{DUR},asetpts=N/SR/TB,afade=t=in:d=0.5,afade=t=out:st={DUR - 1.7}:d=1.7,loudnorm=I=-14:TP=-1.5:LRA=11[a];"
                    "[0:v]fade=t=in:d=0.25,format=yuv420p[v]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "19",
                    "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", str(cikti)], check=True)
    print("video:", cikti)
    if post_tarih:
        tarih, saat = post_tarih.split(" ")
        md = ROOT / "posts" / f"{tarih}-video-kodlu-{no}-{cfg['slug']}.md"
        md.write_text(f"""---
platforms: [instagram, tiktok_studio, youtube]
media: posts/media/video-proje/{cikti.name}
publish_at: {post_tarih}
youtube_title: {cfg['youtube_title']}
---
{cfg['aciklama'].replace('__FIYAT__', fiyat)}
""", encoding="utf-8")
        print("post:", md)


if __name__ == "__main__":
    args = sys.argv[1:]
    post = None
    if "--post" in args:
        i = args.index("--post"); post = args[i + 1] + " " + args[i + 2]; del args[i:i + 3]
    uret(args[0], test="--test" in args, post_tarih=post)

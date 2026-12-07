# -*- coding: utf-8 -*-
"""sablon.html -> (1) onizleme/index.html (yerel test), (2) robot-film.liquid (Shopify bolumu).
Fiyatlar Shopify'da Liquid ile CANLI okunur; onizlemede sabit yazilir."""
import os, re
D = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(D, "sablon.html"), encoding="utf-8").read()

URUN = {  # anahtar: (handle, onizleme fiyati)
    "MAIN": ("arduino-2wd-servolu-engelden-kacan-robot-araba-kiti-demonte-robot-araba-kiti", "1.039 TL"),
    "CIZGI": ("cizgi-izleyen-robot-araba-kiti", "1.029 TL"),
    "BT": ("bluetooth-kontrollu-robot-kiti-2wd-robot-govde-hc-06-bluetooth-modulu", "1.089 TL"),
    "4IN1": ("4u-1-arada-robot-araba-kiti-bluetooth-ir-engelden-kacan-cizgi-izleyen", "1.459 TL"),
}

# ---- 1) yerel onizleme
on = s.replace("@@FRAMES@@", "frames/{set}/f{n}.webp").replace("@@MPARAM@@", "").replace("@@POSTER@@", "frames/d/f001.webp").replace("@@POSTER_M@@", "frames/m/f001.webp")
for k, (h, f) in URUN.items():
    on = on.replace(f"@@PRICE_{k}@@", f).replace(f"@@URL_{k}@@", f"https://atolyeelektronik.com/products/{h}")
on = on.replace('href="/collections/', 'href="https://atolyeelektronik.com/collections/')
sayfa = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Robot kendini kuruyor — önizleme</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap" rel="stylesheet">
<style>:root{{--ink:#17204D;--ink-soft:#4A5378;--paper:#FFFFFF;--paper-tint:#F4F6FE;--line:#E3E7F4;--wire-yellow:#FFC53D;--font-display:"Space Grotesk",sans-serif;--font-body:"IBM Plex Sans",sans-serif}}
html,body{{margin:0;background:#fff;color:#17204D;font-family:var(--font-body);overflow-x:clip}}
.ust{{height:64px;display:flex;align-items:center;padding:0 24px;border-bottom:1px solid #E3E7F4;font-family:var(--font-display);font-weight:700}}
.sonra{{background:linear-gradient(180deg,#F4F6FE,#fff);padding:64px 24px 400px;font-family:var(--font-display)}}</style></head>
<body><div class="ust">Atölye Elektronik (önizleme başlığı)</div>
{on}
<div class="sonra"><h2>(sitenin mevcut ana sayfası buradan devam eder)</h2></div></body></html>"""

open(os.path.join(D, "index.html"), "w", encoding="utf-8").write(sayfa)

# ---- 2) Shopify bolumu
li = s
li = li.replace("@@FRAMES@@", "{{ section.settings.frame_base | escape }}")
li = li.replace("@@MPARAM@@", "?width=640")
li = li.replace("@@POSTER_M@@", "{{ section.settings.frame_base | replace: '{n}', '001' | escape }}?width=640")
li = li.replace("@@POSTER@@", "{{ section.settings.frame_base | replace: '{n}', '001' | escape }}")
on_ek = []
for k, (h, f) in URUN.items():
    var = "rf_" + k.lower()
    on_ek.append(f"{{%- assign {var} = all_products['{h}'] -%}}")
    li = li.replace(f"@@PRICE_{k}@@", f"{{{{ {var}.price | money_without_trailing_zeros }}}}")
    li = li.replace(f"@@URL_{k}@@", f"{{{{ {var}.url | default: '/products/{h}' }}}}")
li = "\n".join(on_ek) + "\n" + li
li = li.replace('<section class="rf" id="robot-film"', '<section class="rf" id="robot-film-{{ section.id }}"')
li = li.replace("document.getElementById('robot-film')", "document.getElementById('robot-film-{{ section.id }}')")
li = li.replace("<script>", "<link rel=\"stylesheet\" href=\"https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500&display=swap\">\n<script>", 1)
li += """
{% schema %}
{
  "name": "Robot kurulum filmi",
  "tag": "div",
  "class": "rf-wrap",
  "settings": [
    {"type": "text", "id": "frame_base", "label": "Kare adresi ({n} = 001…193)",
     "default": "https://cdn.shopify.com/s/files/1/0801/9692/7717/files/robot-film-d-f{n}.webp"}
  ],
  "presets": [{"name": "Robot kurulum filmi"}]
}
{% endschema %}
"""
assert "@@" not in li and "@@" not in sayfa
open(os.path.join(D, "robot-film.liquid"), "w", encoding="utf-8").write(li)
print("ok", len(sayfa), len(li))

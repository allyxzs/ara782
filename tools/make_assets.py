#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460): a oficina da demo —
painel de ferramentas, motor aberto e medidor de ganho; no GIF a agulha
sobe e as barras antes×depois encolhem."""
import math
import os

from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
W, H = 820, 460
CREME = (242, 232, 213)
LARANJA = (193, 68, 14)
VERDE = (42, 157, 143)
# (OS, examinadas antes, depois) — números reais da demo
ORDENS = [("OS1 pedidos", 4800, 118), ("OS2 pedidos", 240000, 118),
          ("OS3 clientes", 60000, 116), ("OS4 produtos", 18000, 114),
          ("OS5 clientes", 60000, 40), ("OS6 itens", 720000, 100),
          ("OS7 N+1", 68, 20)]


def fonte(tam, negrito=False):
    nome = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrito \
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(nome, tam) if os.path.exists(nome) else ImageFont.load_default()


def cena(fracao=1.0):
    img = Image.new("RGB", (W, H), (38, 34, 30))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 64], fill=LARANJA)
    d.text((24, 32), "OFICINA ARA 782 · OTIMIZADOR SQL", font=fonte(24, True),
           fill=(255, 255, 255), anchor="lm")
    d.text((796, 32), "ABERTO", font=fonte(15, True), fill=CREME, anchor="rm")
    # painel perfurado com ferramentas
    d.rectangle([18, 82, 150, 330], fill=(107, 74, 47), outline=(74, 50, 30), width=5)
    for x in range(34, 145, 18):
        for y in range(98, 325, 18):
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(61, 42, 24))
    for i, nome in enumerate(["SELECT *", "função", "LIKE '%'", "N+1", "sem WHERE"]):
        y = 112 + i * 44
        d.line([40, y, 64, y - 16], fill=(217, 217, 217), width=7)
        d.ellipse([56, y - 26, 78, y - 4], outline=(217, 217, 217), width=6)
        d.text((84, y - 8), nome, font=fonte(10, True), fill=CREME, anchor="lm")
    # motor aberto
    d.rectangle([190, 120, 470, 250], fill=(58, 63, 74), outline=(20, 22, 28), width=5)
    for i in range(4):
        x = 212 + i * 62
        sobe = round(14 * fracao) if i % 2 else 0
        d.rectangle([x, 140 + sobe, x + 42, 176 + sobe], fill=(141, 153, 174),
                    outline=(43, 45, 66), width=3)
        d.rectangle([x + 15, 176 + sobe, x + 27, 226], fill=(92, 103, 125))
    d.ellipse([452, 138, 522, 208], outline=LARANJA, width=11)
    d.ellipse([478, 164, 496, 182], fill=CREME)
    d.text((330, 272), "motor aberto · 14 problemas · 7 OS",
           font=fonte(14), fill=(184, 168, 136), anchor="mm")
    # medidor de ganho (agulha sobe com a fração)
    cx, cy, r = 660, 220, 92
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=(58, 63, 74))
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 180 + 180 * fracao, fill=VERDE)
    d.pieslice([cx - 66, cy - 66, cx + 66, cy + 66], 180, 360, fill=(247, 239, 219))
    ang = math.radians(180 - 180 * fracao)
    d.line([cx, cy, cx + 78 * math.cos(ang), cy - 78 * math.sin(ang)], fill=LARANJA, width=6)
    d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(35, 38, 46))
    d.text((cx, cy + 34), f"ganho {99.9 * fracao:.1f}%", font=fonte(17, True),
           fill=CREME, anchor="mm")
    d.text((cx, cy + 58), "8760.77 ms → 2.85 ms", font=fonte(13), fill=(184, 168, 136), anchor="mm")
    # barras antes x depois (log) na bancada
    d.rectangle([18, 344, 802, 438], fill=(43, 46, 54), outline=(141, 153, 174), width=3)
    maximo = math.log10(720001)
    for i, (nome, antes, depois) in enumerate(ORDENS):
        x = 40 + i * 108
        d.text((x + 40, 424), nome, font=fonte(10), fill=CREME, anchor="mm")
        ha = round(58 * math.log10(antes + 1) / maximo)
        hd = round(58 * math.log10(depois + 1) / maximo * fracao) + 2
        d.rectangle([x, 414 - ha, x + 34, 414], fill=LARANJA)
        d.rectangle([x + 40, 414 - hd, x + 74, 414], fill=VERDE)
    d.text((410, 452), "oficina local em 127.0.0.1:7820 — nenhuma consulta sai da máquina",
           font=fonte(12), fill=(184, 168, 136), anchor="mm")
    return img


def main():
    os.makedirs(os.path.join(RAIZ, "assets"), exist_ok=True)
    cena(1.0).save(os.path.join(RAIZ, "assets", "print.png"))
    quadros = [cena(q / 11) for q in range(12)]
    quadros[0].save(os.path.join(RAIZ, "assets", "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=200, loop=0)
    print("print.png e demo.gif gerados")


if __name__ == "__main__":
    main()

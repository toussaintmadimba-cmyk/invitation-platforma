"""Efface l'exemple de noms imprimé dans le fond de la page 2 du modèle 001.

Usage : python scripts/prepare_template_001_page2.py \
    storage/templates/template_001/page_2_pdf.jpg \
    storage/templates/template_001/page_2_blank.jpg
"""
import random
import sys

from PIL import Image, ImageFilter

src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
W, H = im.size
px = im.load()

# Zone des noms : « Benita Christian », « & » et « Madame Benita Ngete (26) ».
X0, X1, Y0, Y1 = 193, 885, 975, 1278


def protected(x, y):
    # Feuilles dorées du bouquet en bas à gauche.
    return (x < 200 and y > 1236) or (x < 300 and y > 1280)


def is_ink(r, g, b):
    lum = (r + g + b) / 3
    return lum < 225 or (r - b) > 34


mask = Image.new("L", (W, H), 0)
mp = mask.load()
for y in range(Y0, Y1):
    for x in range(X0, X1):
        if protected(x, y):
            continue
        if is_ink(*px[x, y]):
            mp[x, y] = 255

# Élargit le masque pour couvrir l'anticrénelage des lettres.
mask = mask.filter(ImageFilter.MaxFilter(9))
mp = mask.load()
for y in range(H):
    for x in range(W):
        if mp[x, y] and (protected(x, y) or not (X0 - 6 <= x < X1 + 6 and Y0 - 6 <= y < Y1 + 6)):
            mp[x, y] = 0

# Convolution normalisée : moyenne floue des seuls pixels connus.
known = im.copy()
kp = known.load()
weight = Image.new("L", (W, H), 255)
wp = weight.load()
for y in range(Y0 - 10, Y1 + 10):
    for x in range(X0 - 10, X1 + 10):
        if mp[x, y]:
            kp[x, y] = (0, 0, 0)
            wp[x, y] = 0

radius = 22
known_blur = known.filter(ImageFilter.GaussianBlur(radius)).load()
weight_blur = weight.filter(ImageFilter.GaussianBlur(radius)).load()

rng = random.Random(1)
fill = im.copy()
fp = fill.load()
for y in range(Y0 - 16, Y1 + 16):
    for x in range(X0 - 16, X1 + 16):
        w = max(weight_blur[x, y], 1) / 255
        r, g, b = (c / w for c in known_blur[x, y])
        n = rng.uniform(-2.5, 2.5)
        fp[x, y] = tuple(max(0, min(255, int(v + n))) for v in (r, g, b))

# Fondu progressif entre le remplissage et l'image d'origine.
soft = mask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3))
sp = soft.load()
for y in range(H):
    for x in range(W):
        if protected(x, y):
            sp[x, y] = 0
out = Image.composite(fill, im, soft)
out.save(dst, quality=90, optimize=True)
print("pixels effacés :", sum(1 for v in mask.getdata() if v))

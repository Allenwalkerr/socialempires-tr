"""Gece ışıyacak pencere piksellerini, oyunun çiziminden işaretli noktadan renk yayılarak seçer. Hiçbir şey çizmez."""
import math
from PIL import Image, ImageFilter


def maske(resim, tarif):
    en, boy = resim.size
    px = resim.load()
    duz, cam = Image.new("L", resim.size, 0), Image.new("L", resim.size, 0)  # düz sıcak ışık / kendi rengiyle ışıma
    mp, cp = duz.load(), cam.load()
    for p in tarif["pencere"]:
        if len(p) == 5:  # vitray: elips içi (eğim: sağa gidildikçe aşağı kayma)
            x0, y0, a, b, egim = p
            for y in range(max(0, y0 - 2 * b), min(boy, y0 + 2 * b)):
                for x in range(max(0, x0 - a), min(en, x0 + a + 1)):
                    if ((x - x0) / a) ** 4 + ((y - y0 - egim * (x - x0)) / b) ** 4 <= 1 and px[x, y][3] > 200:
                        cp[x, y] = 255
            continue
        x0, y0, r, tol = p
        renk, yigin, gor = px[x0, y0], [(x0, y0)], {(x0, y0)}
        while yigin:
            x, y = yigin.pop()
            mp[x, y] = 255
            for k in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if k in gor or not (0 <= k[0] < en and 0 <= k[1] < boy) or math.dist(k, (x0, y0)) > r:
                    continue
                gor.add(k)
                q = px[k]
                if q[3] > 200 and sum(abs(q[i] - renk[i]) for i in range(3)) <= tol:
                    yigin.append(k)
    if "koyu" in tarif:  # katedral: taş duvardaki neredeyse siyah pencereler
        for y in range(boy):
            for x in range(en):
                q = px[x, y]
                if q[3] > 200 and max(q[:3]) < tarif["koyu"]:
                    mp[x, y] = 255
    for x0, y0, guc in tarif["ates"]:  # alev: sarı ve turuncu pikseller
        r = round(30 + 60 * guc)
        for y in range(max(0, y0 - 2 * r), min(boy, y0 + r)):
            for x in range(max(0, x0 - r), min(en, x0 + r)):
                q = px[x, y]
                if q[3] > 60 and q[0] > 200 and q[1] > 90 and q[2] < 110 and q[0] > q[2] + 130:
                    cp[x, y] = 255
    for x0, y0, r in tarif.get("kes", []):  # pencerenin önünde duran ağaç ve heykel ışımaz
        for y in range(max(0, y0 - r), min(boy, y0 + r)):
            for x in range(max(0, x0 - r), min(en, x0 + r)):
                if math.dist((x, y), (x0, y0)) <= r:
                    mp[x, y] = cp[x, y] = 0
    b = ImageFilter.GaussianBlur(0.8)
    return Image.merge("RGB", (duz.filter(b), cam.filter(b), Image.new("L", resim.size, 0)))

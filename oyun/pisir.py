"""Flash'ın çalışırken uyguladığı üç işi çizime önceden işler: kesme maskesi, süzgeç (bulanıklık, parlama...) ve karışım (kaplama, sert ışık...).

Sonuç olağan şekillerdir: `cizim_boya` ve Godot bunları bilmeden çizer, oyun sırasında ek iş kalmaz. Filmin içindeki film
her karesi ayrı resim olarak pişer. Karışım, altındaki resme göre hesaplanıp düz bir yamaya çevrilir."""

import functools
import math

from PIL import Image, ImageChops, ImageFilter, ImageMath

from oyun import cizim_boya as boya

EN_KARE = 60  # içteki filmin en çok bu kadar karesi pişer
ZEMIN = (118, 153, 52)  # yapının altındaki çim: karışımın boşta kalan kenarı buna göre hesaplanır
EN_CESIT = 8  # tek parçanın süzgeci değiştikçe pişen en çok resmi
ADIM = ((1.25, 8), (1.5, 24), (2.0, 48), (3.0, 96), (5.0, 255), (25.0, 255))  # yuvarlama: büyüklüklerde kat, renkte basamak
BUTCE = ((120e6, 0.25, 8), (60e6, 0.35, 4), (30e6, 0.5, 3), (12e6, 0.7, 2))  # bu kadar piksel piştikten sonra: çözünürlük çarpanı, kaç karede bir
EN_ALAN = 1.5e6  # tek resmin en çok pikseli


def pisir(c, kok, olcek=2):
    """`kok`tan ulaşılan bütün filmleri değiştirir. Aynı çizim aynı ölçekte bir kez pişer."""
    yapilan = c.__dict__.setdefault("_pisen", set())
    if kok in yapilan or kok not in c.film:
        return
    yapilan.add(kok)
    sira, etkili = _sirala(c, kok)
    if not etkili:
        return
    o = _Ocak(c, kok, olcek)
    for no in sira:  # önce en içtekiler
        o.kes(no)
        o.suz(no)
    o.karistir()


def dondur(c, no, kare=0, ic=0):
    """Filmin tek anının kopyası: durgun resim için bütün kareler pişmesin. kare: kendi karesi, ic: içindekilerin karesi."""
    if no not in c.film or not c.film[no]["kare"]:
        return no
    K = c.film[no]["kare"]
    yeni = max([0, *c.sekil, *c.film, *c.resim]) + 1
    c.film[yeni] = {"etiket": {}, "kare": [[]]}
    c.film[yeni]["kare"] = [[{**y, "no": dondur(c, y["no"], ic, ic), "bas": 0} for y in K[kare % len(K)]]]
    return yeni


def _sirala(c, kok):
    """Filmler içten dışa; içlerinde pişecek bir şey var mı."""
    sira, gor, etkili, yigin = [], set(), False, [(kok, False)]
    while yigin:
        no, bitti = yigin.pop()
        if bitti:
            sira.append(no)
            continue
        if no in gor or no not in c.film:
            continue
        gor.add(no)
        yigin.append((no, True))
        for y in {id(y): y for kare in c.film[no]["kare"] for y in kare}.values():
            etkili = etkili or bool(y.get("suz")) or "karisim" in y or "kes" in y
            yigin.append((y["no"], False))
    return sira, etkili


class _Ocak:
    def __init__(self, c, kok, olcek):
        self.c, self.kok, self.olcek = c, kok, olcek
        self.buyukluk = boya._buyukluk(c, kok)
        self.yeni = max([0, *c.sekil, *c.film, *c.resim]) + 1
        self.hazir, self.harcanan = {}, 0

    # --- ortak

    def _no(self):
        self.yeni += 1
        return self.yeni

    def sekil(self, r, x, y, kat):
        """Önceden çarpılmış resmi (x, y) köşesinde, 1/kat büyüklüğünde duran şekil yapar."""
        k = r.getbbox() or (0, 0, 1, 1)
        r = r.crop(k)
        x, y, no = x + k[0] / kat, y + k[1] / kat, self._no()
        en, boy = r.width / kat, r.height / kat
        self.c.resim[no] = {"en": r.width, "boy": r.height, "hazir": r}
        self.c.sekil[no] = {"kutu": [x, y, x + en, y + boy], "kat": [{"yol": [[[x, y], [x + en, y], [x + en, y + boy], [x, y + boy], [x, y]]],
                                                                    "dolgu": {"resim": no, "m": [1 / kat, 0, 0, 1 / kat, x, y]}}]}
        return no

    def film(self, sekiller, asil=None):
        """Her karesi bir şekil olan film; tek kareyse şeklin kendisi. asil: yerine geçtiği film (adı ve betiği ona aittir)."""
        if len(sekiller) == 1:
            return sekiller[0]
        no = self._no()
        self.c.film[no] = {"etiket": self.c.film[asil]["etiket"] if asil in self.c.film else {},
                           "kare": [[{"no": s, "m": [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], "bas": 0}] for s in sekiller]}
        ad = next((a for a, n in self.c.ad.items() if n == asil), None)
        if ad:
            self.c.ad[ad + " "] = no
        return no

    def donem(self, no):
        """Filmin (içindekilerle) kaç karede bir başa döndüğü."""
        if no not in self.c.film or not self.c.film[no]["kare"]:
            return 1
        kareler = self.c.film[no]["kare"]
        n = len(kareler) if len({id(k) for k in kareler}) > 1 else 1
        ic = [self.donem(i) for i in {y["no"] for k in kareler for y in k}]
        t = functools.reduce(math.lcm, ic, n)
        return t if t <= EN_KARE else min(EN_KARE, n if n > 1 else max(ic))

    def kis(self):
        """Çok süzgeçli çizimde (ejderha binicileri) iş sınırsız büyümesin: (çözünürlük çarpanı, kare adımı)."""
        return next(((o, a) for b, o, a in BUTCE if self.harcanan > b), (1.0, 1))

    def kareler(self, no, f):
        """Filmin her karesi için f(kare); iş çoğaldıysa komşu kareler aynı resmi paylaşır."""
        L, adim = [], self.kis()[1]
        for a in range(self.donem(no)):
            L.append(L[-1] if a % adim else f(a))
        return L

    def sinir(self, L):
        k = [1e9, 1e9, -1e9, -1e9]
        for no, kare, m in L:
            self._sinir(no, kare, m, k)
        return k if k[0] < 1e9 else None

    def _sinir(self, no, kare, m, kutu):
        if no in self.c.sekil:
            boya._sinir(self.c, no, 0, m, kutu)
        elif no in self.c.film and self.c.film[no]["kare"]:
            K = self.c.film[no]["kare"]
            for y in K[kare % len(K)]:
                if "kes" not in y:
                    self._sinir(y["no"], kare, boya.carp(m, y["m"]), kutu)

    def boya(self, L, kutu, kat, zemin=None):
        """L: [(no, kare, dönüşüm, renk)] alttan üste."""
        z = Image.new("RGBA", (max(1, math.ceil((kutu[2] - kutu[0]) * kat)), max(1, math.ceil((kutu[3] - kutu[1]) * kat))), zemin or (0, 0, 0, 0))
        self.harcanan += z.width * z.height
        k = [kat, 0, 0, kat, -kutu[0] * kat, -kutu[1] * kat]
        sekil_kat = self.olcek * 2.0 ** math.ceil(math.log2(max(0.1, kat / self.olcek)) - 0.1)  # şekiller birkaç boyda bir kez boyanır
        for no, kare, m, renk in L:
            for r, pm, rk, _ in boya.parcalar(self.c, no, kare, boya.carp(k, m), sekil_kat, renk):
                boya.yapistir(z, r, pm, rk)
                self.harcanan += 2e4  # küçük parçanın da sabit bir bedeli var
        return z

    def kat(self, no, kutu):
        """Ekranda görüneceği çözünürlük; dev resim küçülür."""
        k = max(0.05, self.olcek * min(4.0, self.buyukluk.get(no, 1.0)))
        alan = max(1.0, (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]))
        return min(k * self.kis()[0], math.sqrt(EN_ALAN / alan))

    def degistir(self, no, f):
        """Filmin her ayrı karesini f(kare listesi, kare no) ile değiştirir; aynı kareler aynı kalır."""
        K, gor = self.c.film[no]["kare"], {}
        for i, k in enumerate(K):
            if id(k) not in gor:
                gor[id(k)] = f(k, i)
        self.c.film[no]["kare"] = [gor[id(k)] for k in K]

    # --- kesme maskesi

    def kes(self, no):
        if any("kes" in y for k in self.c.film[no]["kare"] for y in k):
            self.degistir(no, lambda k, i: self._kes(no, k, i))

    def _kes(self, film, kare, i):
        cikti, j = [], 0
        while j < len(kare):
            y = kare[j]
            j += 1
            if "kes" not in y:
                cikti.append(y)
                continue
            ic = []
            while j < len(kare) and kare[j]["derin"] <= y["kes"]:
                ic.append(kare[j])
                j += 1
            if not ic:
                continue
            if any("kes" in t for t in ic):
                ic = self._kes(film, ic, i)
            n = self.donem_listesi([y] + ic) if len(self.c.film[film]["kare"]) == 1 else 1
            anahtar = ("kes", film, repr([(t["no"], t["m"], t.get("r"), t.get("suz")) for t in [y] + ic]), i if n == 1 and self.donem_listesi([y] + ic) > 1 else 0)
            if anahtar not in self.hazir:
                self.hazir[anahtar] = self._kesik(film, y, [z for t in ic for z in self.tek(film, t)], n, i)
            if self.hazir[anahtar] is not None:
                cikti.append({"no": self.hazir[anahtar], "m": [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], "bas": 0, "derin": y["derin"]})
        return cikti

    def donem_listesi(self, L):
        t = functools.reduce(math.lcm, [self.donem(y["no"]) for y in L], 1)
        return t if t <= EN_KARE else EN_KARE

    def _kesik(self, film, maske, ic, n, ilk):
        L = []
        for a in range(n):
            a = ilk if n == 1 else a
            kutu = self.sinir([(maske["no"], max(0, a - maske["bas"]), maske["m"])])
            icerik = self.sinir([(y["no"], max(0, a - y["bas"]), y["m"]) for y in ic])
            if not kutu or not icerik:
                L.append(self.sekil(Image.new("RGBA", (1, 1)), 0, 0, 1))
                continue
            kutu = [max(kutu[0], icerik[0]) - 1, max(kutu[1], icerik[1]) - 1, min(kutu[2], icerik[2]) + 1, min(kutu[3], icerik[3]) + 1]
            if kutu[2] <= kutu[0] or kutu[3] <= kutu[1]:
                L.append(self.sekil(Image.new("RGBA", (1, 1)), 0, 0, 1))
                continue
            kat = self.kat(film, kutu)
            m = self.boya([(maske["no"], max(0, a - maske["bas"]), maske["m"], None)], kutu, kat).getchannel("A")
            enc = m.getextrema()[1]
            if enc < 255:  # maskenin saydamlığı sayılmaz, yalnız biçimi
                m = m.point(lambda v: min(255, v * 255 // max(1, enc)))
            r = self.boya([(y["no"], max(0, a - y["bas"]), y["m"], y.get("r")) for y in ic], kutu, kat)
            L.append(self.sekil(Image.merge("RGBA", [ImageChops.multiply(k, m) for k in r.split()]), kutu[0], kutu[1], kat))
        return self.film(L)

    # --- süzgeç

    def suz(self, no):
        if any(y.get("suz") for k in self.c.film[no]["kare"] for y in k):
            self.degistir(no, lambda k, i: [z for y in k for z in self.tek(no, y)])

    def tek(self, film, y):
        """Süzgeçli parçanın pişmiş hâli: [parça...]. Yalnız ışıma ya da gölge ise parça keskin kalır, ışıması ayrı ve küçük bir resimdir. Süzgeç ekran pikseliyle ölçülür: küçülen parçada görece geniştir."""
        if not y.get("suz"):
            return [y]
        sade = {k: v for k, v in y.items() if k != "suz"}
        m = y["m"]
        oran = math.sqrt(abs(m[0] * m[3] - m[1] * m[2])) * min(4.0, self.buyukluk.get(film, 1.0))
        if oran < 0.02:
            return [sade]
        adim = round(math.log(oran, 1.4))  # büyüyüp küçülen parçanın her boyu, değişen süzgecin her değeri ayrı pişmez
        suz = _kaba(y["suz"], self.adim(y["no"]))
        if not suz:
            return [sade]
        if "karisim" not in y and "kes" not in y and all(s[0] in (0, 2) and not s[5] & 64 and (s[0] == 2 or s[5] & 32) for s in suz):
            L = []
            for ic in (False, True):
                if any(bool(s[5] & 128) == ic for s in suz):
                    anahtar = ("hale", y["no"], adim, suz, ic)
                    if anahtar not in self.hazir:
                        self.hazir[anahtar] = self.film(self.kareler(y["no"], lambda a: self._hale(y["no"], a, suz, 1.4 ** adim, ic)), y["no"])
                    L.append({**{k: v for k, v in sade.items() if k != "ad"}, "no": self.hazir[anahtar]})
                if not ic:
                    L.append(sade)
            return L
        anahtar = ("suz", y["no"], adim, suz)
        if anahtar not in self.hazir:
            L = self.kareler(y["no"], lambda a: self._suzulen(y["no"], a, suz, 1.4 ** adim))
            self.hazir[anahtar] = self.film(L, y["no"])
        return [{**sade, "no": self.hazir[anahtar]}]

    def _hale(self, no, kare, suz, oran, ic):
        """Işımanın tek başına resmi: dıştaki parçanın altına, içteki üstüne konur. Geniş bulanıklık az pikselle de aynı
        görünür; içteki parçanın kenarında kesildiği için daha ince pişer."""
        kutu = self.sinir([(no, kare, [1, 0, 0, 1, 0, 0])])
        if not kutu:
            return self.sekil(Image.new("RGBA", (1, 1)), 0, 0, 1)
        pay = sum(_pay(s) for s in suz) / oran + 2
        kutu = [kutu[0] - pay, kutu[1] - pay, kutu[2] + pay, kutu[3] + pay]
        dar = min(min(s[2:4]) for s in suz)
        kat = min(self.kis()[0] * self.olcek * oran * min(1.0, max(0.7 if ic else 0.1, 5 / (dar * self.olcek + 0.01))), math.sqrt(EN_ALAN / max(1.0, (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]))))
        a = self.boya([(no, kare, [1, 0, 0, 1, 0, 0], None)], kutu, kat).getchannel("A")
        asil, t = a, Image.new("RGBA", a.size)
        for s in suz:
            p = _isima(a, s, kat / oran)
            if s[5] & 128:
                if ic:
                    t = boya.ust_uste(t, _kirp(p, asil))
            else:
                if not ic:
                    t = boya.ust_uste(p, t)
                a = ImageChops.lighter(a, p.getchannel("A"))
        return self.sekil(t, kutu[0], kutu[1], kat)

    def adim(self, no):
        """Süzgeci kare kare değişen parçada değerlerin yuvarlanma adımı: en çok EN_CESIT ayrı resim pişer."""
        if not hasattr(self, "suzgecler"):
            self.suzgecler, self.adimlar = {}, {}
            for f in self.c.film.values():
                for y in {id(y): y for k in f["kare"] for y in k}.values():
                    if y.get("suz"):
                        self.suzgecler.setdefault(y["no"], set()).add(y["suz"])
        if no not in self.adimlar:
            en_cok = max(2, EN_CESIT // self.donem(no))
            for a in ADIM:
                if len({_kaba(s, a) for s in self.suzgecler.get(no, ())}) <= en_cok:
                    break
            self.adimlar[no] = a
        return self.adimlar[no]

    def _suzulen(self, no, kare, suz, oran):
        kutu = self.sinir([(no, kare, [1, 0, 0, 1, 0, 0])])
        if not kutu:
            return self.sekil(Image.new("RGBA", (1, 1)), 0, 0, 1)
        pay = sum(_pay(s) for s in suz) / oran + 1
        kutu = [kutu[0] - pay, kutu[1] - pay, kutu[2] + pay, kutu[3] + pay]
        kat = min(self.kis()[0] * self.olcek * oran, math.sqrt(EN_ALAN / max(1.0, (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]))))
        r = self.boya([(no, kare, [1, 0, 0, 1, 0, 0], None)], kutu, kat)
        for s in suz:
            r = suzgec(r, s, kat / oran)
        return self.sekil(r, kutu[0], kutu[1], kat)

    # --- karışım

    def karistir(self):
        """Karışan her parça, ilk göründüğü andaki altına göre düz bir yamaya çevrilir."""
        self.var = set()
        sira, _ = _sirala(self.c, self.kok)
        for no in sira:
            if any("karisim" in y or y["no"] in self.var for k in self.c.film[no]["kare"] for y in k):
                self.var.add(no)
        if self.kok in self.var:
            self.bakilan, self.yerler = set(), {}
            self._karistir(self.kok, [], [1, 0, 0, 1, 0, 0], None)

    def _karistir(self, no, alt, m, renk):
        """alt: bu filmin altında kalanlar [(no, dönüşüm, renk)]."""
        if no in self.bakilan or no not in self.var:
            return
        self.bakilan.add(no)

        def kare(k, i):
            L, cikti = list(alt), []
            for y in k:
                ym, yr = boya.carp(m, y["m"]), boya.renk_birlestir(renk, y.get("r"))
                if "karisim" in y:
                    y = self._yama(no, y, ym, yr, L, i)
                elif y["no"] in self.var:
                    self._karistir(y["no"], L, ym, yr)
                L.append((y["no"], ym, yr))
                cikti.append(y)
            return cikti
        self.degistir(no, kare)

    def degiyor(self, no, m, kutu):
        """Parça o alana düşebilir mi? İçindeki filmler oynadıkça da."""
        if no not in self.yerler:
            self.yerler[no] = k = [1e9, 1e9, -1e9, -1e9]
            if no in self.c.sekil:
                k[:] = self.c.sekil[no]["kutu"]
            for y in {id(y): y for kare in self.c.film.get(no, {"kare": []})["kare"] for y in kare}.values():
                self.degiyor(y["no"], [1, 0, 0, 1, 0, 0], kutu)
                boya._genislet(k, self.yerler[y["no"]], y["m"])
        k = [1e9, 1e9, -1e9, -1e9]
        boya._genislet(k, self.yerler[no], m)
        return k[0] <= kutu[2] and k[1] <= kutu[3] and k[2] >= kutu[0] and k[3] >= kutu[1]

    def _yama(self, film, y, m, renk, alt, i):
        kalan = {k: v for k, v in y.items() if k != "karisim"}
        r = y.get("r")
        if r:  # rengi yamaya işlenir, yalnız saydamlığı kalır
            kalan["r"] = [1.0, 1.0, 1.0, r[3], 0, 0, 0, 0]
            renk = [*renk[:3], 1.0, *renk[4:7], 0]
        anahtar = ("yama", film, y["no"], y["karisim"])
        if anahtar not in self.hazir:
            t = boya.ters(m)
            if t is None:
                return kalan
            L = []
            for a in range(self.donem(y["no"])):
                kutu = self.sinir([(y["no"], a, [1, 0, 0, 1, 0, 0])])
                if not kutu:
                    L.append(self.sekil(Image.new("RGBA", (1, 1)), 0, 0, 1))
                    continue
                kat = self.kat(y["no"], kutu) / (2 if len(self.var) > 100 else 1)
                alttaki = self.boya([(n, i if n in self.c.film else 0, tm, ar) for n, am, ar in alt for tm in [boya.carp(t, am)] if self.degiyor(n, tm, kutu)],
                                    kutu, kat, (*ZEMIN, 255))
                ust = self.boya([(y["no"], a, [1, 0, 0, 1, 0, 0], renk)], kutu, kat)
                L.append(self.sekil(yama(alttaki, ust, y["karisim"]), kutu[0], kutu[1], kat))
            self.hazir[anahtar] = self.film(L, y["no"])
        return {**kalan, "no": self.hazir[anahtar]}


KARISIM = {3: ImageChops.multiply, 4: ImageChops.screen, 5: ImageChops.lighter, 6: ImageChops.darker, 7: ImageChops.difference, 8: ImageChops.add,
           9: ImageChops.subtract, 13: ImageChops.overlay, 14: ImageChops.hard_light}


def yama(alt, ust, kip):
    """alt (dolu) üstüne olağan boyanınca `kip` karışımının sonucunu veren en saydam resim."""
    a = ust.getchannel("A")
    b = alt.convert("RGB")
    duz = Image.frombytes("RGBa", ust.size, ust.tobytes()).convert("RGBA").convert("RGB")
    if kip == 10:  # ters çevirme
        karisan = ImageChops.invert(b)
    elif kip in KARISIM:
        karisan = Image.merge("RGB", [KARISIM[kip](x, y) for x, y in zip(b.split(), duz.split())])
    else:
        return ust
    sonuc = Image.composite(karisan, b, a)
    alfa = Image.new("L", ust.size)
    for s, z in zip(sonuc.split(), b.split()):  # s = renk + z * (1 - alfa), 0 <= renk <= alfa
        g = ImageMath.lambda_eval(lambda e: e["max"]((e["z"] - e["s"]) * 255 / e["max"](e["z"], 1), (e["s"] - e["z"]) * 255 / e["max"](255 - e["z"], 1)),
                                  s=s.convert("I"), z=z.convert("I"))
        alfa = ImageChops.lighter(alfa, g.convert("L"))
    t = ImageChops.invert(alfa)
    return Image.merge("RGBA", [ImageChops.darker(ImageChops.subtract(s, ImageChops.multiply(z, t)), alfa) for s, z in zip(sonuc.split(), b.split())] + [alfa])


def _kaba(suz, adim):
    """Süzgeç değerlerini adıma yuvarlar; görünür etkisi kalmayanı atar."""
    kat, renk = adim

    def yuvarla(v):
        if isinstance(v, tuple):
            return tuple(min(255, round(k / renk) * renk) for k in v[:3]) + v[3:]
        if not isinstance(v, float):
            return v
        return math.copysign(round(kat ** round(math.log(abs(v), kat)), 3), v) if abs(v) > 0.01 else 0.0
    L = []
    for s in suz:
        if s[0] == 1 and max(s[1:3]) <= 1 or s[0] in (0, 2) and s[4] < 0.05 and not s[5] & 64 or s[0] == 3 and s[5] < 0.05:
            continue
        L.append(s if s[0] == 6 else tuple(yuvarla(v) for v in s))
    return tuple(L)


def _pay(s):
    """Süzgecin resmin dışına taştığı en çok piksel."""
    if s[0] == 6:
        return 0
    x, y, gecis = {1: lambda: s[1:4], 2: lambda: (*s[2:4], s[5] & 31), 0: lambda: (*s[2:4], s[5] & 31), 3: lambda: (*s[3:5], s[6] & 15)}[s[0]]()
    return max(x, y) / 2 * max(1, gecis) + (abs(s[-1]) if s[0] in (0, 3) else 0)


def _bulanik(r, x, y, gecis):
    """Flash'ın kutu bulanıklığı: x ve y kutunun tam eni."""
    x, y = max(0, (x - 1) / 2), max(0, (y - 1) / 2)
    for _ in range(max(1, gecis)):
        r = r.filter(ImageFilter.BoxBlur((x, y)))
    return r


def _renkli(alfa, renk, guc):
    """Alfadan tek renkli, önceden çarpılmış resim."""
    a = alfa.point(lambda v: min(255, round(v * guc))).point(lambda v: v * renk[3] // 255)
    return Image.merge("RGBA", [a.point(lambda v, k=k: v * renk[k] // 255) for k in range(3)] + [a])


def _kirp(r, m):
    return Image.merge("RGBA", [ImageChops.multiply(k, m) for k in r.split()])


def _isima(a, s, kat):
    """Işıma ya da gölgenin rengi; a: parçanın alfası."""
    renk, x, y, guc, bayrak = s[1:6]
    if s[0] == 0:
        a = _kaydir(a, (round(math.cos(s[6]) * s[7] * kat), round(math.sin(s[6]) * s[7] * kat)))
    return _renkli(_bulanik(ImageChops.invert(a) if bayrak & 128 else a, x * kat, y * kat, bayrak & 31), renk, guc)


def suzgec(r, s, kat):
    """Tek Flash süzgeci; r önceden çarpılmış, kat: ekran pikseli başına resim pikseli."""
    if s[0] == 1:
        return _bulanik(r, s[1] * kat, s[2] * kat, s[3])
    a = r.getchannel("A")
    if s[0] == 6:
        d = Image.frombytes("RGBa", r.size, r.tobytes()).convert("RGBA").split()
        m, L = s[1:], []
        for i in range(4):
            t = ImageMath.lambda_eval(lambda e, i=i: e["min"](e["max"](e["r"] * m[5 * i] + e["g"] * m[5 * i + 1] + e["b"] * m[5 * i + 2] + e["a"] * m[5 * i + 3]
                                                                      + m[5 * i + 4], 0), 255), **{k: x.convert("F") for k, x in zip("rgba", d)})
            L.append(t.convert("L"))
        return boya.onceden_carp(Image.merge("RGBA", L))
    if s[0] in (0, 2):
        ic, oyuk, asil = s[5] & 128, s[5] & 64, s[5] & 32
        p = _isima(a, s, kat)
        if ic:
            p = _kirp(p, a)
            return p if oyuk or not asil else boya.ust_uste(r, p)
        if oyuk:
            return _kirp(p, ImageChops.invert(a))
        return boya.ust_uste(p, r) if asil or s[0] == 2 else p
    golge, isik, x, y, guc, bayrak, aci, uzak = s[1:]
    dx, dy = math.cos(aci) * uzak * kat, math.sin(aci) * uzak * kat
    b = _bulanik(a, x * kat, y * kat, bayrak & 15)
    p, q = _kaydir(b, (round(dx), round(dy))), _kaydir(b, (round(-dx), round(-dy)))
    k = boya.ust_uste(_renkli(ImageChops.subtract(p, q), golge, guc), _renkli(ImageChops.subtract(q, p), isik, guc))  # ışık açının geldiği yanda
    ic, oyuk, ustte = bayrak & 128, bayrak & 64, bayrak & 16
    if ustte:
        return boya.ust_uste(r, k)
    if ic:
        k = _kirp(k, a)
        return k if oyuk else boya.ust_uste(r, k)
    k = _kirp(k, ImageChops.invert(a))
    return k if oyuk else boya.ust_uste(k, r)


def _kaydir(a, k):
    if k == (0, 0):
        return a
    s = Image.new(a.mode, a.size)
    s.paste(a, k)
    return s

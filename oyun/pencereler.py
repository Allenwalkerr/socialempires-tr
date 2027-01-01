"""Godot köyünün pencereleri: içeriği sunucu hazırlar, godot/betik/pencere.gd hepsini aynı biçimde çizer (docs/YOL_HARITASI_GODOT.md, G5).

Pencere: {baslik, metin, kart: [kart(...)], sekme: [[yazı, pencere]]}. Karttaki düğmenin komutları istemcinin command.php'ye yolladığı
komutların aynısıdır; basılınca gönderilir ve pencere yeniden istenir. Yalnız oyunun kendi resimleri kullanılır.
"""

import io
import re

from flask import request, send_file

from oyun import gunluk_odul, hedefler, koleksiyon
from oyun.config import get_client_game_config
from oyun.istemci import _oturumdaki_kayit
from oyun.kayit import save_lock
from oyun.komutlar import COLLECT_MINUTES, _koleksiyon, bina_bul, toplama_miktari
from oyun.sunucu import OYUN_DILI, app
from oyun.varliklar import varlik_yolu

PENCERELER = {}
DUGME_RESMI = {ad + ".png" for ad in ("allies", "dragonnest", "graveyard", "harbour", "magic", "market", "offer", "soulmixer", "timemachine",
                                      "warehouse", "weather", "zeppelin")}


def pencere(ad):
    def kaydet(f):
        PENCERELER[ad] = f
        return f
    return kaydet


def dugme(yazi, komut=(), bedel=(), ac="", acik=True, yakin=()):
    """komut: [(ad, [değerler])...]; bedel: (kaynak türü, miktar); ac: basılınca açılacak pencere, "-" kapatır; yakin: değerlerdeki "@x",
    "@y" bu karenin yanındaki boş kareyle değişir."""
    return {"yazi": yazi, "komut": [{"cmd": c, "args": a} for c, a in komut], "bedel": list(bedel), "ac": ac, "acik": acik, "yakin": list(yakin)}


def kart(ad, resim="", yazi="", oran=(), ufak=(), dugmeler=(), sure=0):
    """oran: (yapılan, istenen) ilerleme çubuğu; ufak: [(resim, yazı, soluk mu)] küçük resimler; sure: geri sayılan an."""
    return {"ad": ad, "resim": resim, "yazi": yazi, "oran": list(oran), "ufak": [list(u) for u in ufak], "dugme": list(dugmeler), "sure": sure}


class Ortam:
    """Pencere işlevlerinin ortak girdisi."""

    def __init__(self, kayit, no=0, deger=()):
        self.kayit, self.no, self.deger = kayit, no, deger
        self.harita, self.ps = kayit["maps"][no], kayit["privateState"]
        self.ayar = get_client_game_config(OYUN_DILI)
        self.binalar = {i["id"]: i for i in self.ayar["items"]}
        self._metin = None

    def metin(self, no):
        if self._metin is None:
            self._metin = {int(m["id"]): " ".join(m["text"].split()) for m in self.ayar["localization_strings"]}
        return self._metin.get(no, "")

    def esya(self, no):
        return self.binalar.get(str(no)) or {"name": "?", "img_name": ""}


@app.route("/godot/pencere/<ad>")
def godot_pencere(ad):
    _, kayit = _oturumdaki_kayit()
    if kayit is None:
        return {"hata": "Önce imparatorluğa girilmeli."}, 401
    if ad not in PENCERELER:
        return {"hata": "Böyle bir pencere yok."}, 404
    try:
        deger = [int(x) for x in request.args.get("d", "").split(",") if x]
        no = int(request.args.get("kasaba", 0))
    except ValueError:
        return {"hata": "Değer bozuk."}, 400
    if not 0 <= no < len(kayit["maps"]):
        return {"hata": "Böyle bir kasaba yok."}, 404
    with save_lock:
        return {"ad": ad, "metin": "", "sekme": [], "kart": [], **PENCERELER[ad](Ortam(kayit, no, deger))}


@app.route("/godot/v/<dosya>")
def godot_varlik(dosya):
    """Oyunun pencerelerinde kullandığı resimler (images_new) ve yapı penceresi düğmeleri (externalized/RecuadroInfo)."""
    yol = None
    if re.fullmatch(r"[\w-]+\.(jpg|png)", dosya):
        on, _, ad = dosya.partition("-")
        klasor = {"paket": "externalized/UnitPacks/buttons/", "ocak": "externalized/IslandForge/"}.get(on)
        yol = varlik_yolu(klasor + ad if klasor and ad else ("externalized/RecuadroInfo/" if dosya in DUGME_RESMI else "images_new/") + dosya)
    return send_file(yol) if yol else ("", 404)


@app.route("/godot/parca/<int:c>-<int:p>.png")
def godot_parca(c, p):
    """Koleksiyon parçası: collectibles_new.png 60x60'lık karelerdir (CollectableManager$/getImage)."""
    yol = varlik_yolu("images_new/collectibles_new.png") if 1 <= c <= len(koleksiyon.tablo()) and 1 <= p <= 5 else None
    if yol is None:
        return "", 404
    from PIL import Image
    b = io.BytesIO()
    with Image.open(yol) as r:
        r.convert("RGBA").crop((60 * p - 60, 60 * c - 60, 60 * p, 60 * c)).save(b, "PNG")
    b.seek(0)
    return send_file(b, mimetype="image/png")


# --- pencereler

@pencere("menu")
def menu(o):
    return {"baslik": "Menü", "kart": [
        kart("Görevler", "v/goal_001.jpg", dugmeler=[dugme("Aç", ac="gorevler")]),
        kart("Koleksiyonlar", "v/cofre.png", dugmeler=[dugme("Aç", ac="koleksiyonlar")]),
        kart("Teklifler", "v/paket-gladiators.png", dugmeler=[dugme("Aç", ac="teklifler")]),
        kart("Birlik takımları", "v/goal_010.jpg", dugmeler=[dugme("Aç", ac="birlikler")]),
        kart("Dart", "v/caja200.png", dugmeler=[dugme("Aç", ac="dart")]),
        kart("Günlük ödül", "v/caja200.png", dugmeler=[dugme("Aç", ac="gunluk")])]}


@pencere("gorevler")
def gorevler(o):
    """PopupGoals: etkin görevler; biten görevin ödülü buradan alınır (AbstractGoal/checkComplete, rewardMission)."""
    k = []
    for h in hedefler.etkin(o.kayit, o.harita, o.ayar):
        adim, n = hedefler.istenen(h)[2], hedefler.yapilan(o.kayit, h)
        tamam = hedefler.bitti(o.kayit, h)
        no = int(h["id"])
        resim = next((x for x in (h.get("image"), h.get("characters")) if x and x != "none"), "")
        d = [dugme("Ödülü al", [("complete_mission", [no, 0]), ("reward_mission", [o.no, no])])] if tamam else []
        k.append(kart(h["title"], "v/" + resim if resim else "", h["description"], (adim if tamam else min(n, adim), adim),
                      [("resim/g", str(h.get("reward") or 0), False)], d))
    k.sort(key=lambda x: not x["dugme"])  # ödülü hazır olanlar başta
    return {"baslik": "Görevler", "kart": k, "metin": "" if k else "Bütün görevleri tamamladın."}


@pencere("koleksiyonlar")
def koleksiyonlar(o):
    """popupCollections: beş parçası tamamlanan koleksiyon ödülüyle değişir; tamamlanmamışı nakitle alınabilir."""
    k = []
    for c, t in enumerate(koleksiyon.tablo(), 1):
        p = [int(x or 0) for x in _koleksiyon(o.kayit, c)]
        odul = o.esya(t["odul"])
        d = []
        if koleksiyon.takas(o.kayit, c):
            d.append(dugme("Takas et", [("finish_collection", [c])]))
        elif not p[0]:
            n = koleksiyon.nakit(o.kayit, c)
            d.append(dugme("Nakitle al", [("finish_collection", [c, 1, n])], ("c", n)))
        k.append(kart(o.metin(t["ad"]), "kucuk/" + odul["img_name"], "Ödülü: " + odul["name"] + (" (alındı)" if p[0] else ""),
                      (sum(x > 0 for x in p[1:]), 5), [(f"parca/{c}-{i}", f"x{p[i]}" if p[i] else "", not p[i]) for i in range(1, 6)], d))
    return {"baslik": o.metin(694) or "Koleksiyonlar", "kart": k}


@pencere("gunluk")
def gunluk(o):
    """Beş günlük ödül (oyun/gunluk_odul.py): o günün ödülü girişte verilir, pencere takvimi gösterir."""
    son, k = int(o.ps.get("lastDayRewarded") or 0), []
    for t in gunluk_odul.tablo():
        gun = int(t.get("reward_day", 0))
        ufak = []
        resim = ""
        for tur, n in (t.get("reward") or {}).items():
            if tur == "u":
                resim = "kucuk/" + o.esya(n)["img_name"]
            else:
                ufak.append(("resim/" + tur if tur in "gcfws" else "v/help_dragon_nest.jpg", str(n), False))
        k.append(kart(f"{gun}. gün", resim or (ufak[0][0] if ufak else ""), "Alındı" if gun <= son else "", ufak=ufak))
    return {"baslik": "Günlük ödül", "metin": "Her gün gir, ödülün kendiliğinden verilsin.", "kart": k}


@pencere("uretim")
def uretim(o):
    """PopupCollect: değirmen, ocak gibi yapılarda üretim süresi seçilir. Değerler: x, y."""
    if len(o.deger) < 2 or (e := bina_bul(o.harita, *o.deger[:2])) is None:
        return {"baslik": "Üretim", "metin": "Yapı bulunamadı."}
    b = o.esya(e[0])
    tur, icinde = b.get("collect_type", "g"), len(e[6]) if len(e) > 6 and isinstance(e[6], list) else 0
    k = []
    for i, dk in enumerate(COLLECT_MINUTES, 1):
        n = toplama_miktari([*e[:7], {"cp": i}], int(e[0]), 1, icinde)
        k.append(kart(f"{dk} dakika" if dk < 60 else f"{dk // 60} saat", f"v/collect_{tur}{i - 1}.jpg", ufak=[("resim/" + tur, str(n), False)],
                      dugmeler=[dugme("Başlat", [("activate", [e[1], e[2], o.no, e[0], i])], ac="-")]))
    return {"baslik": b["name"], "metin": "Ne kadar sürsün?", "kart": k}

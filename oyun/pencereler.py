"""Godot köyünün pencereleri: içeriği sunucu hazırlar, godot/betik/pencere.gd hepsini aynı biçimde çizer (docs/YOL_HARITASI_GODOT.md, G5).

Pencere: {baslik, metin, kart: [kart(...)], sekme: [[yazı, pencere]]}. Karttaki düğmenin komutları istemcinin command.php'ye yolladığı
komutların aynısıdır; basılınca gönderilir ve pencere yeniden istenir. Yalnız oyunun kendi resimleri kullanılır.
"""

import io
import re

from flask import request, send_file

from oyun import bayram_hedefleri, gorev_karti, gunluk_odul, hedefler, koleksiyon
from oyun.config import get_client_game_config
from oyun.istemci import _oturumdaki_kayit
from oyun.kayit import save_lock
from oyun.dukkan import KAYNAK_ADI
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
        klasor = {"paket": "externalized/UnitPacks/buttons/", "ocak": "externalized/IslandForge/",
                  "gun": "externalized/DailyBonus/imgs/", "hazine": "externalized/UnitPacks/",
                  "pvp": "externalized/popup_elements/popup_pvp/", "kazan": "externalized/SoulMixer/",
                  "seviye": "externalized/PopupLevelUp/",
                  "yardim": "externalized/popup_elements/popup_help_soul_mixer/"}.get(on)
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
    """Köy ekranında düğmesi olmayan pencereler, oyunun kendi resimleriyle. rozet: alınmayı bekleyen ödül sayısı."""
    gorev = sum(hedefler.bitti(o.kayit, h) for h in hedefler.etkin(o.kayit, o.harita, o.ayar))
    parca = sum(bool(koleksiyon.takas(o.kayit, c)) for c in range(1, len(koleksiyon.tablo()) + 1))
    return {"baslik": "Menü", "duzen": "menu", "kart": [
        {**kart(ad, f"v/{resim}.jpg", dugmeler=[dugme("Aç", ac=ac)]), "rozet": n} for ad, resim, ac, n in (
            ("Görevler", "quest_siege", "gorevler", gorev), ("Koleksiyonlar", "quest_treasure", "koleksiyonlar", parca),
            ("Birlik takımları", "alert_allies", "birlikler", 0), ("Teklifler", "tournament_weekly_gold", "teklifler", 0),
            ("Dart", "help_dragon_nest", "dart", 0), ("Günlük ödül", "TESORO", "gunluk", 0))]}


@pencere("gorevler")
def gorevler(o):
    """PopupGoals: etkin görevler; biten görevin ödülü buradan alınır (AbstractGoal/checkComplete, rewardMission)."""
    k, son_gun = [], bayram_hedefleri.son_gunler()
    for h in hedefler.etkin(o.kayit, o.harita, o.ayar):
        adim, n = hedefler.istenen(h)[2], hedefler.yapilan(o.kayit, h)
        tamam = hedefler.bitti(o.kayit, h)
        no = int(h["id"])
        d = [dugme("Ödülü al", [("complete_mission", [no, 0]), ("reward_mission", [o.no, no])])] if tamam else []
        baslik, yazi = gorev_karti.yazi(h, o.binalar)
        bayram = son_gun.get(no)
        if bayram:
            baslik, yazi = bayram[0], f"{bayram[1]} yapısı kur."
        if tamam:
            yazi = "Tamamlandı!"
        kesit = gorev_karti.kesit(h, o.binalar)
        k.append({**kart(baslik, "kesit/" + kesit if kesit else "", yazi, (adim if tamam else min(n, adim), adim), (), d),
                  "odul": int(h.get("reward") or 0), "son": bayram[2] if bayram else ""})
    k.sort(key=lambda x: not x["dugme"])  # ödülü hazır olanlar başta
    hazir = [x for x in k if x["dugme"]]
    hepsi = [dugme("Hepsini al", [(c["cmd"], c["args"]) for x in hazir for c in x["dugme"][0]["komut"]])] if len(hazir) > 1 else []
    metin = f"{len(hazir)} görevin ödülü seni bekliyor" if hazir else "Sıradaki işlerin" if k else "Bütün görevleri tamamladın."
    return {"baslik": "Görevler", "duzen": "gorev", "kart": k, "metin": metin, "hepsi": hepsi}


DUSME_YERI = {koleksiyon.DUSMAN: "savaşta", koleksiyon.PATRON: "savaşta", koleksiyon.AKIN: "savaşta", koleksiyon.HASAT: "kaynak keserken",
              koleksiyon.SANDIK: "sandıktan", koleksiyon.ZOR: "zor adalarda"}


def dusme_yeri(c, p):
    """Eksik parçaların düştüğü yerler tek cümlede. p: [alındı, p1..p5]."""
    yer = list(dict.fromkeys(DUSME_YERI[t[1]] for t, n in zip(koleksiyon.tablo()[c - 1]["parca"], p[1:]) if not n))
    if yer == [DUSME_YERI[koleksiyon.HASAT]]:
        return "Ağaç keserken, taş ve altın çıkarırken düşer."
    yazi = ", ".join(yer[:-1]) + " ve " + yer[-1] if len(yer) > 1 else yer[0]
    return yazi[0].upper() + yazi[1:] + " düşer."


@pencere("koleksiyonlar")
def koleksiyonlar(o):
    """popupCollections: beş parçası tamamlanan koleksiyon ödülüyle değişir; tamamlanmamışı nakitle alınabilir. Seçilen koleksiyon üstte
    büyük durur (durum: hazir, eksik, var ya da alindi)."""
    k = []
    for c, t in enumerate(koleksiyon.tablo(), 1):
        p = [int(x or 0) for x in _koleksiyon(o.kayit, c)]
        odul, eldeki = o.esya(t["odul"]), sum(x > 0 for x in p[1:])
        d = []
        if koleksiyon.takas(o.kayit, c):
            d.append(dugme("Ödülü al", [("finish_collection", [c])]))
        elif not p[0]:
            n = koleksiyon.nakit(o.kayit, c)
            d.append(dugme("Nakitle al", [("finish_collection", [c, 1, n])], ("c", n)))
        durum = "hazir" if d and not d[0]["bedel"] else "var" if eldeki == 5 else "alindi" if p[0] else "eksik"
        yazi = {"hazir": "Beş parça tamam!", "var": "Parçalar tamam ama bu ödül sende zaten var."}.get(durum) or dusme_yeri(c, p)
        k.append({**kart(o.metin(t["ad"]), f"kesit/{t['odul']}", yazi, (eldeki, 5),
                         [(f"parca/{c}-{i}", f"x{p[i]}" if p[i] > 1 else "", not p[i]) for i in range(1, 6)], d),
                  "no": c, "odul": odul["name"], "durum": durum, "alindi": bool(p[0])})
    # önce alınacaklar, sonra bitmeye en yakın olanlar, sonda ödülü alınmışlar
    k.sort(key=lambda x: (x["durum"] != "hazir", x["alindi"], -x["oran"][0]))
    hazir, biten = [x for x in k if x["durum"] == "hazir"], sum(x["alindi"] for x in k)
    hepsi = [dugme("Hepsini al", [(c["cmd"], c["args"]) for x in hazir for c in x["dugme"][0]["komut"]])] if len(hazir) > 1 else []
    metin = f"{len(hazir)} ödül seni bekliyor" if hazir else f"{len(k)} koleksiyonun {biten} tanesi tamam"
    return {"baslik": o.metin(694) or "Koleksiyonlar", "duzen": "koleksiyon", "kart": k, "metin": metin, "hepsi": hepsi}


@pencere("gunluk")
def gunluk(o):
    """Beş günlük ödül (oyun/gunluk_odul.py). Ödül, istemcideki gibi düğmeden önce verilmiştir (PopupNewDailyBonus/init@1047-1090);
    "Ödülü al" istemcinin btnGet düğmesidir (onGetClicked: ödülü gösterir, kapatır). deger [1]: ödül bu girişte verildi."""
    son, k = int(o.ps.get("lastDayRewarded") or 0), []
    yeni = list(o.deger[:1]) == [1]
    tablo = gunluk_odul.tablo()
    for t in tablo:
        gun = int(t.get("reward_day", 0))
        odul = t.get("reward") or {}
        birim = next((o.esya(n)["name"] for tur, n in odul.items() if tur == "u"), "")
        kaynak = [[tur, int(n)] for tur, n in odul.items() if tur != "u"]
        yazi = birim or " ".join([str(kaynak[0][1]), KAYNAK_ADI.get(kaynak[0][0], "")] if len(kaynak) == 1 else ["Dört kaynak"])
        durum = "bugun" if gun == son and yeni else "alindi" if gun <= son else "kapali"
        k.append({**kart("Bugün" if durum == "bugun" else f"{gun}. gün", "v/gun-" + str(t.get("img") or ""), yazi), "durum": durum,
                  "ozel": gun == len(tablo), "kaynak": kaynak})
    kalan = max(0, len(tablo) - son)
    buyuk = k[-1] if k else None
    return {"baslik": "Günlük ödül", "duzen": "gunluk", "kart": k, "metin": "",
            "buyuk": buyuk and {"ust": f"{len(tablo)}. günün büyük ödülü", "ad": buyuk["yazi"], "resim": buyuk["resim"],
                                "alt": f"{kalan} gün daha gel, senin olsun!" if kalan else "Artık senin. Deponda bekliyor!"}}


@pencere("uretim")
def uretim(o):
    """PopupCollect: değirmen, ocak gibi yapılarda üretim süresi seçilir. Değerler: x, y."""
    if len(o.deger) < 2 or (e := bina_bul(o.harita, *o.deger[:2])) is None:
        return {"baslik": "Üretim", "metin": "Yapı bulunamadı."}
    b = o.esya(e[0])
    tur, icinde = b.get("collect_type", "g"), len(e[6]) if len(e) > 6 and isinstance(e[6], list) else 0
    k = []
    for i, dk in enumerate(COLLECT_MINUTES, 1):
        n = toplama_miktari([*e[:6], *(e[6:7] or [[]]), {"cp": i}], int(e[0]), 1, icinde)
        k.append({**kart(f"{dk} dakika" if dk < 60 else f"{dk // 60} saat", f"net/collect_{tur}{i - 1}", "Saatte " + f"{n * 60 // dk:,}".replace(",", "."),
                         dugmeler=[dugme("Başlat", [("activate", [e[1], e[2], o.no, e[0], i])], ac="-")]), "miktar": n})
    return {"baslik": b["name"], "duzen": "uretim", "kart": k, "kaynak": tur, "resim": f"kesit/{e[0]}",
            "metin": "Kısa süre daha hızlı kazandırır, uzun süre sen yokken çalışır."}

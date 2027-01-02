"""Görev adaları (docs/YOL_HARITASI_GODOT.md, G4): hangi ada açık, ada haritası, ödül ve ordu.

Kurallar istemcinin (1.4.07) bayt kodundan: Quest$, QuestBase, QuestIsla*, QuestBoss*, QuestCollectable*, PopupQuestsManager,
PopupLoadingQuest, IsoEngine/getCurrentArmy. Ada istemcide oynanır (godot/betik/ada.gd); kayda yalnız oyunun komutları yazılır:
start_quest, start_quest_new, set_attack_team, end_quest.
"""

import json
import os
from collections import Counter
from functools import lru_cache

from flask import request

from oyun import dukkan
from oyun.config import get_client_game_config
from oyun.ekonomi import timestamp_now
from oyun.godot import OYUN_DILI, YAZILAR, _pencereli, kaynaklar, seviye_bilgisi, tanim_satiri
from oyun.gorev_karti import _adalar
from oyun.istemci import _oturumdaki_kayit
from oyun.kayit import save_lock
from oyun.komutlar import GOREV_ARALIGI, GOREV_HAKKI
from oyun.oyuncu import get_quest_map
from oyun.pencereler import Ortam, pencere
from oyun.sunucu import app

KENDI, DUSMAN, TARAFSIZ = 0, 1, 2
ORDUDA_YOK = {"71", "73", "74", "75", "76", "88", "90"}  # köylü, yerleşimci, inek, koyun, araba, at, domuz
LIDERLIK_HEYKELI = 366  # ID_BUILDING_LEADERSHIPSTATUE: dördüncü sefer hakkı
TAKIMLI = {"100000046": 0, "100000047": 0, "100000090": 1, "100000091": 1, "100000092": 5}  # Config.QUESTS_WITH_TEAMS -> gereken tanrı/dev sayısı (QuestIslaGodGeneric amountOfGroupsRequired)
TAKIM_SINIRI = 20
SUS, DEKOR, AHIR, SANDIK, ETKIN, HEYKEL, KULE, KONAK = "1011", "411", "331", "811", "812", "813", "211", "135"
GENEL = {SUS, DEKOR, SANDIK, ETKIN, HEYKEL}
# kip -> düşman sayılmayan yapılar (mapLoaded'lar); uygarlık adalarında yalnız süs tarafsızdır, kahramanlarda yalnız kule düşmandır
TARAFSIZLAR = {"golem": GENEL | {AHIR}, "yeti": GENEL | {AHIR}, "konak": {SUS}, "kamikaze": {SUS}}
ODUL_ESYASI = {"golem": ({537: 1}, {537: 1}), "yeti": ({541: 1}, {596: 1}), "solucan": ({574: 3, 288: 1}, {600: 3, 288: 1})}  # insan, trol
SONRADAN = {"golem": (538,), "yeti": (545, 546), "solucan": (566, 567), "ejder": (946, 657, 638), "ejder2": (945, 739, 1532, 434, 725)}
SIMGE = {"golem": 538, "yeti": 545, "solucan": 566, "ejder": 657, "ejder2": 1532}
BITIS = {"golem": "POPUP_QUESTEND_GOLEM_DEFEATED", "yeti": "POPUP_QUESTEND_YETI_DEFEATED", "solucan": "POPUP_QUESTEND_ROCKDRILLER_DEFEATED",
         "ejder": "POPUP_QUESTEND_DRAGON_DEFEATED", "ejder2": "POPUP_QUESTEND_DRAGON2_DEFEATED"}
DEV_YUMURTA = "437"


def _sayi(x):
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


@lru_cache(maxsize=None)
def _esyalar(no):
    """Adanın haritasındaki eşyalar, bilinmeyenler atılmış."""
    j, durum = get_quest_map(no)
    if durum != 200:
        return ()
    L = (j.get("map") or j["maps"][0])["items"]
    return tuple(tuple(e) for e in (L.values() if isinstance(L, dict) else L))


def kalan_hak(harita, simdi):
    """Quest$/getNumQuestsAvailable: en yeniden geriye, aralarında altı saatten az fark olan seferler sayılır. (kalan, en çok)"""
    en_cok = GOREV_HAKKI - (0 if any(int(e[0]) == LIDERLIK_HEYKELI for e in harita["items"]) else 1)
    son, n = simdi, 0
    for t in sorted((t for t in harita.get("lastQuestTimes") or [] if isinstance(t, (int, float))), reverse=True):
        if son - t >= GOREV_ARALIGI:
            break
        n, son = n + 1, t
    return max(0, en_cok - n), en_cok


def kilit(o, no):
    """PopupQuestsManager: ada kapalıysa nedeni, açıksa ""."""
    g, ps = o.ayar["globals"], o.ps
    if no in g["UNLOCKED_FOREVER_QUESTS"]:
        return ""
    sira = [k for k, a in _adalar().items() if a["kip"] == "ocak"]
    if no in sira:
        onceki = sira[sira.index(no) - 1] if sira.index(no) else None
        return "" if onceki is None or _sayi((ps.get("questsRank") or {}).get(onceki)) else "Önceki adayı kazan."
    en_az = _sayi(g["QUESTS_MIN_LEVELS"].get(no))
    if int(o.harita.get("level") or 1) < en_az:
        return f"{en_az}. seviyede açılır."
    return "Önceki adayı kazan." if g["ISLE_ORDER"].index(no) > _sayi(ps.get("unlockedQuestIndex")) else ""


def odul(ayar, no, zorluk):
    """QuestBase/getReward: kazanılırsa toplanan altının tamamı."""
    g = ayar["globals"]
    return int(_sayi((g["QUEST_GOLD_REWARD"].get(_adalar()[no]["etiket"]) or {}).get("g")) * g["QUEST_GOLD_REWARD_MULTYPLIERS"][zorluk - 1])


def ordu(harita, binalar):
    """IsoEngine/getCurrentArmy: haritada duran savaşçılar (yapıların içindekiler gelmez)."""
    return [int(e[0]) for e in harita["items"] if binalar.get(str(e[0]), {}).get("type") == "u" and binalar[str(e[0])]["subcat_functional"] not in ORDUDA_YOK]


def takim_adaylari(o):
    """SelectionTeamWindow/parseUnits: harita, depo ve yapıların içindeki bütün savaşçılar: {no: adet}."""
    n = Counter(ordu(o.harita, o.binalar))
    for e in o.harita["items"]:
        n.update(int(x) for x in dukkan._icindekiler(e))
    for i, adet in enumerate(o.ps.get("gifts") or []):
        n[i] += _sayi(adet)
    return {no: adet for no, adet in n.items() if adet > 0 and o.esya(no).get("type") == "u" and o.esya(no)["subcat_functional"] not in ORDUDA_YOK}


def taraf(ada, e, b, kendi):
    """mapLoaded: eşyanın tarafı. kendi: oyuncuya verilecek kurtarılmış birliklerden kalanlar (sayarak azalır)."""
    if b["type"] == "u":
        if kendi.get(b["id"], 0):
            kendi[b["id"]] -= 1
            return KENDI
        return DUSMAN
    if ada["kip"] == "kahraman":
        return DUSMAN if b["subcat_functional"] == KULE else TARAFSIZ
    if ada["kip"] in ("ejder", "ejder2"):  # birinci ejderde yalnız dev yumurta, ikincide hiçbiri (yumurtalar sonradan gelir)
        return DUSMAN if b["id"] == DEV_YUMURTA else TARAFSIZ
    return TARAFSIZ if b["subcat_functional"] in TARAFSIZLAR.get(ada["kip"], GENEL) else DUSMAN


def simge(no, binalar):
    """Kartın resmi: patron, konak ya da adanın en dayanıklı düşmanı."""
    a = _adalar()[no]
    if a["kip"] in SIMGE:
        return SIMGE[a["kip"]]
    L = [binalar[str(e[0])] for e in _esyalar(no) if str(e[0]) in binalar]
    if a["kip"] in ("konak", "kamikaze"):
        return next(int(b["id"]) for b in L if b["subcat_functional"] == KONAK)
    return int(max((b for b in L if b["type"] == "u" and b["id"] not in a["kendi"]), key=lambda b: (float(b["life"] or 0), int(b["id"])))["id"])


def _soz(o, ad):
    return next((" ".join(m["text"].split()) for m in o.ayar["localization_strings"] if m["name"] == ad), "")


@pencere("adalar")
def adalar(o):
    """PopupQuestsManager ve PopupLoadingQuest bir arada: ada seçilir, zorluk seçilir, sefere çıkılır."""
    from oyun.pencereler_teklif import ada_bitisi
    hak, en_cok = kalan_hak(o.harita, timestamp_now())
    rutbe = o.ps.get("questsRank") if isinstance(o.ps.get("questsRank"), dict) else {}
    k = []
    for no, a in _adalar().items():
        if a["kip"] == "ocak" and not ada_bitisi(o):
            continue
        r = min(3, _sayi(rutbe.get(no)))
        takim = []
        if no in TAKIMLI:
            takim = [[n, o.esya(n)["name"], adet, _tanri(o.esya(n))] for n, adet in sorted(takim_adaylari(o).items(), key=lambda x: -_sayi(o.esya(x[0])["life"]))]
        k.append({"no": no, "ad": o.esya(a["yapi"])["name"], "resim": f"kesit/{simge(no, o.binalar)}", "yazi": _soz(o, a["soz"]) if a["kip"] != "golem"
                  else "Dört kudret taşını uyandır, Golem'i yen!", "kilit": kilit(o, no), "yildiz": r, "secili": min(3, r + 1),
                  "odul": [odul(o.ayar, no, z) for z in (1, 2, 3)], "takimli": no in TAKIMLI, "gereken": TAKIMLI.get(no, 0), "takim": takim, "dugme": [], "sure": 0})
    return {"baslik": "Adalar", "metin": "", "kart": k, "hak": hak, "en_cok": en_cok, "ordu": len(ordu(o.harita, o.binalar)),
            "hak_sozu": _soz(o, "QUEST_COOLDOWN_REMINDER").replace("#0#", str(en_cok))}


def _tanri(b):
    return bool({"god", "colossus"} & set(str(b.get("groups") or "").replace(",", " ").split()))


def ada_bilgisi(kayit, no, zorluk, takim=None):
    """godot.koy_bilgisi biçiminde ada; esya satırının 13. değeri taraftır. ada: kuralların istediği sayılar."""
    o, a = Ortam(kayit), _adalar()[no]
    kendi = {n: 10 ** 6 if adet < 0 else adet for n, adet in a["kendi"].items()}
    esya, altin = [], set()
    for e in _esyalar(no):
        b = o.binalar.get(str(e[0]))
        if b is None or b["type"] == "t":
            continue
        t = taraf(a, e, b, kendi)
        if t == DUSMAN and b["type"] == "u" and _sayi(b["attack"]) > 0 and not _sayi(b["collect"]):  # QuestBase/checkGoldUnit
            altin.add(int(b["id"]))
        esya.append([int(e[0]), int(e[1]), int(e[2]), int(e[3] or 0), 1, 0, 0, 1, 0, None, [int(x) for x in e[6]] if len(e) > 6 and isinstance(e[6], list) else [], [], t])
    asker = ordu(o.harita, o.binalar) if takim is None else takim
    arazi = str(a["arazi"])
    gerekli = {str(e[0]) for e in esya} | {arazi} | {str(n) for e in esya for n in e[10]} | {str(n) for n in SONRADAN.get(a["kip"], ())} | {str(n) for n in asker}
    tanim = {k: tanim_satiri(o.binalar[k], o.binalar) for k in gerekli & set(o.binalar)}
    g = o.ayar["globals"]
    rutbe = _sayi((o.ps.get("questsRank") or {}).get(no)) if isinstance(o.ps.get("questsRank"), dict) else 0
    irk = 0 if (o.harita.get("race") or "h") == "h" else 1
    ilk = rutbe < zorluk
    return {"ad": o.esya(a["yapi"])["name"], "esya": esya, "tanimsiz": sorted(gerekli - set(tanim)), "tanim": tanim, "arazi": arazi, "zemin": [],
            "seviye": o.harita.get("level"), "kaynak": kaynaklar(kayit, o.harita), "simdi": timestamp_now(), "kasaba": 0,
            "savas": {"irk": o.harita.get("race") or "h", "dusman": [], "tum": [], "soz": {}}, "binici": {}, "arazi_bedeli": [],
            "asama": seviye_bilgisi(o.harita, o.ayar), "dogal": {}, "degisken": [], "pencereli": {}, "gerekli": sorted(tanim),
            "kuyruk_no": 0, "nufus": 0, "azami_nufus": 0, "gorev_turleri": [], "odul_bekleyen": 0, "gunluk_odul": False,
            "yazi": {k: o.metin(n) for k, n in YAZILAR.items()},
            "ada": {"no": no, "kip": a["kip"], "zorluk": zorluk, "kare": a["kare"], "bas": a["bas"], "asker": asker, "altin": sorted(altin),
                    "xp": {k: _sayi(o.binalar[k].get("collect_xp")) for k in tanim},
                    "en_cok_xp": g["MAX_XP_GOD_QUEST"] if no in g["UNLOCKED_FOREVER_QUESTS"] else g["MAX_XP_QUEST"],
                    "odul": 0 if a["kip"] == "ocak" else odul(o.ayar, no, zorluk),
                    "kurtarma": 70 if a["kurtarma"] == "BOSS" else 60, "esya_odulu": ODUL_ESYASI.get(a["kip"], ({}, {}))[irk],
                    "ilk": ilk,
                    "sirali": a["kip"] != "ocak", "soz": _soz(o, a["soz"]), "bitis": _soz(o, BITIS.get(a["kip"], "POPUP_QUESTEND_WIN")),
                    "odul_adi": {str(n): o.esya(n)["name"] for n in ODUL_ESYASI.get(a["kip"], ({}, {}))[irk]}}}


@app.route("/godot/ada")
def godot_ada():
    """no, zorluk ve takımlı adada takim=numara:adet,...; ada açık değilse ya da hak kalmadıysa 409."""
    _, kayit = _oturumdaki_kayit()
    if kayit is None:
        return {"hata": "Önce imparatorluğa girilmeli."}, 401
    no, zorluk = request.args.get("no", ""), _sayi(request.args.get("zorluk", 1))
    if no not in _adalar() or not 1 <= zorluk <= 3:
        return {"hata": "Böyle bir ada yok."}, 404
    with save_lock:
        o = Ortam(kayit)
        rutbe = _sayi((o.ps.get("questsRank") or {}).get(no)) if isinstance(o.ps.get("questsRank"), dict) else 0
        neden = kilit(o, no) or ("Önce kolayını kazan." if zorluk > rutbe + 1 else "")
        if neden:
            return {"hata": neden}, 409
        takim = None
        if no in TAKIMLI:
            takim = takim_oku(o, no, request.args.get("takim", ""))
            if isinstance(takim, str):
                return {"hata": takim}, 409
        return ada_bilgisi(kayit, no, zorluk, takim)


def takim_oku(o, no, metin):
    """Seçilen takım: [no...]; kurala uymuyorsa nedeni (SelectionTeamWindow)."""
    var, L = takim_adaylari(o), []
    for p in metin.split(","):
        n, _, adet = p.partition(":")
        n, adet = _sayi(n), _sayi(adet)
        if adet > 0:
            if adet > var.get(n, 0):
                return "Bu birlik sende yok."
            L += [n] * adet
    if not L:
        return "En az 1 birlik seçmelisin."
    if len(L) > TAKIM_SINIRI:
        return f"En çok {TAKIM_SINIRI} birlik seçebilirsin."
    gereken = TAKIMLI[no]
    return L if sum(_tanri(o.esya(n)) for n in L) >= gereken else f"En az {gereken} tanrı ya da dev gerekiyor."

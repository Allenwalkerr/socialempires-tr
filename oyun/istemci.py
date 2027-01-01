"""İstemcinin oyun sunucusuna yaptığı istekler (dynamicUrl altındaki uçlar)."""

import hashlib
import hmac
import json
import random
import traceback

from flask import jsonify, redirect, request

from oyun import ada as Ada
from oyun import gunlukler, pvp_yeni
from oyun import turnuva as Turnuva
from oyun.config import get_client_game_config, get_game_config, kompu_teklifi
from oyun.ekonomi import timestamp_now
from oyun.kayit import (gecerli_uid, neighbor_session, save_lock, save_session,
                        session as kayit_oturumu)
from oyun.kayit_semasi import saldiri_sonuclari
from oyun.komutlar import command, depo_ekle, listeye_ekle, paket_gecmisini_sil, yer_bildir
from oyun.oyuncu import get_neighbor_info, get_player_info, get_quest_map
from oyun.sunucu import OYUN_DILI, app

DINAMIK = "/dynamic.flash1.dev.socialpoint.es/appsfb/socialempiresdev/srvempires"


# İstemcinin "servis" isteklerinde (kompu, hata bildirimi, turnuva) kullandığı
# HMAC-SHA256 anahtarı (istemcideki Config.SERVER_KEY). Yanıt imzasızsa
# istemci kompu yanıtlarını yok sayar.
SUNUCU_ANAHTARI = b"3m0d3pwiupoetn7ysa02"


def imzali(veri):
    govde = json.dumps(veri, separators=(",", ":"), ensure_ascii=False)
    imza = hmac.new(SUNUCU_ANAHTARI, govde.encode("utf-8"), hashlib.sha256).hexdigest()
    return app.response_class(f"{imza};{govde}", mimetype="text/plain")


def servis_govdesi():
    """`data` alanı: "<imza>;<json>" (hata ayıklamada yalnızca json)."""
    ham = request.values.get("data", "")
    if ";" in ham and not ham.lstrip().startswith("{"):
        ham = ham.split(";", 1)[1]
    try:
        veri = json.loads(ham) if ham else {}
    except json.JSONDecodeError:
        return {}
    return veri if isinstance(veri, dict) else {}  # denetim SNK-04: [1] ya da "x" gövdesi .get'te 500 veriyordu


def _istek_tami(ad, varsayilan):
    """İstek değerini tamsayıya çevirir; bozuksa varsayılan (SNK-04: int('abc') 500 veriyordu)."""
    try:
        return int(request.values.get(ad) or varsayilan)
    except (TypeError, ValueError, OverflowError):
        return varsayilan


@app.route(DINAMIK + "/track_game_status.php", methods=["POST"])
def track_game_status_response():
    print("track_game_status:", request.values.get("status", ""))
    return ("", 200)


def _oturumdaki_kayit():
    from flask import session as oturum
    uid = oturum.get("USERID") or request.values.get("USERID", "")
    return (uid, kayit_oturumu(uid)) if gecerli_uid(uid) else (uid, None)


def _oyuncu_seviyesi(kayit):
    """Oyuncunun seviyesi (DNT-51: istemciye yalnızca bu seviyeye gelmiş hedefler gider); yoksa None."""
    try:
        return int(kayit["maps"][0].get("level", 1)) if kayit else None
    except (KeyError, IndexError, TypeError, ValueError):
        return None


KAYNAK_GUNU = "kaynakYenilemeGunu"  # privateState: {"kasaba no": son yenilendiği gün "YYYY-AA-GG"}


def _kaynak_gunleri(kayit):
    gunler = (kayit or {}).get("privateState", {}).get(KAYNAK_GUNU)
    return gunler if isinstance(gunler, dict) else {}


def kaynak_bayraklari(kayit, bugun=None):
    """Sahibinin kararı (12.11.2026, "Günde bir yenilensin"): istemci kendi köyündeki ağaç, taş ve altını kasaba başına
    günde bir yeniler (oyun/swf_yama.py kaynaklari_gunde_bir: globals.NUM_TREE_CLUSTERS[Base.Main.townID]). Config
    sayfa açılışında bir kez gelir (Base/loadGameConfigSuccess), kasaba değişince yeniden istenmez; bu yüzden her kasabanın
    bayrağı birlikte gider: o gün yenilenmemişse 1. Kayıttaki kasabalardan bir fazlası (yeni alınan kasaba) da 1."""
    from oyun.config import yerel_bugun
    gun = (bugun or yerel_bugun()).isoformat()
    gunler = _kaynak_gunleri(kayit)
    sayi = len((kayit or {}).get("maps") or []) + 1
    return tuple(0 if gunler.get(str(i)) == gun else 1 for i in range(sayi))


# Oyuncuya son config'te giden bayraklar (bellekte; uid -> liste). İstemci her kasabayı oturumda en çok bir kez yeniler
# (oyun/swf_yama.py oturum işareti); sunucu da aynı kuralla izlenir: izin giden ve henüz kullanılmamış kasaba.
_GIDEN_BAYRAKLAR = {}


def kaynak_bayraklari_gitti(uid, bayraklar):
    _GIDEN_BAYRAKLAR[str(uid)] = list(bayraklar)


def kaynak_yenilendi(kayit, kasaba, bugun=None, uid=None):
    """Kendi kasabasının haritası yüklendi (get_player_info). İstemci bu yüklemede kaynakları yenilediyse (son config'te
    o kasabaya izin gitti ve bu oturumda kullanılmadı) yenilenme günü bugün olur. Gün config'te değil burada yazılır:
    config'ten sonra yarıda kalan açılış günü harcamaz; izin gitmeyen yükleme (gece yarısını geçen oturumda komşudan
    dönüş) de yeni günü harcamaz (#82 incelemesi). Config gitmeden gelen yükleme (sunucu oturum ortasında yeniden
    başladı) günü yazmaz: istemcideki bayrak bilinmez, en kötüsü bir yenileme fazladan olur. Kilit altında çağrılır.
    Gün değiştiyse True (kayıt yazılmalı)."""
    from oyun.config import yerel_bugun
    if uid is not None:
        giden = _GIDEN_BAYRAKLAR.get(str(uid))
        if not giden or not 0 <= int(kasaba) < len(giden) or not giden[int(kasaba)]:
            return False
        giden[int(kasaba)] = 0  # istemci bu oturumda bu kasabayı bir daha yenilemez
    gunler = _kaynak_gunleri(kayit)
    anahtar, gun = str(int(kasaba)), (bugun or yerel_bugun()).isoformat()
    if gunler.get(anahtar) == gun and kayit.get("privateState", {}).get(KAYNAK_GUNU) is gunler:
        return False
    gunler[anahtar] = gun
    kayit.setdefault("privateState", {})[KAYNAK_GUNU] = gunler
    return True


# MapInitializer$/cleanBorderTiles (1.4.07 @0-86): orta 3×3 büyük karonun dışındaki halka (x ya da y 20'den küçük ya da
# 79'dan büyük). safeAreaClean@240-507 halkadaki binaları satar, oyuncunun ırkından kendi birliklerini geri çeker (saveUnit),
# hayvanlara (SUBCATFUNC_UNIT_COW, BOAR, SHEEP, HORSE) dokunmaz. Kaynak yenilemesi olmayan açılışta istemci bu temizliği
# atlar (oyun/swf_yama.py KAYNAK_ATLA). Hikâye görevinin kampı bir kez kurulur, bitince 4 saat sonra yenisi gelir (DNT-72,
# swf_yama.py KAMP_KURALI): bu açılışta yeni kamp kurulacaksa biten kampın kalıntısını (duvar, mağara) sunucu siler,
# yoksa kamplar üst üste eklenirdi. Haritada süren kamp varsa ona dokunulmaz.
KAYNAK_KIMLIKLERI = frozenset((19, 20, 21, 69, 70, 71, 72, 73, 74, 75, 76, 80, 81))  # ağaç, taş, altın, yenilenen ocaklar
HAYVAN_TURLERI = frozenset(("74", "75", "88", "90"))
# Kampın birlikleri MapInitializer$/getEnemyIds'ten gelir (QuestsInMap$/spawnSavedQuest @828-880): kasaba insansa
# (currentRace == FACTION_HUMAN 'h') trol birlikleri (Constants ID_UNIT_TROLL_1..8, RHINORIDER, HEALER), değilse
# insan birlikleri (ID_UNIT_FOOTMAN/ARCHER/MOUNTED_1..4, CLERIC_HEALER, CLERIC_MONK). Sunucu yalnızca bunları siler:
# kayıtta birliğin sahibi (istemcideki PlayerID) yok; oyuncunun başka ırktan birlikleri (kurt, yeti, golem...) halkaya
# yürümüş olabilir, onlar kalır (#84 incelemesi).
KAMP_TROLLERI = frozenset((525, 526, 527, 530, 531, 528, 529, 547, 601, 590))
KAMP_INSANLARI = frozenset((509, 516, 512, 510, 517, 513, 511, 518, 514, 539, 540, 541, 502, 569))


KAMP_ARASI = 14400  # 1.4.07 Config.TIMER_OGRES_VILLAGE (sn)
SUBCATFUNC_TREASURE = "811"  # IsoEngine/addElement@1484-1506: bu türden bina eTreasureChest olur


def kamp_kurulacak(harita, simdi=None):
    """İstemci bu açılışta yeni kamp kuracak mı (swf_yama.py KAMP_KURALI ile aynı koşul): son görevin üstünden 4 saat
    geçti, haritada sandık yok ve yeni tür görev kurulmuş sayılmıyor."""
    from oyun.config import get_item_from_id
    try:
        son = int(harita.get("timestampLastTreasure") or 0)
    except (TypeError, ValueError):
        son = 0
    if (timestamp_now() if simdi is None else simdi) - son < KAMP_ARASI:
        return False
    if (harita.get("currentQuestVars") or {}).get("spawned"):
        return False
    return not any(str((get_item_from_id(e[0]) or {}).get("subcat_functional")) == SUBCATFUNC_TREASURE
                   for e in harita.get("items", []) if e)


def eski_gorev_durumunu_sil(harita):
    """currentQuestVars bir göreve aittir (komutlar.py set_quest_var görev numarasını yanına yazar). Numara değiştiyse ya
    da hiç yazılmamışsa (DNT-72'den önceki kayıt) boşaltılır: biten görevin "spawned" işareti kalsa istemci sıradaki kampı
    kurulmuş sanır, kamp bir daha gelmezdi. Silindiyse True."""
    if not harita.get("currentQuestVars") or harita.get("currentQuestVarsGorev") == harita.get("idCurrentTreasure", 0):
        return False
    harita["currentQuestVars"] = {}
    harita.pop("currentQuestVarsGorev", None)
    return True


def halkadaki_kampi_temizle(harita):
    """Halkada, oyuncunun genişlemediği büyük karolardaki binaları ve kampın birliklerini kayıttan siler; kaç öğe
    silindi."""
    from oyun.config import get_item_from_id
    acik = {int(e) for e in harita.get("expansions") or [] if str(e).lstrip("-").isdigit()}
    irk = harita.get("race") or "h"
    kamp_birlikleri = KAMP_TROLLERI if irk == "h" else KAMP_INSANLARI
    kalan, silinen = [], 0
    for e in harita.get("items", []):
        try:
            kimlik, x, y = int(e[0]), int(e[1]), int(e[2])
        except (TypeError, ValueError, IndexError):
            kalan.append(e)
            continue
        halkada = not (20 <= x <= 79 and 20 <= y <= 79)
        buyuk_karo = (y // 20) * 5 + x // 20 + 1
        esya = get_item_from_id(kimlik) or {}
        korunur = (kimlik in KAYNAK_KIMLIKLERI or str(esya.get("subcat_functional")) in HAYVAN_TURLERI
                   or (esya.get("type") == "u" and kimlik not in kamp_birlikleri))
        if halkada and buyuk_karo not in acik and not korunur:
            silinen += 1
            continue
        kalan.append(e)
    if silinen:
        harita["items"] = kalan
    return silinen


@app.route(DINAMIK + "/get_game_config.php", methods=["GET", "POST"])
def get_game_config_response():
    # İstemcinin dil ayarından bağımsız olarak metinler OYUN_DILI'nde gönderilir.
    uid, kayit = _oturumdaki_kayit()
    seviye = _oyuncu_seviyesi(kayit)
    yenile = kaynak_bayraklari(kayit)
    if kayit is not None:
        kaynak_bayraklari_gitti(uid, yenile)
    try:
        return get_client_game_config(OYUN_DILI, seviye=seviye, kaynak_yenile=yenile)
    except Exception:
        traceback.print_exc()
        print(" ! Ceviri config'i uretilemedi; Ingilizceye donuluyor")
        return get_client_game_config("en", seviye=seviye, kaynak_yenile=yenile)


@app.route(DINAMIK + "/get_player_info.php", methods=["POST"])
def get_player_info_response():
    uid = request.values.get("USERID", "")
    kullanici = request.values.get("user")
    harita_no = _istek_tami("map", 0)
    # Kasaba değiştirince (TownManager$/loadTown@120-132) istemci kendi kimliğini user olarak yollar ve komut numarasını
    # 1'e alır (Base/realLoadMap@61-103): bu da kendi haritasıdır. Komşu sayılırsa açık kasaba değişmez, paketleri
    # "tekrar" sanılıp atılır, kaynak günü yazılmaz (DNT-73).
    if kullanici is None or (gecerli_uid(uid) and kullanici == uid):
        paket_gecmisini_sil(uid)
        kayit = kayit_oturumu(uid) if gecerli_uid(uid) else None
        if kayit is None:
            return ({"result": "error"}, 404)  # SNK-04: bilinmeyen kimlik 500 veriyordu
        with save_lock:  # get_player_info günlük ödülü kayda yazabilir (KAR-24): komutlarla aynı kilit
            yer_bildir(uid, True)  # DNT-49: kendi adası yüklendi
            kompu_donemini_guncelle(kayit)
            # yüklenecek kasaba: get_player_info aralık dışı numarayı 0'a indirir (oyun/oyuncu.py; #82 incelemesi)
            kasaba = harita_no if 0 <= harita_no < len(kayit.get("maps") or []) else 0
            h = kayit["maps"][kasaba]
            degisti = eski_gorev_durumunu_sil(h)
            if kaynak_yenilendi(kayit, kasaba, uid=uid):
                degisti = True  # gün hemen kalıcı olsun (komut gelmeden sunucu kapanabilir)
            elif kamp_kurulacak(h) and halkadaki_kampi_temizle(h):
                degisti = True  # istemci bu açılışta halkayı temizlemez; temizlenmiş harita gider
            if degisti:
                save_session(uid)
            return (get_player_info(uid, harita_no), 200)
    if gecerli_uid(uid):
        # DNT-49: Base/realLoadMap @129-169 user'ı yalnızca loadMapParams.userId doluysa ekler: komşu ya da görev haritası
        yer_bildir(uid, False)
    if neighbor_session(kullanici) is None and kullanici.startswith("100000"):
        return get_quest_map(kullanici)  # görev (quest) haritası
    return (get_neighbor_info(kullanici, harita_no), 200)


@app.route(DINAMIK + "/sync_error_track.php", methods=["POST"])
def sync_error_track_response():
    print("sync_error_track:", request.values.get("error", ""), dict(request.values))
    return ("", 200)


@app.route("/null")
def flash_sync_error_response():
    sp_ref_cat = request.values.get('sp_ref_cat', '')
    reason = "reload"

    if sp_ref_cat == "flash_sync_error":
        reason = "reload On Sync Error"
    elif sp_ref_cat == "flash_reload_quest":
        reason = "reload On End Quest"
    elif sp_ref_cat == "flash_reload_attack":
        reason = "reload On End Attack"

    print("flash_sync_error", reason, ". --", request.values)
    return redirect("/play.html")

@app.route(DINAMIK + "/command.php", methods=["POST"])
def command_response():
    uid = request.values.get("USERID", "")
    # Biçim: <64 karakter imza>;<JSON>
    paket = request.values.get("data", "")
    if len(paket) < 65 or paket[64] != ";":
        print(" ! Gecersiz komut paketi (imza;veri bicimi bozuk)")
        return ({"result": "error"}, 400)
    try:
        veri = json.loads(paket[65:])
    except json.JSONDecodeError as hata:
        print(f" ! Komut JSON'u cozulemedi: {hata}")
        return ({"result": "error"}, 400)
    if not isinstance(veri, dict) or not isinstance(veri.get("commands", []), list):  # SNK-04
        print(" ! Komut paketi bicimi bozuk (commands listesi bekleniyordu)")
        return ({"result": "error"}, 400)
    if kayit_oturumu(uid) is None:
        return ({"result": "error"}, 404)
    with save_lock:  # aynı anda gelen komutlar kaydı ezmesin
        command(uid, veri)
    return ({"result": "success"}, 200)


# ---------------------------------------------------------------------------
# Birlik paketleri: istemci, paketten çıkacak birlikleri bu sayılarla seçer (UnitPacksManager/selectUnits)
# ---------------------------------------------------------------------------

PAKET_SAYI_SINIRI = 100  # MAX_PACKS_ALLOWED_TO_BUY (8) × units_given; bozuk istekte büyük liste dönmesin


@app.route(DINAMIK + "/get_up_data.php", methods=["POST"])
def get_up_data_response():
    """{n} -> data: n tane [r0, r1, r2] (0 ≤ r < 1): paket türü, kategori, kategorideki birlik."""
    if kayit_oturumu(request.values.get("USERID", "")) is None:
        return imzali({"result": "error"})
    try:
        n = int(servis_govdesi().get("n", 1))
    except (TypeError, ValueError):
        n = 1
    n = max(1, min(PAKET_SAYI_SINIRI, n))
    return imzali({"result": "success", "data": [[random.random() for _ in range(3)] for _ in range(n)]})


# ---------------------------------------------------------------------------
# Büyücünün İksirleri (kompu): şans oyunu
# ---------------------------------------------------------------------------

KOMPU_SANSLARI = (1 / 30, 1 / 5, 1.0)  # çırak, kalfa, başbüyücü


def kompu_donemini_guncelle(kayit):
    """Yeni 30 günlük dönemde iksir sayacı sıfırlanır."""
    teklif = kompu_teklifi()
    ps = kayit["privateState"]
    if teklif and ps.get("kompuOfferId") != teklif["id"]:
        ps.update(kompuOfferId=teklif["id"], kompuSpells=0, kompuSteps=[], kompuLastTimeStamp=-1)


def kompu_dene(kayit, indeks, no):
    """Bir deneme: iksir tuttu mu; deneme yapılamıyorsa None."""
    teklif = kompu_teklifi()
    if teklif is None:
        return None
    kompu_donemini_guncelle(kayit)
    ps = kayit["privateState"]
    indeks = max(0, min(2, indeks))
    bedel = (get_game_config()["globals"].get("KOMPU_WIZZARD_COSTS") or [{}, {}, {}])[indeks]
    harita = kayit["maps"][no % len(kayit["maps"])]
    altin, cash = int(bedel.get("g", 0)), int(bedel.get("c", 0))
    son = int(ps.get("kompuLastTimeStamp", -1) or -1)
    # İstemci bunları zaten denetler; buraya gelmesi değiştirilmiş istemci demektir.
    if (int(harita.get("coins", 0)) < altin or int(kayit["playerInfo"].get("cash", 0)) < cash
            or teklif["id"] in ps.get("kompuCompleted", [])
            or (son > 0 and timestamp_now() - son < int(teklif["timer_between"]))):
        return None
    harita["coins"] = int(harita.get("coins", 0)) - altin
    kayit["playerInfo"]["cash"] = int(kayit["playerInfo"].get("cash", 0)) - cash
    ps["kompuLastTimeStamp"] = timestamp_now()
    basari = random.random() < KOMPU_SANSLARI[indeks]
    if basari:
        ps["kompuSpells"] = iksir = int(ps.get("kompuSpells", 0) or 0) + 1
        adimlar = ps.setdefault("kompuSteps", [])
        for odul in teklif["rewards"]:
            if int(odul["cost"]) == iksir and iksir not in adimlar:
                adimlar.append(iksir)
                depo_ekle(kayit, int(odul["unit"][0]))
        if iksir >= max(int(o["cost"]) for o in teklif["rewards"]):
            listeye_ekle(ps, "kompuCompleted", teklif["id"])
    return basari


def kompu_cabuk(kayit):
    """Bekleme süresi nakitle biter; yetmiyorsa False."""
    teklif = kompu_teklifi()
    if teklif is None or int(kayit["playerInfo"].get("cash", 0)) < int(teklif["hurry_up_cost"]):
        return False
    ps = kayit["privateState"]
    kayit["playerInfo"]["cash"] = int(kayit["playerInfo"].get("cash", 0)) - int(teklif["hurry_up_cost"])
    ps["kompuLastTimeStamp"] = max(-1, int(ps.get("kompuLastTimeStamp", -1)) - int(teklif["timer_between"]))
    return True


@app.route(DINAMIK + "/kompu_try.php", methods=["POST"])
def kompu_try_response():
    """{index, town} -> data: true (iksir tuttu) / false."""
    uid = request.values.get("USERID", "")
    kayit, veri = kayit_oturumu(uid), servis_govdesi()
    if kayit is None:
        return imzali({"result": "error"})
    with save_lock:
        basari = kompu_dene(kayit, int(veri.get("index", 0) or 0), int(veri.get("town", 0) or 0))
        if basari is None:
            return imzali({"result": "error"})
        save_session(uid)
    return imzali({"result": "success", "data": basari})


@app.route(DINAMIK + "/kompu_hurry_up.php", methods=["POST"])
def kompu_hurry_up_response():
    """Bekleme süresini cash ile atla."""
    uid = request.values.get("USERID", "")
    kayit = kayit_oturumu(uid)
    with save_lock:
        if kayit is None or not kompu_cabuk(kayit):
            return imzali({"result": "error"})
        save_session(uid)
    return imzali({"result": "success", "data": True})


# ---------------------------------------------------------------------------
# Diğer servisler
# ---------------------------------------------------------------------------

@app.route(DINAMIK + "/register_found_item.php", methods=["POST"])
def register_found_item_response():
    """Kayıp hayvan/eşya bulundu (bina 91+tür haritadan kalkar). İmzasız istek."""
    uid = request.values.get("sender_id") or request.values.get("USERID", "")
    kayit = kayit_oturumu(uid)
    tur = _istek_tami("item_id", 1)
    if kayit is not None:
        with save_lock:
            for harita in kayit["maps"]:
                esya = next((e for e in harita["items"] if e[0] == 91 + tur), None)
                if esya:
                    harita["items"].remove(esya)
                    break
            save_session(uid)
    return jsonify({"id": timestamp_now()})


@app.route(DINAMIK + "/report_error.php", methods=["POST"])
def report_error_response():
    """İstemci hatası: saves/istemci_hatalari.jsonl'a yazılır."""
    gunlukler.ekle("istemci_hatalari.jsonl", json.dumps(servis_govdesi(), ensure_ascii=False) + "\n")
    return imzali({"result": "success", "data": {}})


@app.route(DINAMIK + "/clean_assaults.php", methods=["POST"])
def clean_assaults_response():
    """İstemci aynı işi clean_attacks komutuyla yapar; uç yalnızca sessiz kalsın diye."""
    return imzali({"result": "success", "data": {}})


@app.route(DINAMIK + "/get_continent_ranking.php", methods=["GET", "POST"])
def get_continent_ranking_response():
    """Dünya haritası: [{posicion, user_id, name, level, race, pic}, ...], [0].nivel = kıta no."""
    uid = request.values.get("USERID", "")
    kayit = kayit_oturumu(uid)
    if kayit is None:
        return {"continent": []}
    if request.values.get("worldChange") == "1" or request.values.get("relocate") == "1":
        with save_lock:
            if request.values.get("worldChange") == "1":
                Ada.sonraki_kita(kayit)
            if request.values.get("relocate") == "1":
                Ada.yer_degistir(kayit)
            save_session(uid)
    kita = _istek_tami("level_id", 0) or None
    return {"world_id": Ada.dunya_kimligi(kayit), "continent": Ada.kita_listesi(kayit, kita)}


@app.route(DINAMIK + "/get_public_player_info.php", methods=["GET", "POST"])
def get_public_player_info_response():
    """Oyuncu profili penceresi; USERID burada bakılan oyuncudur."""
    kayit = neighbor_session(request.values.get("USERID", ""))
    if kayit is None:
        return {}
    pi = kayit["playerInfo"]
    kazanilan, kaybedilen = saldiri_sonuclari(kayit["privateState"])
    return {
        "pid": str(pi.get("pid", "")),
        "name": pi.get("name", ""),
        "level": int(kayit["maps"][0].get("level", 1)),
        "map_names": pi.get("map_names") or [pi.get("name", "")],
        "honor_points": int(pi.get("honor_points", 0) or 0),
        "country": pi.get("country", "TR"),
        "last_logged_in": int(pi.get("last_logged_in", 0) or 0),
        "attacks_won": kazanilan,
        "attacks_lost": kaybedilen,
    }


@app.route(DINAMIK + "/get_user_world.php", methods=["GET", "POST"])
def get_user_world_response():
    kayit = kayit_oturumu(request.values.get("USERID", ""))
    return {"result": {"world_id": Ada.dunya_kimligi(kayit) if kayit else 0}}


# ---------------------------------------------------------------------------
# Turnuvalar: istek "data" alanında imzalı JSON, yanıt {"data": {...}}
# ---------------------------------------------------------------------------

@app.route(DINAMIK + "/tournaments/<path:ad>", methods=["GET", "POST"])
def turnuva_ucu(ad):
    veri = servis_govdesi()
    uid = str(veri.get("user_id") or request.values.get("USERID", ""))
    if not gecerli_uid(uid):
        return imzali({"data": {"result": "NOK"}})
    if ad == "get_tournament_info.php":
        sonuc = Turnuva.bilgi(uid)
    elif ad in ("create_tournament.php", "join_tournament.php"):
        sonuc = Turnuva.katil(uid, veri.get("tournament_type_id", 1), veri.get("team"))
    elif ad == "start_tournament_match.php":
        sonuc = Turnuva.mac_baslat(uid, veri.get("victim_id"))
    elif ad == "finish_tournament_match.php":
        sonuc = Turnuva.mac_bitir(uid, veri.get("victim_id"),
                                  str(veri.get("attacker_won")).lower() in ("true", "1"),
                                  veri.get("attacker_points"))
    elif ad in ("cancel_tournament.php", "leave_tournament.php"):
        sonuc = Turnuva.ayril(uid)
    elif ad == "clean_tournament.php":
        sonuc = Turnuva.temizle(uid)
    elif ad.startswith("admin/"):
        sonuc = {"result": "OK"}  # yalnızca geliştirici panelinden
    else:
        _http_gunlugune_yaz("tournaments/" + ad)
        return ("", 404)
    return imzali({"data": sonuc})


@app.route(DINAMIK + "/pvp/web/app.php/pvp/<path:ad>", methods=["GET", "POST"])
def pvp_ucu(ad):
    """1.4.07'nin yeni PvP servisleri (GEC-05; oyun/pvp_yeni.py). İstemci yolu CommandManager.getURLWithUserID ile
    oyunun dinamik adresine ekler; gövde SimpleServiceManager.callService'in "<imza>;<json>" zarfıdır. Hepsi
    {"result": "success", "data": ...} bekler (_responseHandler); önce bu uçlar 404 alıyordu: rakip aranamıyor,
    saldırı başında ve sonunda "senkron hatası" çıkıyordu."""
    veri = servis_govdesi()
    uid = str(veri.get("user_id") or request.values.get("USERID", ""))
    if ad == "enemy":  # PVPManager/searchEnemy → _onEnemyFound yalnızca data.id okur
        oyuncu = kayit_oturumu(uid) if gecerli_uid(uid) else None
        rakip = pvp_yeni.rakip_sec(oyuncu) if oyuncu is not None else None
        if rakip is None:
            return imzali({"result": "error", "error": "Şu anda saldırılabilecek bir köy yok."})
        return imzali({"result": "success", "data": {"id": rakip}})
    if ad == "pool/check":  # PopupAttackLog/checkCanAttack: data == 1 ise saldırılabilir
        return imzali({"result": "success", "data": 1 if pvp_yeni.saldirilabilir_mi(uid) else 0})
    if ad in ("attack/begin", "attack/end", "pool/add", "pool/del"):
        # Yanıtları kullanılmaz (checkSendBegin boş, checkSendEnd yalnızca "kaydedildi" işareti; havuz botlar
        # arasında tutulmaz): durum komutlarla (begin_attack_new, end_attack, end_attack_new) gelir.
        return imzali({"result": "success", "data": {}})
    _http_gunlugune_yaz("pvp/" + ad)
    return ("", 404)


def _http_gunlugune_yaz(yol):
    """İstemcinin çağırdığı ama sunucuda karşılığı olmayan istekleri kaydeder."""
    gunlukler.ekle("http_gunlugu.jsonl", json.dumps(
        {"yol": yol, "method": request.method, "args": request.values.to_dict()}, ensure_ascii=False) + "\n")
    print(f"[EKSIK UC] {request.method} /{yol} -> {dict(request.values)}")



@app.route(DINAMIK + "/graph.facebook.com/<kimlik>/picture")
def kullanici_resmi(kimlik):
    """ImageManager/getUserPhoto@39-71: Commands.serverUrl + "graph.facebook.com/<kimlik>/picture?type=..." ister (Asker
    Toplama ve teklif pencerelerindeki yardımcı yuvaları, KAR-26/27). Facebook yok: köyün kendi resmine (botlarda oyunun
    birim resmi, oyun/bot_kimlik.py) yönlendirilir; bilinmeyen kimlikte oyunun varsayılan profil resmi."""
    k = neighbor_session(kimlik) if gecerli_uid(kimlik) else None
    resim = str(((k or {}).get("playerInfo") or {}).get("pic") or "")
    # Yalnızca bu sunucunun kendi yolları (açık yönlendirme olmasın): "//site" ve "/\\site" tarayıcıda dış adrestir.
    if not resim.startswith("/") or resim.startswith("//") or "\\" in resim:
        resim = "/img/profile/1025.png"
    return redirect(resim)


@app.route(DINAMIK + "/<path:yol>", methods=["GET", "POST"])
def bilinmeyen_dinamik_uc(yol):
    _http_gunlugune_yaz(yol)
    return ("", 404)

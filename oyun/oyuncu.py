"""İstemcinin oyuncu/komşu/görev haritası isteklerine verilen yanıtlar."""

import json
import os
import time

from oyun.ekonomi import timestamp_now
from oyun.kayit import neighbor_session, neighbors, save_session, session
from oyun.yollar import QUESTS_DIR


def _harita(kayit, map_number):
    haritalar = kayit["maps"]
    if not 0 <= map_number < len(haritalar):
        map_number = 0
    return haritalar[map_number]


# Oyuncunun en son açtığı kasaba (kasaba değiştirince istemci get_player_info'yu o kasabayla ister). Kasaba numarası
# taşımayan komutlar (buy_first_purchase, push_queue_unit...) kaynağı buraya yazar. Bellekte ve kayıtta
# (playerInfo.acik_kasaba) tutulur: sunucu oyun sürerken yeniden başlarsa istemci get_player_info'yu yeniden istemez,
# komutlar yanlışlıkla ana kasabaya gitmesin (DNT-30, SNK-07).
_acik_kasabalar = {}


def acik_kasaba(USERID, kayit=None) -> int:
    if str(USERID) in _acik_kasabalar:
        return _acik_kasabalar[str(USERID)]
    deger = ((kayit or {}).get("playerInfo") or {}).get("acik_kasaba", 0)
    return deger if isinstance(deger, int) and deger >= 0 else 0


def giris_gunu_say(kayit, ts_now):
    """numDayLogged: yeni bir takvim gününde ilk girişte bir artar (1.4.07'nin günlük sayacı, KYT-02)."""
    ps = kayit["privateState"]
    onceki = int(kayit["playerInfo"].get("last_logged_in", 0) or 0)
    if not isinstance(ps.get("numDayLogged"), int):
        ps["numDayLogged"] = 1
    elif 0 < onceki < ts_now and _gun(onceki) != _gun(ts_now):
        ps["numDayLogged"] += 1


def _gun(ts):
    """Yerel takvim günü; bozuk damgada (Windows'ta erimin dışı) None."""
    try:
        return time.localtime(ts)[:3]
    except (OSError, OverflowError, ValueError):
        return None


def sayisal(deger):
    """true/false yerine 1/0. İstemci playerInfo, map ve privateState'i OData'ya koyar; OData/set türü Array, Object, int,
    Number olmayan her değeri OString yapar: false "false" metnine döner ve doğru sayılır. Dart hakkı (dartsHasFree) bu
    yüzden sayfa yenilenince geri geliyordu (DNT-73)."""
    if isinstance(deger, bool):
        return int(deger)
    if isinstance(deger, dict):
        return {k: sayisal(v) for k, v in deger.items()}
    if isinstance(deger, list):
        return [sayisal(v) for v in deger]
    return deger


def get_player_info(USERID, map_number=0):
    kayit = session(USERID)
    ts_now = timestamp_now()
    giris_gunu_say(kayit, ts_now)
    from oyun import gunluk_odul
    ozel = kayit["privateState"]
    odul, goster = gunluk_odul.isle(kayit)
    if goster:  # KAR-24: bugünün ödülü verildi; pencere yalnızca bu yanıtla açılır (showDailyBonus kayda yazılmaz)
        ozel = dict(ozel, showDailyBonus=1)
    kayit["playerInfo"]["last_logged_in"] = ts_now
    yeni = map_number if 0 <= map_number < len(kayit["maps"]) else 0
    _acik_kasabalar[str(USERID)] = yeni
    kasaba_degisti = kayit["playerInfo"].get("acik_kasaba") != yeni
    kayit["playerInfo"]["acik_kasaba"] = yeni
    if odul or kasaba_degisti:
        save_session(USERID)  # ödül / açık kasaba hemen kalıcı olsun (sunucu bir komuttan önce yeniden başlayabilir)
    return {
        "result": "ok",
        "processed_errors": 0,
        "timestamp": ts_now,
        # maps: kasaba seçici penceresi için (swf_yama.py KASABA_EKI; TownManager$/getSecondRace maps[1].r)
        "playerInfo": sayisal({**kayit["playerInfo"], "maps": [{"r": m.get("race") or "h"} for m in kayit["maps"]]}),
        "map": sayisal(_harita(kayit, map_number)),
        "privateState": sayisal(ozel),
        "neighbors": neighbors(USERID),
    }


def get_neighbor_info(userid, map_number):
    komsu = neighbor_session(userid)
    if komsu is None:
        # Silinmiş/bilinmeyen komşu: sunucu 500 vermesin.
        return {"result": "error", "processed_errors": 0, "timestamp": timestamp_now()}
    return {
        "result": "ok",
        "processed_errors": 0,
        "timestamp": timestamp_now(),
        "playerInfo": komsu["playerInfo"],
        "map": _harita(komsu, map_number),
        "privateState": komsu["privateState"],
        "neighbors": neighbors(userid),
    }


def get_quest_map(questid):
    try:
        questid = int(questid)
    except (TypeError, ValueError):
        return ("", 404)
    dosya = os.path.join(QUESTS_DIR, f"{questid}.json")
    if not os.path.exists(dosya):
        return ("", 404)
    with open(dosya, encoding="utf-8") as f:
        return (json.load(f), 200)

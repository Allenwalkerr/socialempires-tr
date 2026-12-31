"""Mobil uygulamanın (mobil/) JSON uçları: imparatorluk listesi, oyuna giriş, yeni imparatorluk.

Uygulamanın ekranları Android'in kendi öğeleriyle çizilir, oyun tarayıcı olmadan motorla açılır; tarayıcı sayfaları
(login.html, oyun.html) değişmez. Haberler, kürsü, turnuva, yedek, hız ve çevrimdışı paket için uygulama sayfaların
kullandığı uçları çağırır (oyun.diyar, kayit_yedek, hiz, onindirme).
"""

import os

from flask import request, session

from oyun import sunucu
from oyun.kayit import all_saves_info, all_saves_userid, gecerli_uid, new_village, save_info, save_lock
from oyun.kayit import session as kayit_oturumu
from oyun.sunucu import app


def _ozet(bilgi):
    from oyun.diyar import portre
    from oyun.dunya import rutbe
    uid = bilgi["userid"]
    return {"uid": uid, "ad": bilgi["name"], "seviye": int(bilgi["level"]), "rutbe": rutbe(bilgi["level"]) or "",
            "xp": sunucu._xp_araligi(bilgi), "resim": portre(kayit_oturumu(uid) or {})}


@app.route("/uygulama/imparatorluklar")
def uygulama_imparatorluklar():
    kayitlar = [k for k in all_saves_info() if not sunucu.bot_mu(k["userid"])]
    kayitlar.sort(key=lambda k: (-int(k["level"]), -int(k["xp"])))
    return {"imparatorluklar": [_ozet(k) for k in kayitlar], "surum": sunucu.version_name}


def _egitim_adimi(uid):
    try:
        return int((kayit_oturumu(uid) or {})["playerInfo"].get("completed_tutorial") or 0)
    except (KeyError, TypeError, ValueError):
        return 0


def _gir(uid):
    session["USERID"] = uid
    session["GAMEVERSION"] = sunucu.OYUN_SWF
    if os.environ.get("SE_UYGULAMA_JETONU"):
        session["jeton"] = os.environ["SE_UYGULAMA_JETONU"]
    return {"imparatorluk": _ozet(save_info(uid)), "yokken": sunucu._yokken_ozeti(uid), "hiz": sunucu._hiz_bilgisi(),
            "egitim": _egitim_adimi(uid) == 0,  # Base/tutorialCheck @36-62: 0 değilse eğitim başlamaz
            **sunucu.oyun_girdisi(uid, request.host_url.rstrip("/"))}


@app.route("/uygulama/gir", methods=["POST"])
def uygulama_gir():
    veri = request.get_json(silent=True)
    uid = veri.get("uid") if isinstance(veri, dict) else None
    if not isinstance(uid, str) or not gecerli_uid(uid) or uid not in all_saves_userid() or sunucu.bot_mu(uid):
        return {"hata": "İmparatorluk bulunamadı."}, 404
    return _gir(uid)


@app.route("/uygulama/egitim")
def uygulama_egitim():
    """Eğitimin kaçıncı adımda olduğu (15: bitti, TutorialMain/endTutorial @97). Karartması, delikleri ve okları 760×600'e göre çizildiği için uygulama o ana dek oyunu
    kendi boyunda tutar (oyunun kendi tam ekran düğmesi de eğitimde çalışmaz: GuiManager/toggleFullscreen @19)."""
    if not session.get("USERID"):
        return {"hata": "Oturum yok."}, 403
    return {"adim": _egitim_adimi(session["USERID"])}


@app.route("/uygulama/yeni", methods=["POST"])
def uygulama_yeni():
    with save_lock:
        uid = new_village()
    return _gir(uid), 201

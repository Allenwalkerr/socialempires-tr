"""Flask uygulaması: giriş/oyun sayfaları, hata günlüğü ve açılış.

İstemcinin çağırdığı uçlar ayrı modüllerdedir:
- oyun.varliklar: SWF/görsel/müzik dosyaları
- oyun.istemci:   oyun sunucusu uçları (config, oyuncu bilgisi, komutlar,
                  ada, turnuva)
- oyun.hile:      yerel hile paneli
"""

import hmac
import json
import os
import secrets
import socket
import sys
import time
import traceback

print(" [+] Oyun ayarlari yukleniyor...")
from flask import Flask, redirect, render_template, request, send_from_directory, session

from oyun import aktarim, ayarlar, gunlukler, kaynaklar, ruffle as Ruffle, takvim
from oyun.dunya import rutbe
from oyun.ekonomi import timestamp_now
from oyun.kayit import (all_saves_info, all_saves_userid, fb_friends_str, load_saved_villages,
                        new_village, save_info, save_lock, save_session, gecerli_uid,
                        session as kayit_oturumu)
from oyun.surum import version_code, version_name
from oyun.yollar import BASE_DIR, SAVES_DIR, STUB_DIR, TEMPLATES_DIR

print(" [+] Kayitlar yukleniyor...")
load_saved_villages()

HOST = "127.0.0.1"
PORT = int(os.environ.get("SE_PORT") or 5050)  # mobil uygulama kendi kapısını kullanır (mobil_giris.py)
# Ruffle aynı anda çok sayıda küçük dosya istediği için iş parçacığı sayısı önemli.
IS_PARCACIGI = 8
OYUN_DILI = "tr"
HATA_LOG = os.path.join(SAVES_DIR, "sunucu_hatalari.log")
BASLANGIC = time.time()

def _oturum_anahtari():
    """İlk açılışta rastgele üretilir ve taban klasörde saklanır (sabit bir anahtarla oturum çerezi taklit edilebilirdi)."""
    yol = os.path.join(BASE_DIR, ".oturum_anahtari")
    try:
        with open(yol, encoding="ascii") as f:
            anahtar = f.read().strip()
        if len(anahtar) >= 32:
            try:
                os.chmod(yol, 0o600)  # DGV-08: eski sürümler 0644 yazıyordu; paylaşımlı bilgisayarda okunmasın
            except OSError:
                pass
            return anahtar
    except OSError:
        pass
    anahtar = secrets.token_hex(32)
    try:
        fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(anahtar)
        os.chmod(yol, 0o600)  # dosya önceden varsa O_CREAT izni değiştirmez
    except OSError:
        pass  # yazılamazsa bu açılış için geçerli
    return anahtar


app = Flask(__name__, template_folder=TEMPLATES_DIR)
app.secret_key = os.environ.get("SE_SECRET_KEY") or _oturum_anahtari()
# Yedek yükleme en çok 32 MB; daha büyük gövde diske/belleğe alınmadan reddedilir
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024

YEREL_ADLAR = ("127.0.0.1", "localhost", "[::1]", "::1")


def _ad(host):
    """'adres:port' içinden adres ([::1]:5050 -> [::1])."""
    host = (host or "").strip().lower()
    if host.startswith("["):
        return host.split("]")[0] + "]"
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


# Android: aynı cihazdaki başka uygulamalar da 127.0.0.1:5050'ye ulaşabilir. Uygulama her açılışta bir jeton üretir,
# yalnızca kendi WebView'una çerez olarak verir ve sunucuya ortam değişkeniyle bildirir (android_giris.baslat).
# Jetonu olmayan istek kayıtlara ve oyuna ulaşamaz; sağlık yoklaması ve durağan dosyalar açık kalır.
UYGULAMA_CEREZI = "se_uygulama"
JETONSUZ_YOLLAR = ("/saglik", "/ruffle/", "/img/", "/css/", "/js/", "/fonts/", "/default01.static.socialpointgames.com/")


@app.before_request
def _uygulama_jetonu():
    jeton = os.environ.get("SE_UYGULAMA_JETONU")
    if not jeton or request.path.startswith(JETONSUZ_YOLLAR):
        return None
    # Mobil uygulamanın motoru tek çerez taşır: oturum. Jeton girişte imzalı oturuma da yazılır (uygulama.py _gir).
    if not (hmac.compare_digest(request.cookies.get(UYGULAMA_CEREZI, "").encode(), jeton.encode())
            or hmac.compare_digest(str(session.get("jeton", "")).encode(), jeton.encode())):
        return ("Bu sunucu yalnizca Social Empires uygulamasindan kullanilir", 403)
    return None


@app.before_request
def _koken_denetimi():
    """Başka sitelerin bu sunucuya iş yaptırmasını engeller.

    - DNS yeniden bağlama: bu makineden gelen istek yerel bir ad taşımalı (Host: kotu.site -> 127.0.0.1 olmaz).
    - Siteler arası istek (CSRF): durum değiştiren istekler başka bir kökenden gelemez; tarayıcı bunu
      Origin ve Sec-Fetch-Site ile bildirir (oyunun kendi sayfası ve Ruffle aynı kökenden ister).
    """
    if request.remote_addr in ("127.0.0.1", "::1") and _ad(request.host) not in YEREL_ADLAR:
        return ("Gecersiz adres", 403)
    if request.method in ("GET", "HEAD", "OPTIONS") and request.path != "/new.html":
        return None
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        return ("Baska siteden istek reddedildi", 403)
    koken = request.headers.get("Origin")
    if koken and _ad(koken.split("://", 1)[-1].split("/", 1)[0]) != _ad(request.host):
        return ("Baska siteden istek reddedildi", 403)
    return None
# Statik varlıklar tarayıcıda/Flash'ta önbelleklensin (her açılışta yüzlerce
# dosya yeniden indirilmesin). Değiştirdiğiniz dosyalar için Ctrl+F5.
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 86400
app.json.sort_keys = False
aktarim.kaydet(app)


def bot_mu(uid):
    return bool((kayit_oturumu(uid) or {}).get("playerInfo", {}).get("bot"))


def _botlari_hazirla():
    """Hiç bot köyü yoksa (ilk çalıştırma) PvP/ada/turnuva için üretir."""
    if any(bot_mu(uid) for uid in all_saves_userid()):
        _bot_adlarini_yenile()
        _bot_koylerini_yenile()
        return
    print(" [+] Bot koyleri bulunamadi; ilk calistirma icin uretiliyor...")
    try:
        # Paket olarak alınır: Android'de araclar/ salt okunur oyun dosyalarının yanındadır, yazılabilir klasörde değil
        from araclar.bot_koy_uret import bot_uret
        bot_uret()
    except Exception:
        traceback.print_exc()
        print(" ! Bot koyleri uretilemedi; elle: python araclar/bot_koy_uret.py")
        return
    load_saved_villages()


def _bot_koylerini_yenile():
    """Eski tasarımlı bot köylerini yeni yerleşim ve orduya geçirir (oyun/bot_koy.py; kimlik, ad, kaynak, seviye ve
    saldırı geçmişi kalır)."""
    from oyun import bot_koy
    degisen = []
    with save_lock:
        for uid in all_saves_userid():
            kayit = kayit_oturumu(uid)
            if isinstance(kayit, dict) and bot_koy.yeniden_kur(kayit, timestamp_now()):
                save_session(uid)
                degisen.append(uid)
    if degisen:
        print(f" [+] Bot koyleri yeni tasarima gecirildi: {len(degisen)} kayit")


def _bot_adlarini_yenile():
    """Eski tarihî adlı botları ve portrelerini oyunun birimlerine geçirir (oyun/bot_kimlik.py)."""
    from oyun.bot_kimlik import adlari_yenile
    with save_lock:
        degisen = adlari_yenile({uid: kayit_oturumu(uid) for uid in all_saves_userid()})
        for uid in degisen:
            save_session(uid)
    if degisen:
        print(f" [+] Bot adlari/portreleri guncellendi: {len(degisen)} kayit")


_botlari_hazirla()


@app.errorhandler(Exception)
def _hatayi_kaydet(hata):
    """Beklenmeyen hataları dosyaya yazar; sunucu ayakta kalır."""
    from werkzeug.exceptions import HTTPException
    if isinstance(hata, HTTPException):
        return hata
    gunlukler.ekle(os.path.basename(HATA_LOG), f"\n=== {timestamp_now()} {request.path} ===\n" + traceback.format_exc())
    print(" ! Sunucu hatasi (ayrinti saves/sunucu_hatalari.log):", hata)
    return ({"result": "error"}, 500)


# ---------------------------------------------------------------------------
# Sayfalar
# ---------------------------------------------------------------------------

@app.route("/saglik")
def saglik():
    return {
        "durum": "ok",
        "surum": version_code,
        "oyuncu": len(all_saves_userid()),
        "calisma_suresi": int(time.time() - BASLANGIC),
        "saat": int(time.time()),
    }


@app.route("/saglik/hazir")
def saglik_hazir():
    """Uygulama rastgele bir `s` sorar; yanıt jetonla imzalanır. Kapıyı önceden tutmuş başka bir uygulama jetonu
    bilmediği için doğru yanıtı veremez, jeton da ona gönderilmez (mobil/ Sunucu.kt hazirMi)."""
    jeton = os.environ.get("SE_UYGULAMA_JETONU")
    if jeton and request.args.get("s"):
        return hmac.new(jeton.encode(), request.args["s"].encode(), "sha256").hexdigest()
    return ("hazir", 200)


@app.route("/", methods=["GET", "POST"])
def login():
    session.pop("USERID", None)
    session.pop("GAMEVERSION", None)
    from oyun import dunya
    if dunya.etkin is not None:
        dunya.etkin.bekleyenleri_yaz()  # diskten yeniden okumadan önce bot dünyasının biriken değişiklikleri
    load_saved_villages()  # kayıtlar sunucu kapanmadan düzenlenebilsin
    if request.method == "POST":
        uid = request.form.get("USERID", "")
        if not gecerli_uid(uid):
            return ("Gecersiz oyuncu kimligi", 400)
        session["USERID"] = uid
        # Tek istemci 1.4.07 (KAR-08): formdaki değere bakılmaz
        session["GAMEVERSION"] = OYUN_SWF
        # Bot kaydıyla giriş yapıldıysa oyuncuya devret; yoksa dünya
        # simülasyonu aynı kayda yazarken çakışabilir.
        kayit = kayit_oturumu(uid)
        if kayit and kayit["playerInfo"].get("bot"):
            with save_lock:
                kayit["playerInfo"].pop("bot", None)
                kayit["playerInfo"].pop("bot_kisi", None)
                save_session(uid)
        return redirect("/play.html")
    from oyun.diyar import portre
    kayitlar = [k for k in all_saves_info() if not bot_mu(k["userid"])]
    for k in kayitlar:
        k["rutbe"] = rutbe(k["level"])
        k["resim"] = portre(kayit_oturumu(k["userid"]) or {})
    kayitlar.sort(key=lambda k: (-int(k["level"]), -int(k["xp"])))
    return render_template("login.html", saves_info=kayitlar, version=version_name, varlik=STATIK_YOL)


OYUN_SWF = kaynaklar.ISTEMCI
STATIK_YOL = "/default01.static.socialpointgames.com/static/socialempires/"
DINAMIK_YOL = "/dynamic.flash1.dev.socialpoint.es/appsfb/socialempiresdev/srvempires/"


def _xp_araligi(bilgi):
    """Başlıktaki XP çubuğu için (şimdiki, seviye başı, sonraki seviye) ve çubuğun doluluğu (%, 3 … 100)."""
    from oyun.config import seviye_araligi
    bas, son = seviye_araligi(int(bilgi.get("level", 0)))
    simdi = int(bilgi.get("xp", 0))
    if son <= bas:
        oran = 100
    elif simdi < bas:
        oran = simdi / son * 100
    else:
        oran = (simdi - bas) / (son - bas) * 100
    return {"simdi": simdi, "bas": bas, "son": son, "oran": max(3, min(oran, 100))}


@app.route("/oyuncu/baslik")
def baslik_ucu():
    """OYN-12: oyun sayfasının başlığı (seviye, XP, rütbe) oyun sürerken yenilensin; oyun.js yoklar."""
    uid = session.get("USERID")
    if not uid or uid not in all_saves_userid():
        return ({"hata": "oturum yok"}, 404)
    bilgi = save_info(uid)
    return {"seviye": int(bilgi.get("level", 0)), "rutbe": rutbe(bilgi.get("level", 0)), "xp": _xp_araligi(bilgi)}


def oyun_girdisi(uid, kok):
    """Oyunun SWF adresi ve açılış değişkenleri; tarayıcı sayfası (oyun.html) ve mobil uygulama aynısını kullanır."""
    statik = kok + STATIK_YOL
    return {
        "swf": f"{statik}flash/SELoader.swf?swftoload={statik}flash/{OYUN_SWF}",
        "parametreler": {
            "spdebug": "notnull", "staticUrl": statik, "dynamicUrl": kok + DINAMIK_YOL, "skiphash12341": "notnull",
            "fb_sig_user": uid, "user_key": "123456789", "language": OYUN_DILI, "accessToken": "local", "sex": "m",
            "lastLoggedIn": "1349266517", "dailyBonus": "0",
            "friendsInfo": json.dumps(fb_friends_str(uid), ensure_ascii=False), "serverTime": str(timestamp_now()),
            "forceSyncError": "1", "forceAttackReload": "0", "forceQuestReload": "0",
        },
    }


def _oyun_sayfasi(sablon, ruffle_js=None):
    uid, surum = session.get("USERID"), session.get("GAMEVERSION")
    if not uid or not surum or uid not in all_saves_userid():
        return redirect("/")
    if ruffle_js is None:
        ruffle_js = f"/ruffle/{Ruffle.SURUM}/ruffle.js"
    # Oyun adresleri isteğin geldiği adrese göre kurulur: evdeki telefon
    # 192.168.x.x üzerinden açınca da varlıklar aynı sunucudan iner.
    kok = request.host_url.rstrip("/")
    bilgi = save_info(uid)
    return render_template(sablon, save_info=bilgi, oyun=oyun_girdisi(uid, kok), serverTime=timestamp_now(),
                           friendsInfo=fb_friends_str(uid), version=version_name,
                           GAMEVERSION=OYUN_SWF, SERVERIP=HOST, ruffle_js=ruffle_js,
                           statik=kok + STATIK_YOL, dinamik=kok + DINAMIK_YOL,
                           rutbe=rutbe(bilgi.get("level", 0)), varlik=STATIK_YOL,
                           xp=_xp_araligi(bilgi), milli_bayram=takvim.milli_bayram(),
                           hiz=_hiz_bilgisi(), yokken=_yokken_ozeti(uid))


def _yokken_ozeti(uid):
    """ONR-02: oyuncu yokken olanlar (oyun.yokken); sayfa ilk komuttan önce kurulduğu için son_etkinlik eskidir."""
    from oyun import dunya, turkce, yokken
    etkin = dunya.etkin
    try:
        return yokken.ozet(kayit_oturumu(uid), timestamp_now(), yokken.son_etkinlik(uid),
                           list(etkin.olaylar) if etkin else [], turkce.cevirileri_yukle)
    except Exception:  # özet sayfayı düşürmesin
        traceback.print_exc()
        return None


def _hiz_bilgisi():
    """Sayfadaki hız seçici (ONR-01): seçenekler, şimdiki hız; yalnızca bu makinede ve ortam değişkeni yokken."""
    from oyun import zaman
    olcek = zaman.zaman_olcegi()
    return {"secenekler": zaman.HIZLAR, "olcek": int(olcek) if float(olcek).is_integer() else olcek,
            "degisir": request.remote_addr in ("127.0.0.1", "::1") and not zaman.ortamdan_mi()}


@app.route("/play.html")
@app.route("/ruffle.html")
def play():
    return _oyun_sayfasi("oyun.html")


@app.route("/flash.html")
def flash():
    """Flash Player eklentili tarayıcılar için eski gömme sayfası."""
    return _oyun_sayfasi("play.html")


@app.route("/ruffle-deneme.html")
def ruffle_deneme():
    """Ruffle'ın gece sürümünü sabitlenmiş sürüme dokunmadan dener."""
    return _oyun_sayfasi("oyun.html", ruffle_js=Ruffle.DENEME_URL)


@app.route("/manifest.webmanifest")
def manifest():
    """Bilgisayarda 'uygulama olarak yükle' (Chrome/Edge service worker istemiyor)."""
    yanit = app.response_class(json.dumps({
        "name": "Social Empires Türkçe", "short_name": "Social Empires", "lang": "tr",
        "start_url": "/", "scope": "/", "display": "standalone",
        "background_color": "#2f7fd6", "theme_color": "#6e4a2b",
        "icons": [{"src": "/img/simge-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/img/simge-512.png", "sizes": "512x512", "type": "image/png"}],
    }, ensure_ascii=False), mimetype="application/manifest+json")
    return yanit


@app.route("/hazine")
def hazine():
    return render_template("hazine.html", version=version_name)


@app.route("/new.html")
def new():
    session["USERID"] = new_village()
    session["GAMEVERSION"] = OYUN_SWF
    return redirect("play.html")


@app.route("/crossdomain.xml")
def crossdomain():
    return send_from_directory(STUB_DIR, "crossdomain.xml")


@app.route("/img/<path:path>")
def images(path):
    return send_from_directory(os.path.join(TEMPLATES_DIR, "img"), path)


@app.route("/css/<path:path>")
def css(path):
    return send_from_directory(os.path.join(TEMPLATES_DIR, "css"), path)


@app.route("/fonts/<path:path>")
def fonts(path):
    return send_from_directory(os.path.join(TEMPLATES_DIR, "fonts"), path)


@app.route("/js/<path:path>")
def js(path):
    return send_from_directory(os.path.join(TEMPLATES_DIR, "js"), path)


# Diğer uçlar (içe aktarılınca rotalarını kaydeder)
from oyun import adalar, bot_yardim, diyar, ev_agi, godot, gunluk, hile, hiz, istemci, kayit_yedek, onindirme, pencereler, pencereler_koy, pencereler_teklif, profil, sahne, tasima, uygulama, varliklar  # noqa: E402,F401


def yerel_ag_adresi():
    """Bu bilgisayarın ev ağındaki adresi (192.168.x.x); bulunamazsa 127.0.0.1."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # paket gönderilmez, yalnızca yol seçilir
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def calistir():
    from oyun.dunya import Dunya
    from oyun.yedek import baslat as yedekleri_baslat
    try:
        yedekleri_baslat()
        Dunya().baslat()
        Ruffle.brotli_baslat()
        dinlenen = HOST
        print(f" [+] Sunucu hazir: http://{HOST}:{PORT}/")
        if ayarlar.oku().get("ev_agi"):
            dinlenen = "0.0.0.0"
            print(f" [+] Ev agindaki telefon ve tabletler icin: http://{yerel_ag_adresi()}:{PORT}/")
            ev_agi.baslangic_iletisi()
        try:
            from waitress import serve
        except ImportError:
            print(" ! waitress kurulu degil; Flask gelistirme sunucusu kullaniliyor"
                  " (pip install -r requirements.txt)")
            app.run(host=dinlenen, port=PORT, debug=False, threaded=True, use_reloader=False)
            return
        serve(app, host=dinlenen, port=PORT, threads=IS_PARCACIGI, ident="SocialEmpiresTR")
    except Exception:
        try:
            os.makedirs(SAVES_DIR, exist_ok=True)
            with open(HATA_LOG, "a", encoding="utf-8") as f:
                f.write(f"\n=== ACILIS HATASI {timestamp_now()} ===\n")
                traceback.print_exc(file=f)
        except OSError:
            pass
        traceback.print_exc()
        if sys.stdin is not None and sys.stdin.isatty():
            input("Sunucu baslatilamadi. Kapatmak icin Enter'a basin...")
        else:
            raise  # Android: gerçek hata uygulamanın ekranına çıksın (input() EOFError verirdi)

"""Oyun varlıkları (SWF, görsel, müzik) ve Türkçeleştirilmiş oyun SWF'si.

Varlıklar depoda tutulmaz (~1,3 GB). Yerelde olmayan bir dosya istendiğinde
orijinal koruma projesinden indirilip download_assets/ altında saklanır.
Tamamını önceden indirmek için: python varliklari_indir.py
"""

import hashlib
import http.client
import os
import re
import shutil
import tempfile
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

from flask import request, send_file, send_from_directory
from werkzeug.utils import safe_join

from oyun import fx_yama, kaynaklar, ruffle as Ruffle
from oyun import swf_yama
from oyun.sunucu import OYUN_DILI, app
from oyun.yollar import ASSETS_DIR, CONFIG_DIR, INDIRILEN_DIR

STATIK = "/default01.static.socialpointgames.com/static/socialempires"
INDIRILEN_VARLIKLAR = os.path.join(INDIRILEN_DIR, "assets")
VARLIK_KAYNAKLARI = (
    kaynaklar.HAM_VARLIK,
    "https://static.socialpointgames.com/static/socialempires/assets/{path}",
)
# İstemcinin istediği ama arşivde başka adla bulunan dosyalar
ESDEGERLER = {
    "swf/05122012_projectiles.swf": "swf/20130417_projectiles.swf",
    "swf/05122012_magicParticles.swf": "swf/20131010_magicParticles.swf",
    "swf/05122012_dynamic.swf": "swf/120608_dynamic.swf",
}


def _gecerli_dosya(yol):
    """İndirilen dosya boş ya da bir HTML hata sayfası olmasın."""
    try:
        if os.path.getsize(yol) < 64:
            return False
        with open(yol, "rb") as f:
            return not f.read(4).startswith(b"<")
    except OSError:
        return False


# İnternetsiz ya da kaynakta olmayan varlık her istekte yeniden denenmesin: her deneme bir istek iş parçacığını
# 2×30 sn'ye kadar tutuyordu (Waitress'te 8 tane); oyunun komutları beklerdi. Başarısız yol 10 dk denenmez.
BASARISIZ_BEKLEME = 600
_basarisiz = {}
# Bu iki dosya olmadan oyun hiç açılmaz. Bağlantı bir anlığına giderse (Wi-Fi geçişi, ad çözümü) birkaç kez daha denenir
# ve başarısızlık hatırlanmaz: yoksa oyuncu "yeniden dene"ye bassa da oyun 10 dakika açılmıyordu (DAG-19).
ZORUNLU = ("flash/SELoader.swf", kaynaklar.ISTEMCI_YOLU)
ZORUNLU_BEKLEMELER = (1, 2, 4, 8)


def _indir(path, hedef):
    # DGV-05: yalnızca sabit commit'in ağacındaki dosyalar indirilir. Uydurma adlarla sunucu dışarıya indirmeye
    # zorlanamaz (8 iş parçacığı 15'er sn bekletilirdi) ve _basarisiz en çok ağaçtaki dosya sayısı kadar büyür.
    if git_ozeti(path) is None:
        return False
    if path in ZORUNLU:
        for bekleme in ZORUNLU_BEKLEMELER:
            if _indir_dene(path, hedef):
                return True
            time.sleep(bekleme)
        return _indir_dene(path, hedef)
    if time.time() < _basarisiz.get(path, 0):
        return False
    if _indir_dene(path, hedef):
        _basarisiz.pop(path, None)
        return True
    _basarisiz[path] = time.time() + BASARISIZ_BEKLEME
    return False


def _indir_dene(path, hedef):
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    for kalip in VARLIK_KAYNAKLARI:
        url = kalip.format(path=urllib.parse.quote(path))
        fd, gecici = tempfile.mkstemp(dir=os.path.dirname(hedef), prefix="indir-", suffix=".tmp")
        os.close(fd)
        try:
            with urllib.request.urlopen(url, timeout=15) as yanit, open(gecici, "wb") as f:
                shutil.copyfileobj(yanit, f)
            if not _gecerli_dosya(gecici):
                raise OSError("indirilen dosya gecersiz")
            if _blob_ozeti(gecici) != git_ozeti(path):  # DGV-04: kaynağı ne olursa olsun içerik sabit commit'inki
                raise OSError("indirilen dosyanin ozeti uymuyor")
            os.replace(gecici, hedef)  # atomik: yarım dosya sunulmaz
            print(f" [+] Varlik indirildi: {url}")
            return True
        except (urllib.error.URLError, http.client.HTTPException, OSError) as hata:
            print(f" ! Varlik indirilemedi: {url} ({hata})")
            if os.path.exists(gecici):
                os.remove(gecici)
    return False


OZET_LISTESI = os.path.join(CONFIG_DIR, "varlik_ozetleri.tsv")
_git_ozetleri = None


def git_ozeti(path):
    """Varlığın sabit commit'teki git blob özeti (config/varlik_ozetleri.tsv); ağaçta yoksa None."""
    global _git_ozetleri
    if _git_ozetleri is None:
        with open(OZET_LISTESI, encoding="utf-8") as f:
            _git_ozetleri = dict(s.rstrip("\n").split("\t") for s in f if s.strip() and not s.startswith("#"))
    return _git_ozetleri.get(path)


def _blob_ozeti(yol):
    """git hash-object: SHA-1("blob <boyut>\\0" + içerik)."""
    ozet = hashlib.sha1(b"blob %d\0" % os.path.getsize(yol))
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            ozet.update(parca)
    return ozet.hexdigest()


# Özeti denetlenen dosyalar: istemci SWF'si (GEC-02). Uymayan dosya sunulmaz; indirilmişse silinir.
OZETLER = {kaynaklar.ISTEMCI_YOLU: kaynaklar.ISTEMCI_SHA256}
_dogrulanan = {}


def ozet_uyuyor(path, yol):
    """`path` özeti denetlenen bir dosyaysa diskteki `yol`'un SHA-256'sı beklenene eşit mi.

    Doğrulanan dosyanın boyutu ve değişme zamanı tutulur; dosya değişmedikçe yeniden hesaplanmaz.
    """
    beklenen = OZETLER.get(path)
    if beklenen is None:
        return True
    try:
        st = os.stat(yol)
        imza = (yol, st.st_size, st.st_mtime_ns)
        if _dogrulanan.get(path) == imza:
            return True
        ozet = hashlib.sha256()
        with open(yol, "rb") as f:
            for parca in iter(lambda: f.read(1 << 20), b""):
                ozet.update(parca)
    except OSError:
        return False
    if ozet.hexdigest() != beklenen:
        print(f" ! {path} özeti uymuyor ({ozet.hexdigest()[:12]}…, beklenen {beklenen[:12]}…); sunulmuyor")
        return False
    _dogrulanan[path] = imza
    return True


def _turet(path):
    """Arşivde olmayan efekti oyunun benzer efektinden türetip önbelleğe yazar."""
    hedef = safe_join(os.path.join(INDIRILEN_DIR, "turetilen"), path)
    if hedef and os.path.isfile(hedef):
        return hedef
    kaynak = varlik_yolu(fx_yama.TURETILEN[path])
    if kaynak is None or not hedef:
        return None
    with open(kaynak, "rb") as f:
        veri = fx_yama.sinifi_yeniden_adlandir(f.read(), fx_yama.sinif_adi(fx_yama.TURETILEN[path]),
                                              fx_yama.sinif_adi(path))
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=os.path.dirname(hedef), suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write(veri)
    os.replace(gecici, hedef)
    print(f" [+] Eksik efekt turetildi: {path}")
    return hedef


def varlik_yolu(path):
    """Varlığın diskteki yolunu döndürür; gerekirse indirir. Yoksa None."""
    path = ESDEGERLER.get(path, path)
    if path in fx_yama.TURETILEN:
        try:
            return _turet(path)
        except (OSError, ValueError, IndexError):
            traceback.print_exc()
            return None
    # Boşluk gerekli: ör. "swf/music/Spirit of Eternity.mp3"
    if not re.fullmatch(r"[A-Za-z0-9_./\- ]+", path) or ".." in path.split("/"):
        return None
    yerel = safe_join(ASSETS_DIR, path)
    if yerel and os.path.isfile(yerel):
        return yerel if ozet_uyuyor(path, yerel) else None
    indirilen = safe_join(INDIRILEN_VARLIKLAR, path)
    if not indirilen:
        return None
    if os.path.isfile(indirilen):
        if _gecerli_dosya(indirilen) and ozet_uyuyor(path, indirilen) and _indirilen_dogru(path, indirilen):
            return indirilen
        _sil(indirilen)  # yarım, bozuk ya da özeti uymayan indirme: yeniden dene
    if not _indir(path, indirilen):
        return None
    if ozet_uyuyor(path, indirilen):
        return indirilen
    _sil(indirilen)
    return None


_dogru_indirilen = {}


def _indirilen_dogru(path, yol):
    """Önceden (özet denetimi yokken) indirilmiş dosya da ağacın özetine uymalı; dosya değişmedikçe bir kez
    hesaplanır. Ağaçta olmayan eski indirme sunulur (silinirse yeniden indirilemez)."""
    beklenen = git_ozeti(path)
    if beklenen is None:
        return True
    try:
        st = os.stat(yol)
        imza = (st.st_size, st.st_mtime_ns)
        if _dogru_indirilen.get(yol) == imza:
            return True
        if _blob_ozeti(yol) != beklenen:
            print(f" ! {path} indirilmis kopyasi ozete uymuyor; yeniden indirilecek")
            return False
    except OSError:
        return False
    _dogru_indirilen[yol] = imza
    return True


def _sil(yol):
    try:
        os.remove(yol)
    except OSError:
        pass


@app.route(STATIK + "/<path:path>")
def statik_varlik(path):
    yol = varlik_yolu(str(path).replace("\\", "/"))
    if yol is None:
        return ("", 404)
    return send_from_directory(os.path.dirname(yol), os.path.basename(yol))


def _oyun_swf_mi(dosya):
    """SocialEmpires<sürüm>.swf biçiminde mi? Sürümde harf ve rakamın yanında nokta ve alt çizgi olabilir
    (1.4.07sec_fixed). Düzenli ifade yok: uzun ve kötü niyetli adlarda yavaşlamasın."""
    surum = dosya[len("SocialEmpires"):-len(".swf")]
    yalin = surum.replace(".", "").replace("_", "")
    return (dosya.startswith("SocialEmpires") and dosya.endswith(".swf")
            and yalin.isascii() and yalin.isalnum())


@app.route(STATIK + "/flash/<dosya>")
def oyun_swf(dosya):
    """Oyun SWF'sini sabit arayüz yazıları Türkçeleştirilmiş olarak sunar."""
    kaynak = varlik_yolu(f"flash/{dosya}")
    if kaynak is None:
        return ("", 404)
    if OYUN_DILI == "tr" and _oyun_swf_mi(dosya):
        try:
            kaynak = swf_yama.onbellekli_turkcelestir(kaynak, os.path.join(INDIRILEN_DIR, "tr"))
        except Exception:
            traceback.print_exc()
            print(" ! SWF Turkcelestirilemedi; orijinali sunuluyor")
    return send_file(kaynak, mimetype="application/x-shockwave-flash")


@app.route("/ruffle/<surum>/<dosya>")
def ruffle_dosyasi(surum, dosya):
    """Sabitlenmiş Ruffle sürümü; önceden sıkıştırılmış hâli varsa o gönderilir."""
    if surum != Ruffle.SURUM or not Ruffle.hazirla():
        return ("", 404)
    bulunan = Ruffle.dosya(dosya, request.headers.get("Accept-Encoding", ""))
    if bulunan is None:
        return ("", 404)
    yol, tur, kodlama = bulunan
    yanit = send_file(yol, mimetype=tur, max_age=31536000)
    yanit.vary.add("Accept-Encoding")
    if kodlama:
        yanit.headers["Content-Encoding"] = kodlama
    return yanit

"""Dosyayı atomik ve kalıcı yazar (docs/MUHENDISLIK_STANDARDI.md B2).

Sıra: geçici dosya → dosya fsync → os.replace → klasör fsync. Süreç ya da cihaz hangi adımda ölürse ölsün hedefte ya
eskinin ya yeninin tamamı vardır; işlev döndüyse yenisi kalıcıdır. Klasör fsync olmadan, taşıma elektrik kesintisinde
geri alınabilir.
"""

import os
import shutil


def _klasoru_kalici_yap(klasor):
    """Klasör fsync'i. Windows klasörü açtırmaz; bazı Android depolamaları (FUSE) fsync'i reddeder: içerik yine yerinde,
    yalnızca son taşımanın kesintiye dayanması garanti değildir."""
    if os.name == "nt":
        return
    try:
        fd = os.open(klasor or ".", os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def atomik_yaz(yol, icerik):
    """`icerik`: bytes, str (UTF-8) ya da ikili dosyaya yazan işlev. Hata olursa hedef değişmez, geçici dosya silinir."""
    gecici = yol + ".tmp"
    try:
        with open(gecici, "wb") as f:
            if callable(icerik):
                icerik(f)
            else:
                f.write(icerik.encode("utf-8") if isinstance(icerik, str) else icerik)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, yol)
    except BaseException:
        try:
            os.remove(gecici)
        except OSError:
            pass
        raise
    _klasoru_kalici_yap(os.path.dirname(yol))


def atomik_kopyala(kaynak, hedef):
    """Yalnızca içerik: Android dosya özniteliği kopyalamayı reddeder."""
    with open(kaynak, "rb") as k:
        atomik_yaz(hedef, lambda f: shutil.copyfileobj(k, f))

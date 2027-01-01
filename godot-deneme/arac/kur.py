"""kur.py <köy dosyası> <boş deneme kaydı> <kimlik>: köyün kopyasını $SE_DENEME/kayit altına koyar.

Asıl dosyaya dokunmaz. Boş deneme kaydı, deneme sunucusunda yeni imparatorluk açınca oluşan *.save.json'dur.
"""
import json
import os
import sys
import time

from oku import koy_oku

KOY, BOS, KIMLIK = sys.argv[1:4]
KLASOR = os.path.join(os.environ["SE_DENEME"], "kayit")
os.makedirs(KLASOR, exist_ok=True)
kayit = koy_oku(BOS)
kayit["playerInfo"].update(pid=KIMLIK, name="Koy", map_names=["Koy"], map_sizes=[0])
harita = koy_oku(KOY)["maps"][0]
harita["timestamp"] = harita["timestampLastTreasure"] = int(time.time())
kayit["maps"] = [harita]
with open(os.path.join(KLASOR, KIMLIK + ".save.json"), "w", encoding="utf-8") as f:
    json.dump(kayit, f)
print(KIMLIK, len(harita["items"]))

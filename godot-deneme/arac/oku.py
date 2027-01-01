"""Köy dosyasını okur: villages/*.json, *.save.json ya da uygulamanın verdiği *.seyedek.json."""
import json


def koy_oku(yol):
    with open(yol, encoding="utf-8") as f:
        v = json.load(f)
    return json.loads(v["kayit"]) if isinstance(v.get("kayit"), str) else v

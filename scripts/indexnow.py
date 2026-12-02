#!/usr/bin/env python3
"""Notifica a Bing/Yandex/Seznam (protocollo IndexNow) le pagine cambiate nell'ultima build.
Attivo solo quando il dominio punta al nuovo sito (site.json -> "live": true)."""
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
site = json.loads((ROOT / "src" / "data" / "site.json").read_text())
changed = json.loads((ROOT / "_site" / "changed-urls.json").read_text())

if not site.get("live"):
    print("Sito non ancora live sul dominio: IndexNow saltato.")
elif not changed:
    print("Nessuna pagina cambiata.")
else:
    body = json.dumps({"host": "lacharmerie.com", "key": site["indexnow_key"],
                       "keyLocation": f'https://lacharmerie.com/{site["indexnow_key"]}.txt',
                       "urlList": changed[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("IndexNow:", r.status, len(changed), "URL")
    except Exception as e:
        print("IndexNow errore:", e)

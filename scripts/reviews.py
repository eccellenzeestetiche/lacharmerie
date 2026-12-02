#!/usr/bin/env python3
"""Sincronizza voto medio, numero di recensioni e recensioni nuove dal profilo Google.

Usa Google Places API (New). Richiede il secret GOOGLE_PLACES_API_KEY; senza, esce senza fare nulla.
Nota: Google restituisce al massimo 5 recensioni per chiamata. Le recensioni nuove vengono aggiunte
in testa all'elenco del sito; quelle già presenti restano. Il voto e il totale vengono aggiornati.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "src" / "data" / "site.json"


def call(url, key, fields, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": fields,
                                          "Content-Type": "application/json"},
                                 method="POST" if body else "GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main():
    key = os.environ.get("GOOGLE_PLACES_API_KEY")
    if not key:
        print("GOOGLE_PLACES_API_KEY non impostata: sincronizzazione recensioni saltata.")
        return
    site = json.loads(SITE.read_text())
    pid = site.get("google_place_id")
    if not pid:
        res = call("https://places.googleapis.com/v1/places:searchText", key, "places.id,places.displayName",
                   {"textQuery": "La Charmerie estetica e parrucchiere, Via Egidio Checchi 3, Gallarate", "languageCode": "it"})
        pid = res["places"][0]["id"]
        site["google_place_id"] = pid
    p = call(f"https://places.googleapis.com/v1/places/{pid}?languageCode=it", key, "rating,userRatingCount,reviews")
    site["stats"]["rating"] = f'{p["rating"]:.1f}'.replace(".", ",")
    site["stats"]["reviews"] = str(p["userRatingCount"])
    known = {r["author"].lower() for r in site["reviews"]}
    added = []
    for r in p.get("reviews", []):
        text = (r.get("originalText") or r.get("text") or {}).get("text", "").strip()
        author = r.get("authorAttribution", {}).get("displayName", "").strip()
        if r.get("rating", 0) >= 4 and len(text) >= 25 and author and author.lower() not in known:
            added.append({"author": author, "rating": r["rating"], "year": r.get("publishTime", "")[:4], "text": text})
    site["reviews"] = added + site["reviews"]
    site["reviews_synced"] = dt.date.today().isoformat()
    SITE.write_text(json.dumps(site, ensure_ascii=False, indent=2) + "\n")
    print(f"Recensioni: {site['stats']['rating']} su {site['stats']['reviews']}, nuove aggiunte: {len(added)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("Errore sincronizzazione recensioni:", e, file=sys.stderr)

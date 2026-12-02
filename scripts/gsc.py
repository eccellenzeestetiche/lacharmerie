#!/usr/bin/env python3
"""Scarica i dati di Google Search Console (ultimi 28 giorni) e salva un report.

Richiede il secret GSC_CREDENTIALS (JSON di un service account aggiunto come utente
della proprietà in Search Console). Senza il secret lo script esce senza errori.
Output: reports/gsc-latest.json + reports/gsc-history.csv (posizioni medie nel tempo)
"""
import csv
import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROPERTY = os.environ.get("GSC_PROPERTY", "sc-domain:lacharmerie.com")
WATCH = json.loads((ROOT / "src" / "data" / "keywords.json").read_text())["targets"]


def main():
    creds_raw = os.environ.get("GSC_CREDENTIALS")
    if not creds_raw:
        print("GSC_CREDENTIALS non impostato: salto Search Console.")
        return
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_info(
        json.loads(creds_raw), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    svc = build("searchconsole", "v1", credentials=creds, cache_discovery=False)
    end = dt.date.today() - dt.timedelta(days=3)
    start = end - dt.timedelta(days=27)

    def q(dims, limit=500):
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "dimensions": dims, "rowLimit": limit}
        return svc.searchanalytics().query(siteUrl=PROPERTY, body=body).execute().get("rows", [])

    queries = [{"query": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"],
                "ctr": round(r["ctr"], 4), "position": round(r["position"], 1)} for r in q(["query"])]
    pages = [{"page": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"],
              "ctr": round(r["ctr"], 4), "position": round(r["position"], 1)} for r in q(["page"])]
    qp = [{"query": r["keys"][0], "page": r["keys"][1], "impressions": r["impressions"],
           "position": round(r["position"], 1)} for r in q(["query", "page"], 1000)]
    # Opportunità: query con impressioni in posizione 4-20 (spingibili in top 3)
    opp = sorted([x for x in queries if 4 <= x["position"] <= 20 and x["impressions"] >= 5],
                 key=lambda x: -x["impressions"])[:40]
    # Pagine con CTR basso rispetto alla posizione: title/description da migliorare
    low_ctr = [p for p in pages if p["impressions"] >= 30 and p["position"] <= 10 and p["ctr"] < 0.03]

    out = ROOT / "reports"; out.mkdir(exist_ok=True)
    data = {"period": [start.isoformat(), end.isoformat()], "queries": queries[:300], "pages": pages,
            "query_page": qp, "opportunities": opp, "low_ctr_pages": low_ctr}
    (out / "gsc-latest.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))

    hist = out / "gsc-history.csv"
    new = not hist.exists()
    by_q = {x["query"]: x for x in queries}
    with hist.open("a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["date", "keyword", "position", "impressions", "clicks"])
        for k in WATCH:
            r = by_q.get(k)
            w.writerow([end.isoformat(), k, r["position"] if r else "", r["impressions"] if r else 0, r["clicks"] if r else 0])
    print(f"GSC: {len(queries)} query, {len(opp)} opportunità, {len(low_ctr)} pagine con CTR basso")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # non bloccare il deploy per un errore di Search Console
        print("Errore Search Console:", e, file=sys.stderr)

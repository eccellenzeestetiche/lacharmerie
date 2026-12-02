#!/usr/bin/env python3
"""Audit SEO del sito generato (_site). Esce con codice 1 se trova errori bloccanti.

Controlli: title/description (lunghezza e unicità), un solo H1, canonical, alt immagini,
JSON-LD valido, link interni rotti, pagine nella sitemap, peso pagina.
Scrive reports/audit-latest.md
"""
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""; self._t = False; self.h1 = 0; self.desc = None; self.canonical = None
        self.imgs_no_alt = 0; self.links = []; self.jsonld = []; self._ld = False; self._buf = ""; self.robots = ""

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "title": self._t = True
        elif tag == "h1": self.h1 += 1
        elif tag == "meta" and a.get("name") == "description": self.desc = a.get("content", "")
        elif tag == "meta" and a.get("name") == "robots": self.robots = a.get("content", "")
        elif tag == "link" and a.get("rel") == "canonical": self.canonical = a.get("href")
        elif tag == "img" and a.get("alt") is None: self.imgs_no_alt += 1
        elif tag == "a" and a.get("href"): self.links.append(a["href"])
        elif tag == "script" and a.get("type") == "application/ld+json": self._ld = True; self._buf = ""

    def handle_endtag(self, tag):
        if tag == "title": self._t = False
        if tag == "script" and self._ld: self.jsonld.append(self._buf); self._ld = False

    def handle_data(self, d):
        if self._t: self.title += d
        if self._ld: self._buf += d


def main():
    errors, warns = [], []
    pages = {}
    for f in SITE.rglob("*.html"):
        rel = "/" + str(f.relative_to(SITE)).replace("index.html", "")
        html = f.read_text(encoding="utf-8")
        p = P(); p.feed(html)
        if "noindex" in p.robots:
            continue
        pages[rel] = p
        if not (25 <= len(p.title) <= 65): warns.append(f"{rel}: title {len(p.title)} caratteri")
        if not p.desc or not (90 <= len(p.desc) <= 165): warns.append(f"{rel}: description {len(p.desc or '')} caratteri")
        if p.h1 != 1: errors.append(f"{rel}: {p.h1} H1 (deve essere 1)")
        if not p.canonical: errors.append(f"{rel}: canonical mancante")
        if p.imgs_no_alt: errors.append(f"{rel}: {p.imgs_no_alt} immagini senza alt")
        for j in p.jsonld:
            try: json.loads(j)
            except Exception as e: errors.append(f"{rel}: JSON-LD non valido ({e})")
        if len(html) > 150_000: warns.append(f"{rel}: HTML pesante ({len(html)//1024} KB)")
        for l in p.links:
            if l.startswith("/") and not l.startswith("//"):
                path = l.split("#")[0].split("?")[0]
                base = os.environ.get("BASE_PATH", "").rstrip("/")
                if base and path.startswith(base + "/"):
                    path = path[len(base):]
                t = SITE / path.lstrip("/")
                if not (t.exists() or (t / "index.html").exists()):
                    errors.append(f"{rel}: link interno rotto → {l}")
    titles = {}
    for k, p in pages.items(): titles.setdefault(p.title, []).append(k)
    for t, ks in titles.items():
        if len(ks) > 1: errors.append(f"title duplicato '{t}': {ks}")
    sm = (SITE / "sitemap.xml").read_text()
    for k in pages:
        if k != "/404.html" and f"<loc>https://lacharmerie.com{k}</loc>" not in sm:
            warns.append(f"{k}: non presente nella sitemap")

    out = ROOT / "reports"; out.mkdir(exist_ok=True)
    rep = [f"# Audit SEO – {len(pages)} pagine", "", f"Errori: {len(errors)} · Avvisi: {len(warns)}", ""]
    rep += ["## Errori"] + [f"- {e}" for e in errors] + ["", "## Avvisi"] + [f"- {w}" for w in warns]
    (out / "audit-latest.md").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()

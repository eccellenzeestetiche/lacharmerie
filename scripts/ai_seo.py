#!/usr/bin/env python3
"""Ottimizzazione SEO automatica con Claude.

  python scripts/ai_seo.py article   -> scrive un nuovo articolo del blog (settimanale)
  python scripts/ai_seo.py optimize  -> riscrive title/description delle pagine che in
                                        Search Console hanno impressioni ma CTR o posizione
                                        migliorabili (mensile)

Richiede il secret ANTHROPIC_API_KEY. Senza chiave lo script esce senza fare nulla.
Ogni modifica passa poi da build + audit: se l'audit fallisce, il workflow non pubblica.
"""
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "data"
MODEL = "claude-opus-5-5"

# --- Tetto di spesa mensile (richiesta del centro: max 2 € al mese) ----------------------------
BUDGET_EUR = 2.0
USD_EUR = 0.93                      # cambio prudenziale
PRICE_IN, PRICE_OUT = 4.0, 20.0     # USD per milione di token (Claude Opus 5.5)
PRICE_CACHE_READ = 0.20
PRICE_SEARCH = 10.0 / 1000          # USD per ricerca web
NEXT_RUN_ESTIMATE_EUR = 0.55        # costo massimo stimato di un articolo
SPEND = ROOT / "reports" / "ai-spend.json"


def _spend_data():
    return json.loads(SPEND.read_text()) if SPEND.exists() else {}


def month_spend():
    return _spend_data().get(dt.date.today().strftime("%Y-%m"), 0.0)


def track(resp, label):
    """Calcola il costo reale di una risposta dall'usage e lo somma alla spesa del mese."""
    u = resp.usage
    searches = getattr(getattr(u, "server_tool_use", None), "web_search_requests", 0) or 0
    usd = ((u.input_tokens + (getattr(u, "cache_creation_input_tokens", 0) or 0) * 1.25) * PRICE_IN
           + (getattr(u, "cache_read_input_tokens", 0) or 0) * PRICE_CACHE_READ
           + u.output_tokens * PRICE_OUT) / 1e6 + searches * PRICE_SEARCH
    eur = usd * USD_EUR
    d = _spend_data(); k = dt.date.today().strftime("%Y-%m")
    d[k] = round(d.get(k, 0.0) + eur, 4)
    SPEND.parent.mkdir(exist_ok=True)
    SPEND.write_text(json.dumps(d, indent=1) + "\n")
    print(f"[spesa] {label}: {eur:.3f} € (mese {k}: {d[k]:.2f} € su {BUDGET_EUR:.2f} €)")


def budget_ok():
    spent = month_spend()
    if spent + NEXT_RUN_ESTIMATE_EUR > BUDGET_EUR:
        print(f"Budget mensile raggiunto ({spent:.2f} € su {BUDGET_EUR:.2f} €): nessuna chiamata AI fino al mese prossimo.")
        return False
    return True

STYLE = """Sei il copywriter SEO de La Charmerie, centro estetico e parrucchiere a Gallarate (VA),
Via Egidio Checchi 3, fondato nel 2009 dalle sorelle Elena e Laura Fino. Tel. 0331 220899.
Orari: mar-ven 9:00-19:30, sab 9:00-17:00. Il centro usa il "Metodo Estetico-Scientifico":
analisi iniziale, protocolli testati, obiettivi misurabili, monitoraggio dei risultati.
Consulenza iniziale gratuita. Offerte nuove clienti: Percorso Corpo 79 € (anziché 160 €),
Percorso Anti Age 69 € (anziché 140 €).

Regole di scrittura:
- Italiano naturale, caldo e professionale, seconda persona singolare al femminile quando ti
  rivolgi alla lettrice (la clientela è soprattutto femminile, ma i servizi sono anche per uomo).
- Utile prima che promozionale: rispondi davvero alla domanda di chi cerca.
- Niente promesse mediche, niente "definitivo", niente numeri inventati (prezzi, sedute,
  durate, percentuali, studi). Se un dato dipende dalla persona, dillo e rimanda alla consulenza.
- Non inventare recensioni, premi, certificazioni, macchinari o servizi non elencati.
- Inserisci la località (Gallarate, e quando naturale i comuni vicini) senza ripetizioni forzate.
- Link interni solo verso i percorsi elencati come disponibili, in formato Markdown relativo.
"""


def client():
    import anthropic
    return anthropic.Anthropic()


def site_paths():
    tr = json.loads((DATA / "trattamenti.json").read_text())
    paths = {"/": "Home", "/about/": "Chi siamo", "/il-metodo/": "Il Metodo", "/trattamenti/": "Tutti i trattamenti",
             "/contact/": "Contatti", "/appointment/": "Prenota", "/zone-servite/": "Zone servite", "/blog/": "Blog"}
    for c in tr["categories"]:
        paths[c["path"]] = c["name"]
    for t in tr["items"]:
        paths[f'/trattamenti/{t["slug"]}/'] = t["name"]
    for p in (ROOT / "src" / "blog").glob("*.md"):
        paths[f"/blog/{p.stem}/"] = "Articolo: " + p.stem.replace("-", " ")
    return paths, tr


def clean_links(md, paths):
    def fix(m):
        url = m.group(2)
        base = url.split("?")[0].split("#")[0]
        if url.startswith("http") or base in paths:
            return m.group(0)
        return m.group(1)  # link non valido: tieni solo il testo
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", fix, md)


def gsc():
    f = ROOT / "reports" / "gsc-latest.json"
    return json.loads(f.read_text()) if f.exists() else None


def parse(schema, prompt, max_tokens=16000):
    resp = client().messages.parse(
        model=MODEL, max_tokens=max_tokens, system=STYLE,
        output_config={"effort": "high"},
        messages=[{"role": "user", "content": prompt}],
        output_format=schema,
    )
    track(resp, "scrittura")
    if resp.stop_reason == "refusal":
        print("Richiesta rifiutata dal modello: nessuna modifica.")
        sys.exit(0)
    return resp.parsed_output


# ------------------------------------------------------------------ article
def research_trends(existing_titles, services):
    """Ricerca web: i temi di estetica più caldi in Italia in questo momento."""
    c = client()
    today = dt.date.today()
    prompt = f"""Oggi è il {today.isoformat()}. Cerca sul web quali sono i temi più caldi e discussi in Italia
nelle ultime 3-4 settimane su estetica, skincare, trattamenti viso e corpo, capelli e benessere
(notizie, tendenze social, stagionalità, domande frequenti delle persone).

Servizi che La Charmerie offre: {services}

Restituisci 6 temi in forma di elenco. Per ciascuno: titolo del tema, perché è attuale adesso (con la fonte e il
link), quale servizio de La Charmerie risponde a quel bisogno. Escludi temi che non c'entrano con i servizi del centro
e temi già trattati in questi articoli: {existing_titles}"""
    msgs = [{"role": "user", "content": prompt}]
    resp = None
    for _ in range(4):
        resp = c.beta.messages.create(
            model=MODEL, max_tokens=8000, system=STYLE,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "medium"},
            tools=[{"type": "web_search_20260209", "name": "web_search", "max_uses": 5,
                    "user_location": {"type": "approximate", "country": "IT", "region": "Lombardia",
                                      "city": "Gallarate", "timezone": "Europe/Rome"}}],
            messages=msgs,
        )
        track(resp, "ricerca web")
        if resp.stop_reason == "pause_turn":  # ricerca lunga: si continua dal punto in cui si è fermata
            msgs = msgs + [{"role": "assistant", "content": resp.content}]
            continue
        break
    if resp is None or resp.stop_reason == "refusal":
        return ""
    return "\n".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()


def article():
    from pydantic import BaseModel, Field

    class Article(BaseModel):
        title: str = Field(description="Titolo H1 dell'articolo, max 90 caratteri")
        seo_title: str = Field(description="Tag <title>, 35-60 caratteri, con la keyword")
        description: str = Field(description="Meta description, 120-155 caratteri")
        slug: str = Field(description="slug-in-minuscolo-con-trattini, max 60 caratteri")
        keyword: str = Field(description="Keyword principale, con riferimento locale (es. '... gallarate')")
        category: str = Field(description="Una parola: Viso, Corpo, Capelli, Epilazione, Guide o Benessere")
        image: str = Field(description="Immagine di copertina: una delle immagini disponibili, nome esatto")
        related: List[str] = Field(description="1-3 slug dei trattamenti collegati, presi dall'elenco")
        markdown: str = Field(description="Corpo in Markdown, 800-1200 parole, titoli ##, almeno 3 link interni, "
                                          "1-2 foto con la sintassi [[img:nome|testo alternativo|didascalia]], "
                                          "una sezione finale '## Fonti' con i link esterni usati; senza H1")

    kw = json.loads((DATA / "keywords.json").read_text())
    paths, tr = site_paths()
    slugs = {t["slug"]: t["name"] for t in tr["items"]}
    imgs = [k for k, v in json.loads((ROOT / "static" / "img" / "manifest.json").read_text()).items() if "widths" in v]
    posts = list((ROOT / "src" / "blog").glob("*.md"))
    existing = [p.stem for p in posts]
    titles = [re.search(r"^title: (.*)$", p.read_text(), re.M).group(1) for p in posts]

    trends = ""
    try:
        trends = research_trends(titles, ", ".join(slugs.values()))
    except Exception as e:  # la ricerca non deve bloccare l'articolo
        print("Ricerca tendenze non riuscita:", e)
    queue = [q for q in kw["queue"] if not q.get("done")][:4]
    g = gsc()
    hint = ""
    if g and g.get("opportunities"):
        hint = "Query reali da Search Console in posizione 4-20 (sfruttale se pertinenti):\n" + \
               "\n".join(f'- {o["query"]} (pos. {o["position"]}, {o["impressions"]} impressioni)' for o in g["opportunities"][:15])

    prompt = f"""Scrivi un nuovo articolo per il blog de La Charmerie.

1. Scegli UN tema tra i temi caldi qui sotto (il più utile per chi cerca un centro estetico a Gallarate e dintorni).
   Se la ricerca è vuota o nessun tema è adatto, usa una delle idee in coda.
2. Spiega il tema in modo chiaro e utile, poi collegalo in modo naturale alla soluzione che offre La Charmerie
   (trattamento, metodo, consulenza), senza toni da pubblicità.
3. Ottimizza per la ricerca locale: keyword con "Gallarate" (o comuni vicini) nel titolo SEO, nella description,
   in un titolo ## e nel testo, senza ripetizioni forzate.

TEMI CALDI (ricerca web di oggi):
{trends or '(ricerca non disponibile)'}

IDEE IN CODA: {json.dumps(queue, ensure_ascii=False)}
{hint}

Trattamenti (slug: nome): {json.dumps(slugs, ensure_ascii=False)}
Percorsi interni disponibili (usa solo questi per i link interni):
{json.dumps(paths, ensure_ascii=False, indent=0)}
Immagini disponibili (per copertina e [[img:...]]): {', '.join(imgs)}
Articoli già esistenti (non duplicarli): {json.dumps(titles, ensure_ascii=False)}

Chiudi con un paragrafo che invita alla consulenza gratuita con link a /appointment/ e al numero 0331 220899."""
    a = parse(Article, prompt)
    slug = re.sub(r"[^a-z0-9-]", "", a.slug.lower())[:60].strip("-")
    if not slug or slug in existing:
        slug = (slug or "articolo") + "-" + dt.date.today().strftime("%Y%m%d")
    image = a.image if a.image in imgs else "cosmetici-professionali-la-charmerie"
    body = clean_links(a.markdown.strip(), paths)
    related = [s for s in a.related if s in slugs][:3]
    one = lambda s: " ".join(s.split())
    fm = ["---", f"title: {one(a.title)}", f"seo_title: {one(a.seo_title)[:62]}", f"description: {one(a.description)[:160]}",
          f"date: {dt.date.today().isoformat()}", "author: Team La Charmerie", f"category: {one(a.category)}",
          f"img: {image}", f"keyword: {one(a.keyword)}", f"related: {', '.join(related)}", "generated: ai", "---"]
    (ROOT / "src" / "blog" / f"{slug}.md").write_text("\n".join(fm) + "\n" + body + "\n", encoding="utf-8")
    for q in kw["queue"]:  # se ha usato un'idea in coda, la segna come fatta
        if not q.get("done") and q.get("keyword") and q["keyword"].lower() in (a.keyword + " " + a.title).lower():
            q["done"] = True; q["slug"] = slug
    (DATA / "keywords.json").write_text(json.dumps(kw, ensure_ascii=False, indent=2) + "\n")
    print("Nuovo articolo:", slug)


# ------------------------------------------------------------------ optimize
def optimize():
    from pydantic import BaseModel, Field

    class Change(BaseModel):
        path: str
        title: str = Field(description="35-60 caratteri")
        description: str = Field(description="120-155 caratteri")
        reason: str

    class Plan(BaseModel):
        changes: List[Change] = Field(description="Al massimo 6 pagine")

    g = gsc()
    if not g:
        print("Nessun dato Search Console: ottimizzazione meta saltata.")
        return
    paths, tr = site_paths()
    seo = json.loads((DATA / "seo.json").read_text())
    current = {}
    for p in paths:
        f = ROOT / "_site" / p.lstrip("/") / "index.html"
        if f.exists():
            h = f.read_text()
            t = re.search(r"<title>(.*?)</title>", h, re.S)
            d = re.search(r'<meta name="description" content="(.*?)"', h)
            current[p] = {"title": t.group(1) if t else "", "description": d.group(1) if d else ""}
    prompt = f"""Ottimizza title e meta description per aumentare click e posizionamento.
Dati Search Console {g['period']}:
Pagine con CTR basso: {json.dumps(g['low_ctr_pages'], ensure_ascii=False)}
Query con potenziale (pos. 4-20): {json.dumps(g['opportunities'][:30], ensure_ascii=False)}
Query per pagina: {json.dumps(g['query_page'][:150], ensure_ascii=False)}

Title e description attuali: {json.dumps(current, ensure_ascii=False)}

Proponi modifiche solo dove i dati mostrano un margine reale. Ogni title deve restare unico,
contenere la query più rilevante per quella pagina e "Gallarate" quando ha senso.
Usa come path solo chiavi presenti tra quelle attuali."""
    plan = parse(Plan, prompt)
    titles = {v["title"] for v in current.values()}
    log = []
    for c in plan.changes[:6]:
        if c.path not in current or not (30 <= len(c.title) <= 65) or not (100 <= len(c.description) <= 165):
            continue
        if c.title in titles and c.title != current[c.path]["title"]:
            continue
        seo[c.path] = {"title": c.title.strip(), "description": c.description.strip(), "updated": dt.date.today().isoformat()}
        log.append(f"- `{c.path}`: «{current[c.path]['title']}» → «{c.title}» ({c.reason})")
    (DATA / "seo.json").write_text(json.dumps(seo, ensure_ascii=False, indent=2) + "\n")
    rep = ROOT / "reports" / "seo-changes.md"
    rep.parent.mkdir(exist_ok=True)
    with rep.open("a") as f:
        f.write(f"\n## {dt.date.today().isoformat()}\n" + ("\n".join(log) or "- nessuna modifica") + "\n")
    print("\n".join(log) or "Nessuna modifica proposta.")


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY non impostata: ottimizzazione AI saltata.")
        sys.exit(0)
    if not budget_ok():
        sys.exit(0)
    {"article": article, "optimize": optimize}[sys.argv[1]]()

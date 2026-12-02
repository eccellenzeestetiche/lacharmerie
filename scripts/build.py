#!/usr/bin/env python3
"""Genera il sito statico de La Charmerie in _site/.

Uso: python scripts/build.py
Richiede: jinja2, markdown, pillow (per le immagini Open Graph)
"""
import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

import markdown
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
STATIC = ROOT / "static"
OUT = ROOT / "_site"
TODAY = dt.date.today().isoformat()
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]


def load(name):
    return json.loads((SRC / "data" / name).read_text(encoding="utf-8"))


site = load("site.json")
tr = load("trattamenti.json")
seo = load("seo.json")
lastmod_store = load("lastmod.json")
img = json.loads((STATIC / "img" / "manifest.json").read_text())
cats = tr["categories"]
cats_by_id = {c["id"]: c for c in cats}
items = tr["items"]
items_by_slug = {t["slug"]: t for t in items}
for t in items:
    t["h1"] = f'{t["name"]} a Gallarate'

U = site["url"]
BID = "#business"


def date_it(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


# ----------------------------------------------------------------- schema.org
def business_schema():
    a = site["address"]
    services = []
    for c in cats:
        services.append({
            "@type": "OfferCatalog", "name": c["name"],
            "itemListElement": [{"@type": "Offer", "itemOffered": {
                "@type": "Service", "name": t["name"], "url": f'{U}/trattamenti/{t["slug"]}/'}}
                for t in items if t["category"] == c["id"]]})
    return {
        "@context": "https://schema.org",
        "@type": ["BeautySalon", "HairSalon"],
        "@id": U + "/" + BID,
        "name": site["name"],
        "alternateName": [site["legal_name"], "La Charmerie Gallarate", "La Charmerie Estetica e Parrucchiere"],
        "description": "Centro estetico e parrucchiere a Gallarate dal 2009. Trattamenti viso anti age, corpo, epilazione laser diodo, colorazioni bio, extension e acconciature con il Metodo Estetico-Scientifico.",
        "url": U + "/",
        "logo": {"@type": "ImageObject", "url": U + "/img/logo-la-charmerie.png", "width": 1080, "height": 420},
        "image": [U + "/img/elena-laura-fino-la-charmerie-1600.webp", U + "/img/team-la-charmerie-gallarate-1000.webp",
                  U + "/img/skin-analyzer-gallarate-1600.webp"],
        "legalName": site["company"],
        "vatID": "IT" + site["vat"],
        "taxID": site["vat"],
        "telephone": site["phone_e164"],
        "email": site["email"],
        "priceRange": "€€",
        "currenciesAccepted": "EUR",
        "foundingDate": site["founded"],
        "address": {"@type": "PostalAddress", "streetAddress": a["street"], "addressLocality": a["city"],
                    "postalCode": a["postal"], "addressRegion": a["province"], "addressCountry": a["country"]},
        "geo": {"@type": "GeoCoordinates", "latitude": site["geo"]["lat"], "longitude": site["geo"]["lng"]},
        "hasMap": f'https://www.google.com/maps?cid={site["maps_cid"]}',
        "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": h["days"],
                                       "opens": h["opens"], "closes": h["closes"]} for h in site["hours_schema"]],
        "sameAs": list(site["social"].values()) + [f'https://www.google.com/maps?cid={site["maps_cid"]}'],
        "founder": [{"@type": "Person", "name": "Elena Fino", "jobTitle": "Founder & Beauty Director"},
                    {"@type": "Person", "name": "Laura Fino", "jobTitle": "Founder & Creative Hair Director"}],
        "employee": [{"@type": "Person", "name": m["name"], "jobTitle": m["role"]} for m in site["team"]],
        "areaServed": [{"@type": "City", "name": x["name"]} for x in site["areas"]],
        "knowsAbout": ["Trattamenti viso anti age", "Pulizia viso", "Epilazione laser diodo", "Onda acustica",
                       "Pressoterapia", "Cellulite", "Rimodellamento corpo", "Colorazioni bio",
                       "Hair extension", "Acconciature sposa", "Parrucchiere donna e uomo"],
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Trattamenti La Charmerie", "itemListElement": services},
        "makesOffer": [{"@type": "Offer", "name": o["name"] + " – offerta nuove clienti", "price": o["price"],
                        "priceCurrency": "EUR", "url": U + "/appointment/"} for o in site["offers"]],
    }


def website_schema():
    return {"@context": "https://schema.org", "@type": "WebSite", "@id": U + "/#website", "url": U + "/",
            "name": "La Charmerie", "inLanguage": "it-IT", "publisher": {"@id": U + "/" + BID}}


def breadcrumb_schema(crumbs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": c["name"], "item": U + c["path"]}
        for i, c in enumerate(crumbs)]}


def webpage_schema(page, typ="WebPage"):
    s = {"@context": "https://schema.org", "@type": typ, "@id": page["canonical"] + "#webpage",
         "url": page["canonical"], "name": page["title"], "description": page["description"],
         "inLanguage": "it-IT", "isPartOf": {"@id": U + "/#website"}, "about": {"@id": U + "/" + BID},
         "primaryImageOfPage": f'{U}/img/og/{page["og_image"]}.jpg'}
    if page.get("lastmod"):
        s["dateModified"] = page["lastmod"]
    return s


def faq_schema(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}


def service_schema(t):
    c = cats_by_id[t["category"]]
    return {"@context": "https://schema.org", "@type": "Service", "name": t["name"],
            "serviceType": c["name"], "description": t["description"], "url": f'{U}/trattamenti/{t["slug"]}/',
            "image": f'{U}/img/{t["img"]}-{img[t["img"]]["widths"][-1]}.webp',
            "provider": {"@id": U + "/" + BID},
            "areaServed": [{"@type": "City", "name": x["name"]} for x in site["areas"][:10]]}


# ----------------------------------------------------------------- content
HOME_FAQ = [
    {"q": "Dove si trova La Charmerie?", "a": "Siamo in Via Egidio Checchi 3, 21013 Gallarate (VA), nel cuore della città, facilmente raggiungibili da Cardano al Campo, Cassano Magnago, Samarate e Busto Arsizio."},
    {"q": "Quali sono gli orari del centro estetico?", "a": "Siamo aperti dal martedì al venerdì dalle 9:00 alle 19:30 e il sabato dalle 9:00 alle 17:00. Domenica e lunedì chiuso."},
    {"q": "La prima consulenza è gratuita?", "a": "Sì. La consulenza iniziale, con l'analisi delle tue esigenze, è gratuita e senza impegno."},
    {"q": "Fate sia estetica sia parrucchiere?", "a": "Sì, La Charmerie è un centro estetico e parrucchiere: trattamenti viso, corpo, epilazione laser, tagli, colorazioni bio, extension e acconciature, tutto in un unico posto."},
    {"q": "Come posso prenotare?", "a": "Puoi chiamarci allo 0331 220899, scriverci a lacharmeriegallarate@gmail.com oppure compilare il modulo di prenotazione online: ti richiamiamo noi."},
    {"q": "Ci sono offerte per le nuove clienti?", "a": "Sì: il Percorso Corpo a 79 € anziché 160 € e il Percorso Anti Age a 69 € anziché 140 €."},
]
CAT_FAQ = {
    "viso": [
        {"q": "Qual è il trattamento viso più adatto a me?", "a": "Dipende dal tipo di pelle e dagli obiettivi. Per questo ogni percorso inizia con un'analisi gratuita della pelle, da cui nasce un protocollo personalizzato."},
        {"q": "I trattamenti viso sono adatti anche agli uomini?", "a": "Sì, tutti i nostri trattamenti viso sono adatti anche alla pelle maschile."},
        {"q": "C'è un'offerta per provare un trattamento anti age?", "a": "Sì, il Percorso Anti Age per nuove clienti costa 69 € anziché 140 €."},
    ],
    "corpo": [
        {"q": "Qual è il trattamento migliore contro la cellulite?", "a": "Non esiste un trattamento unico: dipende dal tipo di cellulite, dalla ritenzione e dal tono della pelle. Spesso combiniamo onda acustica, pressoterapia e bendaggi in un percorso su misura."},
        {"q": "L'epilazione laser è adatta a tutti i fototipi?", "a": "Utilizziamo un laser diodo 808 nm con raffreddamento integrato, indicato per tutti i fototipi, anche su pelle abbronzata, sempre dopo una valutazione."},
        {"q": "C'è un'offerta per iniziare un percorso corpo?", "a": "Sì, il Percorso Corpo per nuove clienti costa 79 € anziché 160 €."},
    ],
    "capelli": [
        {"q": "Fate servizi parrucchiere anche per uomo?", "a": "Sì, offriamo tagli e servizi dedicati sia alle donne sia agli uomini."},
        {"q": "Cosa sono le colorazioni bio?", "a": "Sono colorazioni con ingredienti naturali e vegani che rispettano capello e cuoio capelluto, rendendo i capelli più forti e luminosi."},
        {"q": "Fate acconciature per spose?", "a": "Sì, creiamo acconciature sposa su misura con prova dedicata, oltre ad acconciature per cerimonie ed eventi."},
    ],
}
ZONE_FAQ = [
    {"q": "Cerco un centro estetico vicino a me: da dove arrivano le vostre clienti?", "a": "Oltre che da Gallarate e dai suoi quartieri, le nostre clienti arrivano da Cardano al Campo, Cassano Magnago, Samarate, Busto Arsizio, Besnate, Jerago con Orago, Somma Lombardo e da tutta la provincia di Varese."},
    {"q": "Quanto dista La Charmerie da Busto Arsizio?", "a": "Circa 7 km: pochi minuti di auto."},
    {"q": "Siete un centro estetico anche per uomini?", "a": "Sì: epilazione laser, trattamenti viso e corpo e servizi parrucchiere sono disponibili anche per uomo."},
    {"q": "Serve prenotare?", "a": "Sì, lavoriamo su appuntamento per dedicarti il tempo necessario. Chiamaci allo 0331 220899 o prenota online."},
]
CAT_PHOTO = {"viso": "massaggio-viso-anti-age", "corpo": "onda-acustica-addome", "capelli": "parrucchiera-styling-salone"}
CAT_EXTRA = {"viso": ["Microblading e Permanent Make Up", "Laminazione ciglia", "Ricostruzione unghie"],
             "corpo": ["Epilazione Brazilian Skins", "Massaggi rilassanti", "Body wrap drenanti"],
             "capelli": site["other_services"]["capelli"]}
FEATURED = ["needling-viso-gallarate", "skin-analyzer-gallarate", "perfect-body", "pulizia-viso-gallarate",
            "epilazione-laser-gallarate", "global-age-performance", "pressoterapia-gallarate", "onda-acustica-cellulite",
            "analisi-capello-microcamera", "trattamento-anticaduta", "colorazioni-bio", "hair-extension-gallarate"]
NAV = [{"name": "Home", "path": "/"}, {"name": "Chi siamo", "path": "/about/"}, {"name": "Il Metodo", "path": "/il-metodo/"},
       {"name": "Trattamenti", "path": "/trattamenti/"}, {"name": "Blog", "path": "/blog/"},
       {"name": "Contatti", "path": "/contact/"}]
HOME = {"name": "Home", "path": "/"}


def parse_post(p: Path):
    raw = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    body = m.group(2)

    # Foto nel testo: [[img:nome-immagine|testo alternativo|didascalia]]
    def figure(mm):
        parts = mm.group(1).split("|")
        name, alt = parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")
        cap = parts[2].strip() if len(parts) > 2 else ""
        if name not in img:
            return ""
        ws = img[name]["widths"]
        srcset = ", ".join(f"/img/{name}-{w}.webp {w}w" for w in ws)
        mid = ws[1] if len(ws) > 1 else ws[0]
        html_fig = (f'<figure class="post-fig"><img src="/img/{name}-{mid}.webp" srcset="{srcset}" '
                    f'sizes="(max-width:980px) 92vw, 760px" width="{img[name]["w"]}" height="{img[name]["h"]}" '
                    f'alt="{alt}" loading="lazy" decoding="async">')
        if cap:
            html_fig += f"<figcaption>{cap}</figcaption>"
        return "\n" + html_fig + "</figure>\n"
    body = re.sub(r"\[\[img:([^\]]+)\]\]", figure, body)

    # Video in loop (stile GIF): [[video:nome|didascalia|immagine-poster]]
    def video(mm):
        parts = [x.strip() for x in mm.group(1).split("|")]
        name = parts[0]; cap = parts[1] if len(parts) > 1 else ""; poster = parts[2] if len(parts) > 2 else ""
        pa = f' poster="/img/{poster}-800.webp"' if poster in img else ""
        v = (f'<figure class="post-fig post-video"><video src="/video/{name}.mp4"{pa} autoplay muted loop playsinline '
             f'preload="metadata" aria-label="{cap}"></video>')
        if cap:
            v += f"<figcaption>{cap}</figcaption>"
        return "\n" + v + "</figure>\n"
    body = re.sub(r"\[\[video:([^\]]+)\]\]", video, body)
    md = markdown.Markdown(extensions=["toc", "tables", "sane_lists", "attr_list"])
    html = md.convert(body)
    html = re.sub(r'<a href="(https?://(?!lacharmerie\.com)[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', html)
    words = len(re.findall(r"\w+", body))
    meta.update({
        "slug": p.stem, "html": html, "read_min": max(2, round(words / 200)),
        "updated": meta.get("updated") or meta["date"], "date_it": date_it(meta["date"]),
        "related_list": [s.strip() for s in meta.get("related", "").split(",") if s.strip() in items_by_slug],
    })
    meta["updated_it"] = date_it(meta["updated"])
    if meta.get("img") not in img:
        meta["img"] = "cosmetici-professionali-la-charmerie"
    meta.setdefault("author", "Team La Charmerie")
    meta.setdefault("category", "Consigli")
    return meta


posts = sorted([parse_post(p) for p in (SRC / "blog").glob("*.md")], key=lambda x: x["date"], reverse=True)

# ----------------------------------------------------------------- rendering
env = Environment(loader=FileSystemLoader([str(SRC / "templates"), str(SRC / "pages")]), autoescape=True,
                  trim_blocks=True, lstrip_blocks=True)
css = (STATIC / "css" / "site.css").read_text()
css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
css = re.sub(r"\s*\n\s*", "", css)
build_id = hashlib.sha1((css + (STATIC / "js" / "site.js").read_text()).encode()).hexdigest()[:8]

pages = []  # (path, html, meta) per sitemap


def render(path, template, title, description, og_image, crumbs=None, schema_extra=(), sitemap=True,
           robots=None, section=None, priority="0.7", images=(), **ctx):
    ov = seo.get(path, {})
    canonical = U + path
    page = {"path": path, "title": ov.get("title", title), "description": ov.get("description", description),
            "canonical": canonical, "og_image": og_image, "crumbs": crumbs or [HOME],
            "section": section or "/" + path.strip("/").split("/")[0] + "/", "robots": robots,
            "lastmod": lastmod_store.get(path, {}).get("date")}
    page.update(ctx.pop("page_extra", {}))
    schema = [website_schema(), business_schema() if path in ("/", "/contact/", "/about/", "/zone-servite/") else None,
              webpage_schema(page, ctx.pop("webpage_type", "WebPage"))]
    if crumbs and len(crumbs) > 1:
        schema.append(breadcrumb_schema(crumbs))
    schema += list(schema_extra)
    page["schema"] = [s for s in schema if s]
    tpl = env.get_template(template)
    html = tpl.render(site=site, page=page, cats=cats, cats_by_id=cats_by_id, items=items, img=img, nav=NAV,
                      css=css, build_id=build_id, year=dt.date.today().year, posts=posts, **ctx)
    html = "\n".join(line.strip() for line in html.splitlines() if line.strip())
    dest = OUT / path.lstrip("/") / "index.html" if path.endswith("/") else OUT / path.lstrip("/")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")
    if sitemap:
        pages.append({"path": path, "html": html, "priority": priority, "images": images})
    return page


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for sub in ("fonts", "img", "js", "video"):
        shutil.copytree(STATIC / sub, OUT / sub, ignore=shutil.ignore_patterns("manifest.json"))
    for f in ("favicon.ico", "apple-touch-icon.png", ".htaccess"):
        shutil.copy(STATIC / f, OUT / f)

    def ogs(name, title):
        make_og(name, title)
        return name

    # Home
    render("/", "home.html", "Centro Estetico e Parrucchiere a Gallarate | La Charmerie",
           "Centro estetico e parrucchiere a Gallarate dal 2009: viso, corpo, epilazione laser e capelli con il Metodo Estetico-Scientifico. Consulenza gratuita.",
           ogs("elena-laura-fino-la-charmerie", "Centro estetico e parrucchiere a Gallarate"),
           schema_extra=[faq_schema(HOME_FAQ)], priority="1.0", section="/",
           featured=[items_by_slug[s] for s in FEATURED], home_faq=HOME_FAQ,
           images=["elena-laura-fino-ritratto", "team-la-charmerie-gallarate", "elena-laura-fino-la-charmerie"])
    # Pagine storiche (URL invariati per non perdere posizionamento)
    render("/about/", "about.html", "Chi Siamo – Elena e Laura Fino | La Charmerie Gallarate",
           "Dal 2009 Elena e Laura Fino guidano La Charmerie, centro estetico e parrucchiere a Gallarate: un team qualificato, tecnologie avanzate e passione per la bellezza.",
           ogs("elena-laura-fino-la-charmerie", "Chi siamo – Elena e Laura Fino"), crumbs=[HOME, {"name": "Chi siamo", "path": "/about/"}],
           webpage_type="AboutPage", priority="0.8", images=["elena-laura-fino-ritratto", "elena-fino-ritratto", "laura-fino-ritratto", "team-la-charmerie-gallarate"])
    render("/il-metodo/", "metodo.html", "Il Metodo Estetico-Scientifico | La Charmerie Gallarate",
           "Analisi iniziale, protocolli testati, obiettivi misurabili e monitoraggio costante: il Metodo Estetico-Scientifico de La Charmerie a Gallarate.",
           ogs("elena-e-laura-fondatrici-la-charmerie", "Il Metodo Estetico-Scientifico"),
           crumbs=[HOME, {"name": "Il Metodo", "path": "/il-metodo/"}], priority="0.8",
           images=["titolari-la-charmerie-gallarate"])
    render("/trattamenti/", "trattamenti.html", "Trattamenti Estetici e Parrucchiere a Gallarate | La Charmerie",
           "Tutti i trattamenti de La Charmerie a Gallarate: viso anti age, corpo e cellulite, epilazione laser diodo, tagli, colorazioni bio, extension e acconciature.",
           ogs("trattamento-viso-centro-estetico-gallarate", "Trattamenti estetici e parrucchiere"),
           crumbs=[HOME, {"name": "Trattamenti", "path": "/trattamenti/"}], webpage_type="CollectionPage", priority="0.9",
           schema_extra=[{"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
               {"@type": "ListItem", "position": i + 1, "url": f'{U}/trattamenti/{t["slug"]}/', "name": t["name"]}
               for i, t in enumerate(items)]}])
    render("/contact/", "contatti.html", "Contatti e Orari – Centro Estetico Gallarate | La Charmerie",
           "Contatta La Charmerie, Via Egidio Checchi 3, Gallarate (VA). Tel. 0331 220899. Aperti mar–ven 9:00–19:30, sabato 9:00–17:00. Consulenza gratuita.",
           ogs("consulenza-parrucchiere-gallarate", "Contatti e orari"), crumbs=[HOME, {"name": "Contatti", "path": "/contact/"}],
           webpage_type="ContactPage", priority="0.8", page_extra={"h1": "Contatti e orari"})
    render("/appointment/", "prenota.html", "Prenota un Appuntamento | La Charmerie Gallarate",
           "Prenota online il tuo appuntamento da La Charmerie a Gallarate: trattamenti viso, corpo, epilazione laser e parrucchiere. Ti richiamiamo noi.",
           ogs("analisi-viso-tecnologia", "Prenota un appuntamento"), crumbs=[HOME, {"name": "Prenota", "path": "/appointment/"}],
           priority="0.7", slug_map={t["slug"]: [t["name"], {"viso": "Trattamenti viso", "corpo": "Trattamenti corpo", "capelli": "Parrucchiere"}[t["category"]]] for t in items})
    render("/recensioni/", "recensioni.html", "Recensioni La Charmerie Gallarate: 4,7 su Google",
           "Leggi le recensioni Google delle clienti de La Charmerie, centro estetico e parrucchiere a Gallarate: 4,7 stelle su 39 recensioni.",
           ogs("elena-laura-fino-la-charmerie", "Le recensioni delle nostre clienti"),
           crumbs=[HOME, {"name": "Recensioni", "path": "/recensioni/"}], priority="0.7")
    render("/zone-servite/", "zone.html", "Centro Estetico Vicino a Me: Gallarate e Dintorni | La Charmerie",
           "Cerchi un centro estetico o un parrucchiere vicino a te? La Charmerie è a Gallarate, a pochi minuti da Busto Arsizio, Cardano al Campo, Cassano Magnago e Samarate.",
           ogs("titolari-la-charmerie-gallarate", "Centro estetico vicino a te"),
           crumbs=[HOME, {"name": "Zone servite", "path": "/zone-servite/"}], schema_extra=[faq_schema(ZONE_FAQ)],
           priority="0.8", page_extra={"faq": ZONE_FAQ})
    # Categorie
    for c in cats:
        offer = next((o for o in site["offers"] if o["category"] == c["id"]), None)
        render(c["path"], "categoria.html", c["title"], c["description"], ogs(c["img"], c["h1"]),
               crumbs=[HOME, {"name": "Trattamenti", "path": "/trattamenti/"}, {"name": c["name"], "path": c["path"]}],
               schema_extra=[faq_schema(CAT_FAQ[c["id"]])], section="/trattamenti/", priority="0.9",
               cat=c, cat_photo=CAT_PHOTO[c["id"]], cat_offer=offer, cat_faq=CAT_FAQ[c["id"]], extra_services=CAT_EXTRA[c["id"]],
               images=[c["img"], CAT_PHOTO[c["id"]]])
    # Trattamenti
    for t in items:
        c = cats_by_id[t["category"]]
        offer = next((o for o in site["offers"] if o["category"] == t["category"]), None) if t["category"] != "capelli" else None
        path = f'/trattamenti/{t["slug"]}/'
        render(path, "trattamento.html", t["title"], t["description"], ogs(t["img"], t["h1"]),
               crumbs=[HOME, {"name": "Trattamenti", "path": "/trattamenti/"}, {"name": c["name"], "path": c["path"]},
                       {"name": t["short_name"], "path": path}],
               schema_extra=[service_schema(t), faq_schema(t["faq"])], section="/trattamenti/", priority="0.8",
               t=t, cat=c, offer=offer, related=[items_by_slug[s] for s in t["related"] if s in items_by_slug],
               images=[t["img"]])
    # Blog
    render("/blog/", "blog_index.html", "Blog Bellezza e Benessere | La Charmerie Gallarate",
           "Consigli e guide del centro estetico La Charmerie di Gallarate: trattamenti viso, cellulite, epilazione laser, cura dei capelli e novità.",
           ogs("cosmetici-professionali-la-charmerie", "Blog e consigli di bellezza"),
           crumbs=[HOME, {"name": "Blog", "path": "/blog/"}], webpage_type="CollectionPage", priority="0.6")
    for p in posts:
        path = f'/blog/{p["slug"]}/'
        art = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"][:110],
               "description": p["description"], "datePublished": p["date"], "dateModified": p["updated"],
               "inLanguage": "it-IT", "mainEntityOfPage": U + path,
               "image": f'{U}/img/og/{p["img"]}.jpg',
               "author": {"@type": "Organization", "name": p["author"], "url": U + "/about/"},
               "publisher": {"@id": U + "/" + BID}}
        render(path, "blog_post.html", p.get("seo_title") or f'{p["title"]} | La Charmerie', p["description"], ogs(p["img"], p["title"]),
               crumbs=[HOME, {"name": "Blog", "path": "/blog/"}, {"name": p["title"], "path": path}],
               schema_extra=[art], section="/blog/", priority="0.6", page_extra={"og_type": "article"},
               post=p, related=[items_by_slug[s] for s in p["related_list"]],
               more=[x for x in posts if x["slug"] != p["slug"]][:3], images=[p["img"]])
    # 404 e redirect dei vecchi URL WooCommerce
    render("/404.html", "404.html", "Pagina non trovata | La Charmerie", "La pagina richiesta non esiste.",
           "team-la-charmerie-gallarate", sitemap=False, robots="noindex, follow")
    for old in ("shop", "shop-2", "cart-2", "checkout-2", "my-account-2", "wishlist", "chi-siamo", "contatti", "prenota"):
        target = {"chi-siamo": "/about/", "contatti": "/contact/", "prenota": "/appointment/"}.get(old, "/")
        d = OUT / old
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(
            f'<!doctype html><html lang="it"><head><meta charset="utf-8"><title>La Charmerie</title>'
            f'<meta name="robots" content="noindex, follow"><link rel="canonical" href="{U}{target}">'
            f'<meta http-equiv="refresh" content="0; url={target}"></head>'
            f'<body><a href="{target}">La Charmerie</a></body></html>', encoding="utf-8")

    write_extras()
    apply_base_path()


def apply_base_path():
    """Anteprima su eccellenzeestetiche.github.io/lacharmerie/: prefissa i percorsi interni.
    Non usato quando il dominio e' attivo (live=true)."""
    import os
    base = "" if site.get("live") else os.environ.get("BASE_PATH", "").rstrip("/")
    if not base:
        return

    def fix_srcset(m):
        parts = [x.strip() for x in m.group(2).split(",")]
        parts = [base + x if x.startswith("/") and not x.startswith("//") else x for x in parts]
        return m.group(1) + ", ".join(parts) + '"'

    for f in OUT.rglob("*.html"):
        h = f.read_text(encoding="utf-8")
        h = re.sub(r'((?:href|src|action|poster)=")/(?!/)', lambda m: m.group(1) + base + "/", h)
        h = re.sub(r'(srcset=")([^"]*)"', fix_srcset, h)
        h = h.replace("url(/fonts/", "url(" + base + "/fonts/").replace("url=/", "url=" + base + "/")
        f.write_text(h, encoding="utf-8")
    print("Percorsi di anteprima con base", base)


# ----------------------------------------------------------------- OG images
def make_og(name, title):
    out = STATIC / "img" / "og" / f"{name}.jpg"
    if not out.exists():
        try:
            from PIL import Image, ImageDraw, ImageOps
        except ImportError:
            return
        out.parent.mkdir(parents=True, exist_ok=True)
        src = STATIC / "img" / f'{name}-{img[name]["widths"][-1]}.webp'
        im = ImageOps.fit(Image.open(src).convert("RGB"), (1200, 630), centering=(0.5, 0.4))
        ov = Image.new("RGBA", (1200, 630), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        for x in range(1200):
            a = int(200 * max(0, 1 - x / 900))
            dr.line([(x, 0), (x, 630)], fill=(30, 25, 21, a))
        im = Image.alpha_composite(im.convert("RGBA"), ov)
        logo = Image.open(STATIC / "img" / "logo-la-charmerie-bianco.png").convert("RGBA")
        logo.thumbnail((420, 170))
        im.alpha_composite(logo, (50, 630 - logo.size[1] - 40))
        im.convert("RGB").save(out, "JPEG", quality=82, optimize=True, progressive=True)
    (OUT / "img" / "og").mkdir(parents=True, exist_ok=True)
    shutil.copy(out, OUT / "img" / "og" / f"{name}.jpg")


# ----------------------------------------------------------------- extras
def write_extras():
    changed = []
    # lastmod reale: cambia solo se il contenuto della pagina cambia
    for p in pages:
        h = hashlib.sha256(p["html"].encode()).hexdigest()[:16]
        rec = lastmod_store.get(p["path"])
        if not rec or rec["hash"] != h:
            lastmod_store[p["path"]] = {"hash": h, "date": TODAY}
            changed.append(U + p["path"])
    (SRC / "data" / "lastmod.json").write_text(json.dumps(lastmod_store, indent=1, sort_keys=True))
    (OUT / "changed-urls.json").write_text(json.dumps(changed))

    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for p in sorted(pages, key=lambda x: -float(x["priority"])):
        sm.append(f'<url><loc>{U}{p["path"]}</loc><lastmod>{lastmod_store[p["path"]]["date"]}</lastmod>'
                  f'<priority>{p["priority"]}</priority>')
        for i in p["images"]:
            if i in img and "widths" in img[i]:
                sm.append(f'<image:image><image:loc>{U}/img/{i}-{img[i]["widths"][-1]}.webp</image:loc></image:image>')
        sm.append('</url>')
    sm.append('</urlset>')
    (OUT / "sitemap.xml").write_text("\n".join(sm))
    # alias per il vecchio indice di All in One SEO
    (OUT / "page-sitemap.xml").write_text("\n".join(sm))

    (OUT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nDisallow: /changed-urls.json\n\n"
        f"Sitemap: {U}/sitemap.xml\n")

    # llms.txt per i motori di ricerca basati su AI
    a = site["address"]
    llms = [f"# La Charmerie – Centro estetico e parrucchiere a Gallarate", "",
            f"> Centro estetico e parrucchiere fondato nel 2009 da Elena e Laura Fino a Gallarate (VA). "
            f"Indirizzo: {a['street']}, {a['postal']} {a['city']} ({a['province']}). Telefono: {site['phone']}. "
            f"Email: {site['email']}. Orari: martedì–venerdì 9:00–19:30, sabato 9:00–17:00; domenica e lunedì chiuso.", "",
            "## Pagine principali", f"- [Home]({U}/)", f"- [Chi siamo]({U}/about/)", f"- [Il Metodo Estetico-Scientifico]({U}/il-metodo/)",
            f"- [Tutti i trattamenti]({U}/trattamenti/)", f"- [Contatti]({U}/contact/)", f"- [Prenota]({U}/appointment/)",
            f"- [Zone servite]({U}/zone-servite/)", "", "## Trattamenti"]
    for c in cats:
        llms.append(f"### {c['name']} – {U}{c['path']}")
        for t in items:
            if t["category"] == c["id"]:
                llms.append(f"- [{t['name']}]({U}/trattamenti/{t['slug']}/): {t['short']}")
    llms += ["", "## Offerte nuove clienti"] + [f"- {o['name']}: {o['price']} € anziché {o['old_price']} €" for o in site["offers"]]
    llms += ["", "## Blog"] + [f"- [{p['title']}]({U}/blog/{p['slug']}/)" for p in posts]
    (OUT / "llms.txt").write_text("\n".join(llms) + "\n")

    (OUT / "site.webmanifest").write_text(json.dumps({
        "name": "La Charmerie – Estetica e Parrucchiere", "short_name": "La Charmerie", "lang": "it",
        "start_url": "/", "display": "standalone", "background_color": "#FBF7F1", "theme_color": "#1E1915",
        "icons": [{"src": "/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/img/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, ensure_ascii=False))

    rss = ['<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
           f'<title>Blog La Charmerie</title><link>{U}/blog/</link><description>Consigli di bellezza dal centro estetico La Charmerie di Gallarate</description><language>it-it</language>',
           f'<atom:link href="{U}/feed.xml" rel="self" type="application/rss+xml"/>']
    for p in posts:
        d = dt.datetime.fromisoformat(p["date"]).strftime("%a, %d %b %Y 08:00:00 +0100")
        rss.append(f'<item><title>{escape(p["title"])}</title><link>{U}/blog/{p["slug"]}/</link>'
                   f'<guid>{U}/blog/{p["slug"]}/</guid><pubDate>{d}</pubDate><description>{escape(p["description"])}</description></item>')
    rss.append("</channel></rss>")
    (OUT / "feed.xml").write_text("".join(rss))

    (OUT / f'{site["indexnow_key"]}.txt').write_text(site["indexnow_key"])
    (OUT / ".nojekyll").write_text("")
    # Hosting: SiteGround (caricato da GitHub Actions via SSH). Il file CNAME serviva solo per GitHub Pages.
    print(f"Build ok: {len(pages)} pagine, {len(changed)} modificate")


if __name__ == "__main__":
    build()

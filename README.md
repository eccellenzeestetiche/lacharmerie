# La Charmerie – sito web

Sito statico di **La Charmerie**, centro estetico e parrucchiere a Gallarate (VA) – https://lacharmerie.com

Generato con Python (Jinja2 + Markdown). Il codice sta su GitHub; a ogni aggiornamento GitHub Actions costruisce il sito e lo carica su **SiteGround** via SSH. Un'automazione SEO gira ogni giorno.

## Struttura

| Cartella | Contenuto |
|---|---|
| `src/data/site.json` | Dati del centro: indirizzo, telefono, orari, team, offerte, recensioni, zone servite |
| `src/data/trattamenti.json` | Categorie e 20 trattamenti (testi, FAQ, SEO) |
| `src/data/seo.json` | Title/description modificati dall'automazione mensile (hanno la precedenza) |
| `src/data/keywords.json` | Parole chiave monitorate e coda degli articoli del blog |
| `src/blog/*.md` | Articoli del blog |
| `src/templates`, `src/pages` | Template HTML |
| `static/` | CSS, JS, font locali, immagini WebP ottimizzate |
| `scripts/` | Build, audit SEO, Search Console, IndexNow, scrittura AI |
| `reports/` | Audit, storico posizioni, modifiche SEO |

## Modificare il sito

- **Orari, telefono, offerte, prezzi, team** → `src/data/site.json`
- **Testi di un trattamento** → `src/data/trattamenti.json`
- **Nuovo articolo** → nuovo file `src/blog/nome-articolo.md` (copia l'intestazione di uno esistente)

Ogni modifica su `main` viene pubblicata automaticamente in 1–2 minuti.

## Build locale

```bash
pip install -r requirements.txt
python scripts/build.py      # genera _site/
python scripts/audit.py      # controlli SEO
python -m http.server 8000 --directory _site
```

## Automazione SEO (`.github/workflows/site.yml`)

| Quando | Cosa fa |
|---|---|
| Ogni push | Build, audit SEO bloccante, pubblicazione, notifica IndexNow |
| Ogni giorno | Sincronizza le recensioni Google, scarica i dati di Search Console, aggiorna la sitemap (lastmod reali), ripubblica |
| Ogni lunedì | Claude cerca sul web i temi di estetica più caldi del momento e scrive un articolo che li collega ai trattamenti de La Charmerie (con foto, link interni, fonti e keyword locale). Tetto di spesa: 2 € al mese, controllato in `reports/ai-spend.json` |
| Il 1° del mese | Claude riscrive title/description delle pagine con CTR basso; apre un'issue con il report |

### Secrets da impostare (Settings → Secrets and variables → Actions)

- `ANTHROPIC_API_KEY` – per articoli e ottimizzazioni AI (senza, quei passaggi vengono saltati)
- `GOOGLE_PLACES_API_KEY` – chiave Google Places API: sincronizza ogni giorno voto, numero e nuove recensioni Google
- `GSC_CREDENTIALS` – JSON di un service account Google aggiunto come utente in Search Console (senza, i dati di posizionamento non vengono letti)

## Hosting su SiteGround

- GitHub Actions costruisce il sito e lo pubblica nel ramo `deploy` del repository (con un file `VERSION`).
- Su SiteGround un **cron job ogni 15 minuti** esegue `scripts/siteground_pull.sh`: se la versione è cambiata scarica il ramo `deploy` e aggiorna `~/www/lacharmerie.com/public_html`. Nessuna password o chiave necessaria (repository pubblico).
- Log delle pubblicazioni: `~/www/lacharmerie.com/deploy.log`.
- Il vecchio WordPress è stato spostato in `~/www/lacharmerie.com/wp-backup-AAAAMMGG-HHMM/` (database invariato): per ripristinarlo basta riportare quei file in `public_html`.
- Regole server (HTTPS, redirect 301 dai vecchi URL, cache) in `static/.htaccess`.
- DNS ed email restano su SiteGround.

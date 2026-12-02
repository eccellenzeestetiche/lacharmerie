#!/usr/bin/env python3
"""Converte le immagini sorgente in WebP responsive con nomi SEO-friendly.

Uso:  python scripts/optimize_images.py <cartella_sorgente>
Output: static/img/<nome>-<larghezza>.webp  +  static/img/manifest.json
Per aggiungere una nuova foto: mettila in una cartella, aggiungi la riga in MAP e rilancia.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "img"
WIDTHS = [480, 800, 1200, 1600]

# file sorgente -> nome SEO
MAP = {
    "2025-07-Progetto-senza-titolo-30.png": "elena-laura-fino-centro-estetico-gallarate",
    "2026-03-team.png": "team-la-charmerie-gallarate",
    "2025-07-Progetto-senza-titolo-38.png": "elena-e-laura-fondatrici-la-charmerie",
    "2025-07-Progetto-senza-titolo-39.png": "titolari-la-charmerie-gallarate",
    "2025-07-223.png": "elena-fino-beauty-director",
    "2025-09-Progetto-senza-titolo-43.png": "laura-fino-hair-director",
    "2025-07-615.png": "giovanna-hair-specialist",
    "2025-07-226-scaled.png": "consulenza-colore-capelli-gallarate",
    "2025-07-123-scaled.png": "trattamento-viso-centro-estetico-gallarate",
    "2025-11-Progetto-senza-titolo-57.png": "massaggio-viso-anti-age",
    "2025-07-Progetto-senza-titolo-33.png": "analisi-pelle-skin-scanner",
    "2025-09-SITO-la-charmerie.png": "perfect-body-trattamento-corpo",
    "2025-07-1211.png": "pure-skin-pulizia-viso",
    "2025-07-515.png": "acconciature-gallarate",
    "2025-07-910.png": "global-age-performance-anti-age",
    "2025-07-1011.png": "onda-acustica-cellulite",
    "2025-09-SITO-la-charmerie-2.png": "pressoterapia-gallarate",
    "2025-07-154.png": "biolift-effetto-lifting",
    "2025-07-412.png": "colorazioni-bio-capelli",
    "2025-07-146.png": "new-skin-scrub-corpo",
    "2025-07-1111.png": "perfect-skin-peeling-viso",
    "2025-07-122.png": "stiratura-capelli",
    "2025-07-87.png": "epilazione-laser-diodo-808",
    "2025-07-322.png": "hair-extension-gallarate",
    "2025-07-225.png": "oxy-station-capelli",
    "2025-09-SITO-la-charmerie-1.png": "personal-bio-trainer-dhea",
    "2025-07-711.png": "rimodellamento-corpo-tecnologia",
    "2025-07-ALE05526-scaled.jpg": "parrucchiera-styling-salone",
    "2025-07-ALE05529-scaled.jpg": "taglio-capelli-donna-gallarate",
    "2025-07-ALE05605-scaled.jpg": "lavaggio-capelli-salone",
    "2025-07-ALE05722-scaled.jpg": "trattamento-anticaduta-cuoio-capelluto",
    "2025-07-ALE05767-scaled.jpg": "piega-capelli-salone",
    "2025-07-ALE05807-scaled.jpg": "ricostruzione-capelli-piega",
    "2025-07-ALE05811-scaled.jpg": "consulenza-parrucchiere-gallarate",
    "2025-07-ALE05825-scaled.jpg": "tecnologia-trattamenti-corpo",
    "2025-07-ALE05849-scaled.jpg": "bendaggio-gambe-drenante",
    "2025-07-ALE05859-scaled.jpg": "bendaggio-elastocompressivo",
    "2025-07-ALE05885-scaled.jpg": "prodotti-professionali-corpo",
    "2025-07-ALE05895-scaled.jpg": "massaggio-corpo-addome",
    "2025-07-ALE05904-scaled.jpg": "trattamento-addome-rimodellante",
    "2025-07-ALE05975-scaled.jpg": "onda-acustica-addome",
    "2025-07-ALE06022-scaled.jpg": "onda-acustica-trattamento-corpo",
    "2025-07-ALE06066-scaled.jpg": "trattamento-viso-siero",
    "2025-07-ALE06079-scaled.jpg": "massaggio-viso-rilassante",
    "2025-07-ALE06091-scaled.jpg": "massaggio-viso-relax",
    "2025-07-ALE06106-scaled.jpg": "analisi-viso-tecnologia",
    "2025-07-ALE06131-scaled.jpg": "cosmetici-professionali-la-charmerie",
    "2025-07-ALE06178-scaled.jpg": "epilazione-laser-trattamento",
    "2025-07-ALE06279-scaled.jpg": "peeling-viso-professionale",
    "2025-07-ALE06312-scaled.jpg": "skin-led-mask-maschera-viso",
    "2025-07-ALE06378-scaled.jpg": "elena-fino-cosmetici",
    "2025-07-ALE06388-scaled.jpg": "trattamento-viso-idratante",
    "2025-07-ALE06517-scaled.jpg": "trattamento-viso-tecnologia",
    "2025-07-breadcumb-bg-4.jpg": "team-banner",
}

# Loghi: restano PNG (trasparenza) + WebP
LOGOS = {
    "2025-06-222.png": "logo-la-charmerie",
    "2025-06-121.png": "logo-la-charmerie-bianco",
    "2025-09-cropped-La-Charmerie-LOGO-1080-x-420-px-1.png": "logo-la-charmerie-tondo",
}


# Shooting 2026 (cartella "SHOOTING LA CHARMERIE", ritagli già preparati con nome SEO)
NEW = ["elena-fino-ritratto", "laura-fino-ritratto", "elena-laura-fino-la-charmerie", "elena-laura-fino-ritratto",
       "needling-viso-gallarate", "needling-elena-fino", "skin-analyzer-gallarate", "skin-analyzer-risultati",
       "anticaduta-lavaggio-laura", "trattamento-viso-elena-fino"]


def main(src: Path, new_src: Path = None):
    OUT.mkdir(parents=True, exist_ok=True)
    mf = OUT / "manifest.json"
    manifest = json.loads(mf.read_text()) if mf.exists() else {}
    jobs = dict(MAP)
    if new_src:
        src_new = {f.name: f.stem for f in sorted(new_src.glob("*.jpg")) if not f.name.startswith("._")}
        jobs = src_new
        src = new_src
    for fname, name in jobs.items():
        p = src / fname
        if not p.exists():
            print("manca", fname)
            continue
        im = ImageOps.exif_transpose(Image.open(p))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            im = bg
        im = im.convert("RGB")
        w, h = im.size
        widths = [x for x in WIDTHS if x < w] + [min(w, WIDTHS[-1])]
        widths = sorted(set(widths))
        for tw in widths:
            th = round(h * tw / w)
            im.resize((tw, th), Image.LANCZOS).save(OUT / f"{name}-{tw}.webp", "WEBP", quality=78, method=6)
        manifest[name] = {"w": w if w <= WIDTHS[-1] else WIDTHS[-1],
                          "h": round(h * min(w, WIDTHS[-1]) / w), "widths": widths}
        print(f"ok {name} {widths}")
    if new_src:
        mf.write_text(json.dumps(manifest, indent=1))
        return
    for fname, name in LOGOS.items():
        p = src / fname
        im = Image.open(p).convert("RGBA")
        im.save(OUT / f"{name}.png", optimize=True)
        im.save(OUT / f"{name}.webp", "WEBP", quality=90, method=6)
        manifest[name] = {"w": im.size[0], "h": im.size[1], "logo": True}
    # Favicon e icone app dal logo tondo
    ico = Image.open(src / "2025-09-cropped-La-Charmerie-LOGO-1080-x-420-px-1.png").convert("RGBA")
    ico.resize((180, 180), Image.LANCZOS).save(ROOT / "static" / "apple-touch-icon.png", optimize=True)
    ico.resize((192, 192), Image.LANCZOS).save(OUT / "icon-192.png", optimize=True)
    ico.resize((512, 512), Image.LANCZOS).save(OUT / "icon-512.png", optimize=True)
    ico.save(ROOT / "static" / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    # python scripts/optimize_images.py <sorgente_originali> [--new <cartella_ritagli_shooting>]
    if len(sys.argv) > 2 and sys.argv[2] == "--new":
        main(None, Path(sys.argv[3]))
    else:
        main(Path(sys.argv[1]))

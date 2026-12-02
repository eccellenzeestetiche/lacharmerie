#!/bin/bash
# Pubblicazione su SiteGround senza credenziali: eseguito dal cron job di SiteGround ogni 15 minuti.
# Scarica il sito già costruito dal ramo "deploy" del repository pubblico su GitHub e lo pubblica
# solo se la versione è cambiata. Alla prima esecuzione sposta il vecchio WordPress in un backup.
set -euo pipefail

REPO="eccellenzeestetiche/lacharmerie"
SITE="$HOME/www/lacharmerie.com"
DOC="$SITE/public_html"
STATE="$SITE/.deployed-version"
LOG="$SITE/deploy.log"

# permessi corretti sempre (la cartella pubblica deve essere leggibile dal web server)
[ -d "$DOC" ] && chmod 755 "$DOC"

new=$(curl -fsSL "https://raw.githubusercontent.com/$REPO/deploy/VERSION?$(date +%s)" | tr -dc 'a-f0-9')
[ -n "$new" ] || exit 0
cur=$(cat "$STATE" 2>/dev/null || echo none)
[ "$cur" = "$new" ] && exit 0

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/deploy" | tar xz -C "$tmp" --strip-components=1
# controlli minimi: il pacchetto deve contenere il sito e corrispondere alla versione attesa
[ -f "$tmp/index.html" ] && [ -f "$tmp/404.html" ] || { echo "$(date -u +%FT%TZ) pacchetto incompleto" >> "$LOG"; exit 1; }
[ "$(tr -dc 'a-f0-9' < "$tmp/VERSION")" = "$new" ] || exit 0

mkdir -p "$DOC"
# prima pubblicazione: il vecchio WordPress va in una cartella di backup non visibile dal web
if [ -f "$DOC/wp-config.php" ]; then
  backup="$SITE/wp-backup-$(date +%Y%m%d-%H%M)"
  mkdir -p "$backup"
  shopt -s dotglob
  for f in "$DOC"/*; do
    [ "$(basename "$f")" = ".well-known" ] && continue
    mv "$f" "$backup/"
  done
  shopt -u dotglob
  echo "$(date -u +%FT%TZ) WordPress spostato in $backup" >> "$LOG"
fi

rm -f "$tmp/VERSION"
# permessi standard per il web: cartelle 755, file 644
chmod 755 "$tmp"
find "$tmp" -type d -exec chmod 755 {} +
find "$tmp" -type f -exec chmod 644 {} +
if command -v rsync >/dev/null 2>&1; then
  rsync -a --delete --exclude '.well-known/' "$tmp/" "$DOC/"
else
  cp -a "$tmp/." "$DOC/"
fi
chmod 755 "$DOC"
echo "$new" > "$STATE"
echo "$(date -u +%FT%TZ) pubblicata versione $new" >> "$LOG"

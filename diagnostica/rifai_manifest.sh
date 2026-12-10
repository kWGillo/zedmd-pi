#!/bin/bash
#
# Rigenera le impronte md5 dei due manifest, dalla radice del progetto.
#
#   bash diagnostica/rifai_manifest.sh          nella cartella del progetto
#   bash diagnostica/rifai_manifest.sh /percorso
#
# `verify.sh` controlla le impronte; fino alla 16.4 nessuno nel repository le
# **generava**: la regola viveva in uno script di servizio fuori dal progetto,
# e quando quella cartella e' sparita si e' portata via l'unico posto in cui
# era scritta. Adesso sta qui, accanto agli altri attrezzi da scrivania.
#
# Le due liste, e perche' sono due:
#
#   manifest.md5          tutto cio' che sta nel pacchetto, meno docs/, .git,
#                         __pycache__, i .pyc, i manifest stessi e i tre file
#                         del repository (README, CHANGELOG, LICENSE)
#   manifest-install.md5  come sopra, meno i sei file che in /opt/dmd non
#                         vengono copiati: l'installazione non contiene gli
#                         script che la installano.
#
set -eu

RADICE="$(cd "${1:-$(dirname "$0")/..}" && pwd)"
cd "$RADICE"

ESCLUSI_INSTALL=".gitignore config.json dmd.service install.sh update.sh verify.sh"

# I candidati. In un clone git sono **i file del progetto**, cioe' quelli che
# git tiene o terrebbe (`--exclude-standard` rispetta `.gitignore`): il
# pacchetto si fa da git, e un file che git ignora nel pacchetto non c'e'.
# Con `find` la 17.4.24, rigenerata su un Mac, ha messo nei manifest il
# `.DS_Store` della cartella: archivio «non integro» e aggiornamento
# rifiutato su tutti i pannelli. Fuori da un clone resta `find`.
candidati() {
    if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        git ls-files --cached --others --exclude-standard \
            | while read -r nome; do [ -f "$nome" ] && printf "./%s\n" "$nome"; done
    else
        find . -type f
    fi
}

elenco() {
    candidati \
        | grep -v -e '^\./\.git/' -e '^\./docs/' -e '/__pycache__/' -e '\.pyc$' \
                  -e '/\.DS_Store$' \
                  -e '^\./manifest\.md5$' -e '^\./manifest-install\.md5$' \
                  -e '^\./README\.md$' -e '^\./CHANGELOG\.md$' -e '^\./LICENSE$' \
        | sed 's|^\./||' | LC_ALL=C sort
}

impronte() {
    while read -r nome; do
        printf "%s  %s\n" "$(md5sum "$nome" | cut -d' ' -f1)" "$nome"
    done
}

elenco | impronte > manifest.md5

elenco | while read -r nome; do
    salta=""
    for escluso in $ESCLUSI_INSTALL; do
        [ "$nome" = "$escluso" ] && salta=1
    done
    [ -z "$salta" ] && printf "%s\n" "$nome"
done | impronte > manifest-install.md5

printf "manifest.md5:         %d file\n" "$(wc -l < manifest.md5)"
printf "manifest-install.md5: %d file\n" "$(wc -l < manifest-install.md5)"

#!/bin/bash
#
# Publie l'interface de Symbolic dans /var/www/slashbin.net/symbolic/ et redémarre le moteur
# (service utilisateur symbolic.service, voir deploy/symbolic.service).
#
# La cible contient des fichiers qui appartiennent au site (dépôt de slashbin.net) et pas à
# Symbolic : index.php (la page, avec le lien de retour), api.php (le relais vers le moteur, avec
# la limite de débit) et .htaccess. rsync --delete les supprimerait : ils sont exclus, ce qui les
# protège aussi de la suppression. Seuls les fichiers de symbolic/static/ sont copiés.

set -euo pipefail

SOURCE="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${SYMBOLIC_TARGET:-/var/www/slashbin.net/symbolic}"

cd "$SOURCE"
# Tests (une classe par processus, sur tous les cœurs), puis réponses de référence (tests/golden.json) et exemples des
# README : toute réponse changée arrête la publication (si le changement est voulu : tools/golden.py update).
# Une version des fichiers déjà vérifiée (dans une copie de travail, par exemple) ne l'est pas une seconde fois :
# voir tools/verify.py ; SYMBOLIC_FORCE_CHECKS=1 pour tout relancer.
python3 tools/verify.py

echo "=== Données d'Earth ==="
python3 deploy/sync_earth.py --check "${EARTH_DIR:-$HOME/Earth}" \
    || echo "  (attention : la copie n'est pas à jour ; elle est publiée telle quelle)" >&2

echo "=== Publication vers $TARGET ==="
mkdir -p "$TARGET"
rsync -rlt --delete --chmod=D775,F664 \
    --exclude='index.php' --exclude='api.php' --exclude='.htaccess' \
    "$SOURCE/symbolic/static/" "$TARGET/"

echo "=== Moteur ==="
if systemctl --user cat symbolic.service >/dev/null 2>&1; then
    systemctl --user restart symbolic.service
    for _ in $(seq 1 30); do
        curl -fsS -o /dev/null "http://127.0.0.1:8031/api/query?i=1%2B1" 2>/dev/null && break
        sleep 1
    done
    systemctl --user --no-pager --lines=3 status symbolic.service | sed -n '1,3p;/Confinement/p'
else
    echo "  symbolic.service n'est pas installé (voir deploy/symbolic.service)." >&2
fi

echo "=== Vérification ==="
for required in index.php api.php .htaccess index.html i18n.js app.js plot.js style.css world.json; do
    if [[ -e "$TARGET/$required" ]]; then
        echo "  ok      $required"
    else
        echo "  MANQUE  $required" >&2
        exit 1
    fi
done
echo "Accessible via : https://www.slashbin.net/symbolic/"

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

echo "=== Tests ==="
cd "$SOURCE"
# Une classe de tests par processus, sur tous les cœurs (python3 -m unittest : les mêmes, l'une après l'autre).
python3 -W ignore tools/run_tests.py 2>&1 | tail -40

echo "=== Réponses de référence (tests/golden.json) et exemples des README ==="
# Toute réponse changée arrête la publication : si le changement est voulu, tools/golden.py update.
# --readme : les contrôles de tools/check_readme.py, sur les mêmes réponses (chaque exemple n'est calculé qu'une fois).
python3 -W ignore tools/golden.py check --readme 2>&1 | tail -60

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

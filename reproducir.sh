#!/usr/bin/env bash
# Corre en orden los scripts del artículo. Requiere la GEIH en data/GEIH/ y el entorno de requirements.lock (ver README).
# Uso: ./reproducir.sh
set -euo pipefail
cd "$(dirname "$0")"

for s in 01_series_2007_2026 02_tramos_final 03_figuras_articulo \
         04_revision_robustez 05_tramos_zonas 06_ocupados_en_minimo; do
    echo "== scripts/$s"; python "scripts/$s.py"
done

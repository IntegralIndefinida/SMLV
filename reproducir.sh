#!/usr/bin/env bash
# Corre en orden los scripts que sostienen el artículo. Requiere la GEIH en data/GEIH/ y el entorno de
# requirements.lock (ver README). Uso: ./reproducir.sh [--apendice]
set -euo pipefail
cd "$(dirname "$0")"

for s in 01_geih_personas 02_celdas_brecha 04_base_celda_mes 09_otros_efectos 10_series_2007_2026 \
         11_tramos_salariales 12_delta_2011_2026 13_tramos_final 14_figuras_articulo \
         15_revision_robustez 16_revision_ronda2; do
    echo "== $s"; python "scripts/$s.py"
done

if [[ "${1:-}" == "--apendice" ]]; then
    # Apéndice A (diseño abandonado). 03_did_apilado.py se omite: se queda sin memoria con 15 GB de RAM
    # y ninguna cifra del artículo sale de él.
    python scripts/06_contaminacion_control.py
    python scripts/apendice_a/05_tendencias_paralelas.py
    python scripts/apendice_a/07_figuras_validez.py
    python scripts/apendice_a/08_cifras_complementarias.py --colapso
fi

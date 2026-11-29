#!/usr/bin/env bash
# Corre en orden los scripts del artículo. Requiere la GEIH en data/GEIH/ y el entorno de requirements.lock (ver README).
# Uso: ./reproducir.sh
set -euo pipefail
cd "$(dirname "$0")"

# 02_tramos_salariales.py no se corre: es el módulo de funciones que usa 03
for s in 01_series_2007_2026 03_tramos_final 04_figuras_articulo \
         05_revision_robustez 06_revision_ronda2 07_tramos_zonas 08_salto_educativo 09_ocupados_en_minimo; do
    echo "== scripts/$s"; python "scripts/$s.py"
done

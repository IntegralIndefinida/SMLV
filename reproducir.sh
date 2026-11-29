#!/usr/bin/env bash
# Corre en orden los scripts del artículo. Requiere la GEIH en data/GEIH/ y el entorno de requirements.lock (ver README).
# Uso: ./reproducir.sh
set -euo pipefail
cd "$(dirname "$0")"

# 11_tramos_salariales.py no se corre: es el módulo de funciones que usa 13
for s in 10_series_2007_2026 13_tramos_final 14_figuras_articulo \
         15_revision_robustez 16_revision_ronda2 17_tramos_zonas 18_salto_educativo 19_ocupados_en_minimo; do
    echo "== scripts/$s"; python "scripts/$s.py"
done

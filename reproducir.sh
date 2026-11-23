#!/usr/bin/env bash
# Corre en orden los scripts de cada diseño. Requiere la GEIH en data/GEIH/ y el entorno de requirements.lock
# (ver README). Uso: ./reproducir.sh [tramos|did|todo] [--apendice]
set -euo pipefail
cd "$(dirname "$0")"

diseno=todo; apendice=0
for a in "$@"; do
    case $a in
        tramos|did|todo) diseno=$a ;;
        --apendice) apendice=1 ;;
        *) echo "uso: ./reproducir.sh [tramos|did|todo] [--apendice]"; exit 1 ;;
    esac
done

if [[ $diseno != did ]]; then       # análisis por tramos: el del artículo
    for s in 10_series_2007_2026 11_tramos_salariales 13_tramos_final 14_figuras_articulo \
             15_revision_robustez 16_revision_ronda2 17_tramos_zonas; do
        echo "== tramos/$s"; python "tramos/scripts/$s.py"
    done
fi

if [[ $diseno != tramos ]]; then    # diseño por celdas (DiD), fuera del artículo
    for s in 01_geih_personas 02_celdas_brecha 04_base_celda_mes 09_otros_efectos 12_delta_2011_2026 \
             14_figura_falsos2026; do
        echo "== did/$s"; python "did/scripts/$s.py"
    done
    if (( apendice )); then
        # Diseño inicial. 03_did_apilado.py se omite: se queda sin memoria con 15 GB de RAM.
        python did/scripts/06_contaminacion_control.py
        python did/scripts/apendice_a/05_tendencias_paralelas.py
        python did/scripts/apendice_a/07_figuras_validez.py
        python did/scripts/apendice_a/08_cifras_complementarias.py --colapso
    fi
fi

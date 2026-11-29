"""Etapa 4' del pipeline de ARS: remanente de RR-06 en la verificación (etapa 3').

Versión de la especificación principal que repondera 2026 solo por área × sexo × edad: lleva la estructura de
2026 a la de febrero–junio de 2025 dentro de cada mes, sin tocar la educación. La composición fija del script 13
hace lo contrario: conserva área × sexo × edad y fija la educación dentro de cada celda.

Uso: python tramos/scripts/16_revision_ronda2.py
Salida: output/m2_rev2_reponderar_ase.csv (versiones principal, sin reponderar y solo área × sexo × edad)
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"

ruta = Path(__file__).resolve().parent / "13_tramos_final.py"
spec = importlib.util.spec_from_file_location("m13", ruta)
m13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m13)
m10, m11, WBAR, NOR = m13.m10, m13.m11, m13.WBAR, m13.NORMALES


def celda(d: pd.DataFrame) -> pd.Series:
    ed = pd.cut(d["edad"], [14, 24, 34, 44, 54, 200], labels=False)  # mismos grupos que comun.reponderar
    return d["area"].astype(int).astype(str) + "|" + d["mujer"].astype(str) + "|" + ed.astype(str)


def solo_area_sexo_edad(d25: pd.DataFrame, d26: pd.DataFrame) -> pd.DataFrame:
    """2026 con la participación de cada área × sexo × edad de 2025 y el total mensual de 2026."""
    ref = d25[d25["mes"].isin(m11.MESES)]
    p25 = ref.groupby(celda(ref))["fex"].sum()
    p25 /= p25.sum()
    d = d26.copy()
    d["fex"] = d["fex"].astype(float)
    c = celda(d)
    for mes in d["mes"].unique():
        m = (d["mes"] == mes).to_numpy()
        tot = d.loc[m, "fex"].sum()
        p26 = d.loc[m].groupby(c[m])["fex"].sum() / tot
        factor = (p25 / p26).reindex(c[m]).to_numpy()
        d.loc[m, "fex"] = d.loc[m, "fex"].to_numpy() * np.nan_to_num(factor, nan=1.0)
        d.loc[m, "fex"] *= tot / d.loc[m, "fex"].sum()
    return d


def main():
    p = m11.ipc()
    precios = {a: p.loc[(a, slice(1, 5))].mean() for a in m11.ANIOS}
    base = {a: m10.cargar(a) for a in m11.ANIOS}
    ase = solo_area_sexo_edad(base[2025], base[2026])
    # El total de cada mes se conserva: la reponderación solo mueve peso entre celdas.
    assert np.allclose(ase.groupby("mes")["fex"].sum(), base[2026].groupby("mes")["fex"].sum())

    # estimar() tiene fijo el evento "2026_cf": la versión nueva entra en ese lugar en una segunda corrida.
    res, _ = m13.estimar(m13.con_composicion_fija(base), precios)
    res_ase, _ = m13.estimar({**base, "2026_cf": ase}, precios)
    filas = (m13.resumir(res, NOR, WBAR, "2026_cf", "principal (composición educativa fija)")
             + m13.resumir(res, NOR, WBAR, "2026", "sin reponderar")
             + m13.resumir(res_ase, NOR, WBAR, "2026_cf", "solo área × sexo × edad"))
    out = pd.DataFrame(filas)
    out.to_csv(SALIDA / "m2_rev2_reponderar_ase.csv", index=False)
    pd.set_option("display.width", 220)
    print(out[["variante", "grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto",
               "p_empleo", "ventana_pct", "elasticidad"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()

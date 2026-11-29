"""Etapa 4 del pipeline de ARS: análisis pedidos por la revisión (RR-04 y RR-05), con las funciones de 13.

RR-04: razón entre el mínimo de 2025 y la mediana del salario formal por área (febrero–junio de 2025), y diferencia
       del efecto sobre el empleo asalariado total entre Bogotá y el resto, con su posición entre los 12 falsos 2026.
       Además (§ 6.5 del artículo): los resultados de 13 en Bogotá y en las otras 22 ciudades por separado, y cómo se
       diferencian en 2025 (población, formalidad, salario medio, mordida del mínimo).
RR-05: especificación principal sin los asalariados de comercio (CIIU 45–47) y alojamiento y comida (55–56), las ramas
       con más trabajo nocturno y dominical, que la reforma laboral de 2025 encareció.

Uso: python tramos/scripts/15_revision_robustez.py
Salidas: output/m2_rev_kaitz_area.csv, m2_rev_bogota.csv (diferencias), m2_rev_bogota_resumen.csv (resultados de cada
parte), m2_rev_bogota_descriptivos.csv (2025), m2_rev_sin_comercio.csv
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


def mediana(x):
    o = np.argsort(x["salario"].to_numpy())
    s, w = x["salario"].to_numpy()[o], x["fex"].to_numpy()[o]
    return float(s[np.searchsorted(np.cumsum(w), w.sum() / 2)])


def describir(d: pd.DataFrame, nombre: str, inflacion: float) -> dict:
    """Rasgos de febrero–junio: población, formalidad, salarios y mordida del mínimo (d es un año, 2025)."""
    d = d[m10.b(d["mes"].isin(m11.MESES))]
    w = d["fex"].to_numpy()
    ocu, formal = m10.b(d["estado"].isin(["formal", "informal"])), m10.b(d["estado"].eq("formal"))
    asal, asal_f = m10.b(d["asalariado"]), m10.b(d["asal_formal"])
    con = asal & d["salario"].notna().to_numpy()
    s = d["salario"].to_numpy()
    media = lambda m: np.average(s[m], weights=w[m])
    return {"zona": nombre, "poblacion_15_mas_millones": w.sum() / d["mes"].nunique() / 1e6,
            "ocupados_millones": w[ocu].sum() / d["mes"].nunique() / 1e6,
            "formalidad_ocupados": w[formal].sum() / w[ocu].sum(), "formalidad_asalariados": w[asal_f].sum() / w[asal].sum(),
            "salario_medio": media(con), "salario_medio_formal": media(con & asal_f), "salario_medio_informal": media(con & ~asal_f),
            "salario_medio_minimos": media(con) / m10.SMLV[2025],
            "razon_minimo_mediana_formal": m10.SMLV[2025] / mediana(d[con & asal_f]),
            "bajo_minimo_2025": w[con & (s < m10.SMLV[2025])].sum() / w[con].sum(),
            "bajo_minimo_2026": w[con & (s * inflacion < m10.SMLV[2026])].sum() / w[con].sum()}


def efecto_por_evento(res: pd.DataFrame, grupo="todos") -> pd.Series:
    x = res[(res["grupo"] == grupo) & (res["wbar"] == WBAR)].set_index("evento")
    return x["total"] / x["bajo_minimo_antes"]


def main():
    p = m11.ipc()
    precios = {a: p.loc[(a, slice(1, 5))].mean() for a in m11.ANIOS}
    base = {a: m10.cargar(a) for a in m11.ANIOS}

    # RR-04a: razón mínimo / mediana del salario formal por área, 2025
    d = base[2025]
    d = d[m10.b(d["asal_formal"]) & d["salario"].notna().to_numpy() & m10.b(d["mes"].isin(m11.MESES))]
    k = pd.DataFrame([{"area": a, "razon_minimo_mediana": m10.SMLV[2025] / mediana(g), "asalariados_formales": g["fex"].sum()}
                      for a, g in d.groupby("area")]).sort_values("razon_minimo_mediana")
    k.to_csv(SALIDA / "m2_rev_kaitz_area.csv", index=False)

    # RR-04b: diferencia Bogotá − resto en el efecto sobre el empleo, con falsos 2026
    filas = []
    sub = {"bogota": {a: v[v["area"] == 11].reset_index(drop=True) for a, v in base.items()},
           "resto": {a: v[v["area"] != 11].reset_index(drop=True) for a, v in base.items()}}
    efectos, resumen = {}, []
    for nombre, dd in sub.items():
        res, _ = m13.estimar(m13.con_composicion_fija(dd), precios)
        resumen += m13.resumir(res, NOR, WBAR, "2026_cf", nombre)
        for g in m13.GRUPOS:
            efectos[(nombre, g)] = efecto_por_evento(res, g)
    pd.DataFrame(resumen).to_csv(SALIDA / "m2_rev_bogota_resumen.csv", index=False)
    desc = pd.DataFrame([describir(dd[2025], nombre, precios[2026] / precios[2025]) for nombre, dd in sub.items()])
    desc.to_csv(SALIDA / "m2_rev_bogota_descriptivos.csv", index=False)
    for g in m13.GRUPOS:
        dif = efectos[("bogota", g)] - efectos[("resto", g)]
        nor = dif[[str(n) for n in NOR]]
        v = dif["2026_cf"]
        filas.append({"grupo": g, "bogota": efectos[("bogota", g)]["2026_cf"], "resto": efectos[("resto", g)]["2026_cf"],
                      "diferencia": v, "min_normales": nor.min(), "max_normales": nor.max(),
                      "p_rango": (1 + (nor.abs() >= abs(v)).sum()) / (1 + len(nor))})
    pd.DataFrame(filas).to_csv(SALIDA / "m2_rev_bogota.csv", index=False)

    # RR-05: sin comercio ni alojamiento y comida
    def sin_ramas(v):
        v = v.copy()
        fuera = m10.b(v["RAMA2D_R4"].isin([45, 46, 47, 55, 56]))
        v["asalariado"], v["asal_formal"] = m10.b(v["asalariado"]) & ~fuera, m10.b(v["asal_formal"]) & ~fuera
        return v
    datos = m13.con_composicion_fija({a: sin_ramas(v) for a, v in base.items()})
    res, _ = m13.estimar(datos, precios)
    pd.DataFrame(m13.resumir(res, NOR, WBAR, "2026_cf", "sin comercio ni alojamiento")).to_csv(SALIDA / "m2_rev_sin_comercio.csv", index=False)

    pd.set_option("display.width", 220)
    print(k.round(3).to_string(index=False))
    print(pd.DataFrame(filas).round(3).to_string(index=False))
    print(desc.set_index("zona").T.round(3).to_string())
    print(pd.DataFrame(resumen)[["variante", "grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo",
                                 "empleo_pct_alto", "p_empleo", "total_asalariados_pp"]].round(3).to_string(index=False))
    print(pd.read_csv(SALIDA / "m2_rev_sin_comercio.csv")[["grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo",
                                                          "empleo_pct_alto", "p_empleo", "ventana_pct", "elasticidad"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()

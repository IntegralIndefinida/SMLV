"""Etapa 4 del pipeline de ARS: análisis pedidos por la revisión (RR-04 a RR-06), con las funciones de 02.

RR-04: razón entre el mínimo de 2025 y la mediana del salario formal por área (febrero–septiembre de 2025), y diferencia
       del efecto sobre el empleo asalariado total entre Bogotá y el resto, con su posición entre los 12 falsos 2026.
       Además (§ 6.5 del artículo): los resultados de 02 en Bogotá y en las otras 22 ciudades por separado, y cómo se
       diferencian en 2025 (población, formalidad, salario medio, mordida del mínimo).
RR-05: especificación principal sin los asalariados de comercio (CIIU 45–47) y alojamiento y comida (55–56), las ramas
       con más trabajo nocturno y dominical, que la reforma laboral de 2025 encareció.
RR-06: la especificación principal reponderando 2026 solo por área × sexo × edad: lleva la estructura de 2026 a la de
       febrero–septiembre de 2025 dentro de cada mes, sin tocar la educación. La composición fija de 02 hace lo contrario:
       conserva área × sexo × edad y fija la educación dentro de cada celda.

Uso: python scripts/04_revision_robustez.py
Salidas: output/m2_rev_kaitz_area.csv, m2_rev_bogota.csv (diferencias), m2_rev_bogota_resumen.csv (resultados de cada
parte), m2_rev_bogota_descriptivos.csv (2025), m2_rev_sin_comercio.csv,
m2_rev2_reponderar_ase.csv (solo área × sexo × edad; la principal y la sin reponderar están en m2_tramos_final.csv),
m2_rev3_reponderar_estrato.csv (RF-04: educación en 3 niveles, con y sin estrato)
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
from funciones import celda, reponderar   # las celdas de funciones.reponderar

ruta = Path(__file__).resolve().parent / "02_tramos_final.py"
spec = importlib.util.spec_from_file_location("m02", ruta)
m02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m02)
WBAR, NOR = m02.WBAR, m02.NORMALES


def mediana(x: pd.DataFrame) -> float:
    return m02.cuantil(x["salario"].to_numpy(), x["fex"].to_numpy(), 0.5)


def describir(d: pd.DataFrame, nombre: str, inflacion: float) -> dict:
    """Rasgos de febrero–septiembre: población, formalidad, salarios y mordida del mínimo (d es un año, 2025)."""
    d = d[m02.b(d["mes"].isin(m02.MESES))]
    w = d["fex"].to_numpy()
    ocu, formal = m02.b(d["estado"].isin(["formal", "informal"])), m02.b(d["estado"].eq("formal"))
    asal, asal_f = m02.b(d["asalariado"]), m02.b(d["asal_formal"])
    con = asal & d["salario"].notna().to_numpy()
    s = d["salario"].to_numpy()
    media = lambda m: np.average(s[m], weights=w[m])
    return {"zona": nombre, "poblacion_15_mas_millones": w.sum() / d["mes"].nunique() / 1e6,
            "ocupados_millones": w[ocu].sum() / d["mes"].nunique() / 1e6,
            "formalidad_ocupados": w[formal].sum() / w[ocu].sum(), "formalidad_asalariados": w[asal_f].sum() / w[asal].sum(),
            "salario_medio": media(con), "salario_medio_formal": media(con & asal_f), "salario_medio_informal": media(con & ~asal_f),
            "salario_medio_minimos": media(con) / m02.SMLV[2025],
            "razon_minimo_mediana_formal": m02.SMLV[2025] / mediana(d[con & asal_f]),
            "bajo_minimo_2025": w[con & (s < m02.SMLV[2025])].sum() / w[con].sum(),
            "bajo_minimo_2026": w[con & (s * inflacion < m02.SMLV[2026])].sum() / w[con].sum()}


def solo_area_sexo_edad(d25: pd.DataFrame, d26: pd.DataFrame) -> pd.DataFrame:
    """2026 con la participación de cada área × sexo × edad de 2025 y el total mensual de 2026."""
    ref = d25[d25["mes"].isin(m02.MESES)]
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
    precios = m02.ipc_ene_ago(m02.ANIOS)
    base = {a: m02.cargar(a) for a in m02.ANIOS}

    # RR-04a: razón mínimo / mediana del salario formal por área, 2025
    d = base[2025]
    d = d[m02.b(d["asal_formal"]) & d["salario"].notna().to_numpy() & m02.b(d["mes"].isin(m02.MESES))]
    k = pd.DataFrame([{"area": a, "razon_minimo_mediana": m02.SMLV[2025] / mediana(g), "asalariados_formales": g["fex"].sum()}
                      for a, g in d.groupby("area")]).sort_values("razon_minimo_mediana")
    k.to_csv(SALIDA / "m2_rev_kaitz_area.csv", index=False)

    # RR-04b: diferencia Bogotá − resto en el efecto sobre el empleo, con falsos 2026
    filas = []
    sub = {"bogota": {a: v[v["area"] == 11].reset_index(drop=True) for a, v in base.items()},
           "resto": {a: v[v["area"] != 11].reset_index(drop=True) for a, v in base.items()}}
    efectos, resumen = {}, []
    for nombre, dd in sub.items():
        res, _ = m02.estimar(m02.con_composicion_fija(dd), precios)
        resumen += m02.resumir(res, NOR, WBAR, "2026_cf", nombre)
        for g in m02.GRUPOS:
            efectos[(nombre, g)] = m02.efectos(res, g)["empleo"]
    pd.DataFrame(resumen).to_csv(SALIDA / "m2_rev_bogota_resumen.csv", index=False)
    desc = pd.DataFrame([describir(dd[2025], nombre, precios[2026] / precios[2025]) for nombre, dd in sub.items()])
    desc.to_csv(SALIDA / "m2_rev_bogota_descriptivos.csv", index=False)
    for g in m02.GRUPOS:
        filas.append({"grupo": g, "bogota": efectos[("bogota", g)]["2026_cf"], "resto": efectos[("resto", g)]["2026_cf"],
                      **m02.frente_a_placebos(efectos[("bogota", g)] - efectos[("resto", g)])})
    pd.DataFrame(filas).to_csv(SALIDA / "m2_rev_bogota.csv", index=False)

    # RR-05: sin comercio ni alojamiento y comida
    def sin_ramas(v):
        v = v.copy()
        fuera = m02.b(v["RAMA2D_R4"].isin([45, 46, 47, 55, 56]))
        v["asalariado"], v["asal_formal"] = m02.b(v["asalariado"]) & ~fuera, m02.b(v["asal_formal"]) & ~fuera
        return v
    datos = m02.con_composicion_fija({a: sin_ramas(v) for a, v in base.items()})
    res, _ = m02.estimar(datos, precios)
    pd.DataFrame(m02.resumir(res, NOR, WBAR, "2026_cf", "sin comercio ni alojamiento")).to_csv(SALIDA / "m2_rev_sin_comercio.csv", index=False)

    # RR-06: solo área × sexo × edad. El total de cada mes se conserva: la reponderación solo mueve peso entre celdas.
    ase = solo_area_sexo_edad(base[2025], base[2026])
    assert np.allclose(ase.groupby("mes")["fex"].sum(), base[2026].groupby("mes")["fex"].sum())
    # estimar() tiene fijo el evento "2026_cf": la versión nueva entra en ese lugar
    res_ase, _ = m02.estimar({**base, "2026_cf": ase}, precios)
    rr06 = pd.DataFrame(m02.resumir(res_ase, NOR, WBAR, "2026_cf", "solo área × sexo × edad"))
    rr06.to_csv(SALIDA / "m2_rev2_reponderar_ase.csv", index=False)

    # RF-04 (revisión de diciembre): la prueba de balance (09) muestra más estratos 4–6 en 2026 aun con la composición
    # fija. Se repondera 2026 por educación en 3 niveles × estrato (1–2, 3, 4–6, sin estrato) dentro de área × sexo ×
    # edad; la versión solo con la educación en 3 niveles separa el efecto del estrato del de agrupar la educación.
    ext = pd.concat([m02.cargar(a, extra=("P4030S1A1",)) for a in (2025, 2026)], ignore_index=True)
    e = ext["P4030S1A1"]
    estrato = pd.Series(np.select([e.isin([1, 2]), e.eq(3), e.isin([4, 5, 6])], ["1-2", "3", "4-6"], "sin"), index=ext.index)
    filas_e = []
    for nombre, nivel in (("educación en 3 niveles", ext["educ"].astype(str)),
                         ("educación en 3 niveles × estrato", ext["educ"].astype(str) + "|" + estrato)):
        rep = reponderar(ext, nivel=nivel)
        v26 = rep[rep["anio"] == 2026].reset_index(drop=True)
        assert np.allclose(v26.groupby("mes")["fex"].sum(), base[2026].groupby("mes")["fex"].sum())
        res_e, _ = m02.estimar({**base, "2026_cf": v26}, precios)
        filas_e += m02.resumir(res_e, NOR, WBAR, "2026_cf", nombre)
    rr_e = pd.DataFrame(filas_e)
    rr_e.to_csv(SALIDA / "m2_rev3_reponderar_estrato.csv", index=False)

    pd.set_option("display.width", 220)
    print(k.round(3).to_string(index=False))
    print(pd.DataFrame(filas).round(3).to_string(index=False))
    print(desc.set_index("zona").T.round(3).to_string())
    print(pd.DataFrame(resumen)[["variante", "grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo",
                                 "empleo_pct_alto", "p_empleo", "total_asalariados_pp"]].round(3).to_string(index=False))
    print(pd.read_csv(SALIDA / "m2_rev_sin_comercio.csv")[["grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo",
                                                          "empleo_pct_alto", "p_empleo", "ventana_pct", "elasticidad"]].round(3).to_string(index=False))
    print(rr06[["variante", "grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto",
                "p_empleo", "ventana_pct", "elasticidad"]].round(4).to_string(index=False))
    print(rr_e[["variante", "grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto",
                "p_empleo", "ventana_pct", "elasticidad"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()

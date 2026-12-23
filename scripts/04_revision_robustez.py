"""Etapa 4 del pipeline de ARS: análisis pedidos por la revisión (RR-04 a RR-06), con las funciones de 02.

RR-04: razón entre el mínimo de 2025 y la mediana del salario formal por área (febrero–septiembre de 2025), y diferencia
       del efecto sobre el empleo asalariado total entre Bogotá y el resto, con su posición entre los 12 falsos 2026.
       Además (§ 6.5 del artículo): los resultados de 02 en Bogotá y en las otras 22 ciudades por separado, y cómo se
       diferencian en 2025 (población, formalidad, salario medio, mordida del mínimo).
RR-05: especificación principal sin los asalariados de comercio (CIIU 45–47) y alojamiento y comida (55–56), las ramas
       con más trabajo nocturno y dominical, que la reforma laboral de 2025 encareció.
RR-06: la especificación principal reponderando 2026 solo por área × sexo × edad: lleva la estructura de 2026 a la de
       enero–septiembre de 2025 dentro de cada mes, sin tocar la educación. La composición fija de 02 hace lo contrario:
       conserva área × sexo × edad y fija la educación dentro de cada celda.
DS-12: la especificación principal por edad, educación, tamaño de la empresa y mordida del mínimo en la ciudad.

Uso: python scripts/04_revision_robustez.py
Salidas: output/m2_rev_kaitz_area.csv, m2_rev_bogota.csv (diferencias), m2_rev_bogota_resumen.csv (resultados de cada
parte), m2_rev_bogota_descriptivos.csv (2025), m2_rev_sin_comercio.csv,
m2_rev2_reponderar_ase.csv (solo área × sexo × edad; la principal y la sin reponderar están en m2_tramos_final.csv),
m2_rev3_reponderar_estrato.csv (RF-04: educación en 3 niveles, con y sin estrato),
m2_rev4_robustez.csv (RF-12 y AN4-01: reponderación simétrica, también sin Bogotá; RF-13: sin agosto y salarios
faltantes repartidos por celdas; RF-11: contrafactual con el ciclo, con el PIB de
`data/anex-ProduccionConstantes-IIItrim2026.xlsx`; lee la salida de 02),
m2_pib.csv (crecimiento del PIB de enero–septiembre por año, § 5.3), m2_grupos.csv (DS-12), m2_informales_tamano.csv (AN4-05: el aumento de los informales sin Bogotá, por tamaño y educación)
"""
import importlib

import numpy as np
import pandas as pd

from funciones import INSUMOS, SALIDA, celda, reponderar   # las celdas de funciones.reponderar

m02 = importlib.import_module("02_tramos_final")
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


def pib_ene_sep() -> pd.Series:
    """Crecimiento del PIB de enero–septiembre frente al mismo periodo del año anterior, por año (DANE, PIB trimestral,
    series encadenadas de volumen, datos originales; anexo del tercer trimestre de 2026, cuadro 1)."""
    d = pd.read_excel(INSUMOS / "anex-ProduccionConstantes-IIItrim2026.xlsx", "Cuadro 1", header=None)
    anio = pd.to_numeric(d.iloc[11, 3:].astype(str).str.extract(r"(\d{4})")[0], errors="coerce").ffill().astype(int)
    tri = d.iloc[12, 3:].astype(str).str.strip()
    fila = d.index[d[2].astype(str).str.strip().eq("Producto Interno Bruto")][0]
    pib = pd.Series(d.iloc[fila, 3:].astype(float).to_numpy(), index=[anio.to_numpy(), tri.to_numpy()])
    pib = pib[pib.index.get_level_values(1).isin(["I", "II", "III"])]
    assert (pib.groupby(level=0).size().loc[2010:2026] == 3).all(), "faltan trimestres del PIB"
    q = pib.groupby(level=0).sum()
    return q / q.shift() - 1


def solo_area_sexo_edad(d25: pd.DataFrame, d26: pd.DataFrame) -> pd.DataFrame:
    """2026 con la participación de cada área × sexo × edad de 2025 y el total mensual de 2026. 2025 en enero–septiembre
    (MESES_2026), la misma ventana con la que `reponderar` fija la composición de la especificación principal."""
    ref = d25[d25["mes"].isin(m02.MESES_2026)]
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


def a_la_anterior(base: dict, detallada: bool) -> dict:
    """Cada año t, los normales y 2026, con la composición educativa de t − 1: así el contrafactual también pierde la
    subida normal de la educación. En 3 niveles (`educ`), porque P3042 empieza en 2022; con `detallada`, P3042 desde 2023,
    la clasificación más fina de cada año."""
    ene_sep = lambda d: d[d["mes"].isin(m02.MESES_2026)]
    post = {}
    for t in [*NOR, 2026]:
        par = pd.concat([base[t - 1], base[t]], ignore_index=True)
        rep = reponderar(par, nivel=None if detallada and t >= 2023 else par["educ"].astype(str), anio=t)
        post[t] = rep[rep["anio"] == t].reset_index(drop=True)
        assert np.allclose(post[t].groupby("mes")["fex"].sum(), base[t].groupby("mes")["fex"].sum())
        assert abs(m02.superior(ene_sep(post[t])) - m02.superior(ene_sep(base[t - 1]))) < 0.005, \
            f"{t} no quedó con la educación de {t - 1}"
    return {**post, "2026_cf": post[2026]}


def por_celdas(d: pd.DataFrame) -> pd.DataFrame:
    """Los asalariados sin salario reportado pasan su peso a los que sí lo reportan en su celda (área × sexo × edad ×
    educación × formalidad × mes), en lugar de repartirse en proporción dentro de cada grupo como en 02."""
    d = d.copy()
    asal = m02.b(d["asalariado"])
    con = asal & d["salario"].notna().to_numpy()
    c = celda(d) + "|" + d["educ"].astype(str) + "|" + d["asal_formal"].astype(str) + "|" + d["mes"].astype(str)
    tot = d["fex"].where(asal, 0.0).groupby(c).transform("sum")
    resp = d["fex"].where(con, 0.0).groupby(c).transform("sum")
    hay = (resp > 0).to_numpy()   # en una celda sin nadie que reporte, 02 los sigue repartiendo en proporción
    d["fex"] = np.where(con & hay, d["fex"] * tot / resp.where(resp > 0), np.where(asal & ~con & hay, 0.0, d["fex"]))
    return d


def con_recta(c: pd.Series, pib: pd.Series, grado: int) -> pd.Series:
    """Efecto por evento con otro contrafactual: en lugar del cambio medio de los años normales, una recta del cambio c
    sobre el crecimiento del PIB, ajustada con los años normales (para cada falso 2026, con los otros once). Con grado 0
    la recta es la media y reproduce la especificación principal."""
    nor = [str(n) for n in NOR]
    x = lambda ev: pib[2026 if ev == "2026_cf" else int(ev)]

    def resid(ev):
        otros = [n for n in nor if n != ev]
        return c[ev] - np.polyval(np.polyfit([x(n) for n in otros], c[otros], grado), x(ev))
    return pd.Series({ev: resid(ev) for ev in [*nor, "2026_cf"]})


def main():
    precios = m02.ipc_ene_ago(m02.ANIOS)
    # el estrato (P4030S1A1) solo lo usa RF-04, en 2025 y 2026; el tamaño de la empresa (P6870 hasta 2021, P3069 desde
    # 2022; en las dos, de 1 a 4 es hasta 10 trabajadores), DS-12
    base = {a: m02.cargar(a, extra=("P3069" if a >= 2022 else "P6870", *(("P4030S1A1",) if a >= 2025 else ())))
            for a in m02.ANIOS}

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
    datos = m02.con_composicion_fija({a: m02.sin_comercio(v) for a, v in base.items()})
    res, _ = m02.estimar(datos, precios)
    pd.DataFrame(m02.resumir(res, NOR, WBAR, "2026_cf", "sin comercio ni alojamiento")).to_csv(SALIDA / "m2_rev_sin_comercio.csv", index=False)

    # DS-12: por edad, educación, tamaño de la empresa y mordida de la ciudad. Los cortes se fijaron antes de correrlo. La
    # edad, la educación y la ciudad dividen a la población; el tamaño de la empresa, solo a los asalariados. La
    # composición se fija en toda la población y después se separa cada grupo, uno a la vez: los ocho juntos son 5 GB
    fijo = m02.con_composicion_fija(base)
    baja = set(k.loc[k["razon_minimo_mediana"] < 0.85, "area"]) - {11}
    pequena = lambda v: m02.b(v["P3069" if "P3069" in v else "P6870"].between(1, 4))
    de = lambda f: lambda: {a: v[f(v)].reset_index(drop=True) for a, v in fijo.items()}
    asal_de = lambda f: lambda: {a: m02.solo(v, f(v)) for a, v in fijo.items()}
    grupos = {
        "15 a 24 años": de(lambda v: v["edad"] <= 24), "25 años o más": de(lambda v: v["edad"] >= 25),
        "secundaria o menos": de(lambda v: ~m02.b(v["educ"].eq("superior"))), "educación superior": de(lambda v: m02.b(v["educ"].eq("superior"))),
        "hasta 10 trabajadores": asal_de(pequena), "más de 10 trabajadores": asal_de(lambda v: ~pequena(v)),
        "mordida baja sin Bogotá": de(lambda v: m02.b(v["area"].isin(baja))),
        "mordida alta": de(lambda v: ~m02.b(v["area"].isin(baja | {11})))}
    filas_g = []
    for nombre, arma in grupos.items():
        res, _ = m02.estimar(arma(), precios)
        filas_g += m02.resumir(res, NOR, WBAR, "2026_cf", nombre)
    # autoverificación: los dos tamaños de empresa suman el efecto de la especificación principal
    pp = lambda *n: sum(x["total_asalariados_pp"] for x in filas_g if x["variante"] in n and x["grupo"] == "todos")
    ref = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante == 'principal' and grupo == 'todos'")["total_asalariados_pp"].iloc[0]
    assert np.isclose(pp("hasta 10 trabajadores", "más de 10 trabajadores"), ref, atol=1e-6), "los tamaños de empresa no suman el total"
    pd.DataFrame(filas_g).to_csv(SALIDA / "m2_grupos.csv", index=False)

    # AN4-05: el aumento de los informales sin Bogotá, por tamaño de la empresa y educación (como Işık et al., 2020, para
    # Turquía), en fracción de los informales de esas ciudades que estaban bajo el nuevo mínimo, con y sin la educación fija
    fuera = {a: v[v["area"] != 11] for a, v in fijo.items()}
    es_sup = lambda v: m02.b(v["educ"].eq("superior"))
    ref = next(x for x in resumen if x["variante"] == "resto" and x["grupo"] == "informal")   # la tabla 6
    d = fuera[2025][fuera[2025]["mes"].isin(m02.MESES)]
    inf_25 = m02.b(d["asalariado"]) & m02.b(d["estado"].eq("informal"))
    filas_t = []
    for tam, chica in (("hasta 10 trabajadores", True), ("más de 10 trabajadores", False)):
        for niv, sup in (("secundaria o menos", False), ("superior", True)):
            m = lambda v: (pequena(v) == chica) & (es_sup(v) == sup)
            res, _ = m02.estimar({a: m02.solo(v, m(v)) for a, v in fuera.items()}, precios)
            t = res.query("grupo == 'informal' and wbar == @WBAR").set_index("evento")["total"] / ref["b1"]
            mayor_normal = t[[str(n) for n in NOR]].abs().max()
            filas_t += [{"tamano": tam, "educacion": niv, "composicion_2026": comp, "efecto_pct": t[ev], "razon": abs(t[ev]) / mayor_normal,
                         "informales_2025": np.average(m(d)[inf_25], weights=d.loc[inf_25, "fex"])}
                        for ev, comp in (("2026_cf", "fija en 2025"), ("2026", "sin fijar"))]
    tam = pd.DataFrame(filas_t)
    assert np.isclose(tam.query("composicion_2026 == 'fija en 2025'")["efecto_pct"].sum(), ref["empleo_pct"]), "las partes no suman la tabla 6"
    tam.to_csv(SALIDA / "m2_informales_tamano.csv", index=False)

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
    ext = pd.concat([base[2025], base[2026]], ignore_index=True)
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

    del sub, dd, datos, fuera, ext, rep, v26   # copias que ya no se usan
    # RF-12 y AN4-01: reponderación simétrica, en 3 niveles y con la clasificación más fina de cada año. Las áreas son
    # celdas de la reponderación, así que Bogotá se puede quitar después
    resto = lambda x: {a: v[v["area"] != 11] for a, v in x.items()}
    filas_4 = []
    for nombre, detallada in (("educación en 3 niveles", False), ("educación detallada desde 2023", True)):
        post = a_la_anterior(base, detallada)
        for donde, quita in (("", dict), (", sin Bogotá", resto)):
            pre = quita(base)
            res_s, _ = m02.estimar({**pre, "2026_cf": quita(post)["2026_cf"]}, precios, post={**pre, **quita(post)})
            filas_4 += m02.resumir(res_s, NOR, WBAR, "2026_cf", f"reponderación simétrica ({nombre}){donde}")

    # RF-13a: sin agosto en ningún año (en 2026 el DANE ajustó los factores de agosto por el sismo). El deflactor sigue
    # siendo el IPC de enero–agosto aunque falten los salarios de julio: cambia en centésimas
    sin_ago = {a: v[v["mes"] != 8].reset_index(drop=True) for a, v in base.items()}
    res_a, _ = m02.estimar(m02.con_composicion_fija(sin_ago), precios)
    filas_4 += m02.resumir(res_a, NOR, WBAR, "2026_cf", "sin agosto")

    # RF-13b: salarios faltantes repartidos por celdas
    rc = {a: por_celdas(v) for a, v in base.items()}
    assert all(np.allclose(rc[a].groupby("mes")["fex"].sum(), base[a].groupby("mes")["fex"].sum()) for a in rc)
    res_c, _ = m02.estimar(m02.con_composicion_fija(rc), precios)
    filas_4 += m02.resumir(res_c, NOR, WBAR, "2026_cf", "sin salario repartido por celdas")
    resto_sin = {a: m02.tramos(v, 1.0, 1.0).attrs["sin_salario"] for a, v in rc.items()}

    # RF-11: contrafactual con el ciclo
    pib = pib_ene_sep()
    pib.loc[[*NOR, 2026]].rename_axis("anio").rename("crecimiento").to_csv(SALIDA / "m2_pib.csv")   # § 5.3
    perfil = pd.read_csv(SALIDA / "m2_tramos_final_perfil.csv").astype({"evento": str})
    t1 = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante == 'principal'").set_index("grupo")
    nor = [str(n) for n in NOR]
    for g in m02.GRUPOS:
        c = perfil[perfil["grupo"] == g].groupby("evento")["cambio_bruto"].sum()
        b1 = t1.loc[g, "b1"]   # b₋₁ de la especificación principal
        assert np.isclose(con_recta(c, pib, 0)["2026_cf"] / b1, t1.loc[g, "empleo_pct"])
        e = con_recta(c, pib, 1)
        lo, hi = m02.banda(e[nor], e["2026_cf"])
        filas_4.append({"variante": "contrafactual con el ciclo (PIB de enero–septiembre)", "grupo": g, "wbar": WBAR,
                        "normales": len(nor), "empleo_pct": e["2026_cf"] / b1, "empleo_pct_bajo": lo / b1,
                        "empleo_pct_alto": hi / b1, "p_empleo": m02.p_rango(e[nor], e["2026_cf"]),
                        "total_asalariados_pp": e["2026_cf"]})
    rr4 = pd.DataFrame(filas_4)
    rr4.to_csv(SALIDA / "m2_rev4_robustez.csv", index=False)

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
    print(rr4[["variante", "grupo", "efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto",
               "p_empleo", "ventana_pct", "elasticidad"]].round(4).to_string(index=False))
    print(tam.round(3).to_string(index=False))
    print("sin salario después del reparto por celdas:", {a: round(s, 4) for a, s in resto_sin.items()})
    print("PIB, enero–septiembre (%):", (pib.loc[[*NOR, 2026]] * 100).round(2).to_dict())


if __name__ == "__main__":
    main()

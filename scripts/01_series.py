"""M2.6: series 2010–2026 de los indicadores del mercado laboral, con formalidad por protección social.

Formal = ocupado que cotiza a pensión o ya es pensionado (P6920 = 1 o 3); informal = el resto de los ocupados.
Es la definición de protección social (Gasparini y Tornarolli, 2009) y la única comparable entre marcos: la
oficial del DANE usa preguntas que solo existen desde 2022. Salen de aquí la figura 2, las tablas 2 y 3, § 2.4 y el apéndice del artículo.

§ 4.3: fracción ponderada de la población de 15 años o más con educación superior (educación armonizada de
dane-data), febrero–septiembre de cada año. El cambio de 2026 se compara con los cambios anuales de los años normales; para
2025 y 2026, también por grupo de edad (los de funciones.reponderar) y por área.

Datos: empalme de 2010–2019, GEIH original de 2021 (marco 2005) y marco 2018 desde 2022; 23 áreas, 15 años o más.
Asalariados: P6430 1, 2, 3 y jornaleros (8 hasta 2021, 7 desde 2022). 2021 solo entra en la figura 2; 2010, solo como año
base. 2020 no entra: de marzo a noviembre no se pueden separar las 23 ciudades.

Uso: python scripts/01_series.py
Salidas: output/m2_series_niveles.csv, m2_series_cambios.csv, m2_series_jerarquia.csv (por año),
m2_series_jerarquia_resumen.csv (las filas de las tablas 2 y A2), m2_salto_educativo.csv
"""
import numpy as np
import pandas as pd

from funciones import MESES, NORMALES, SALIDA, SMLV, TOL, b, cargar, ipc_ene_ago, reponderar

ANIOS = [*range(2010, 2020), *range(2021, 2027)]
EDADES = ([14, 24, 34, 44, 54, 200], ["15–24", "25–34", "35–44", "45–54", "55 o más"])
# Ventana febrero–septiembre (MESES), la de todo el artículo: P6500 es el salario del mes anterior. Tiempo completo es 40
# horas o más a la semana
ESTADOS = ["formal", "informal", "desempleo", "inactividad"]
BANDAS = ["bajo_ant", "entre", "en_min", "sobre"]


def indicadores(d: pd.DataFrame) -> dict:
    """{nombre: (universo, valor)}, alineados con las filas de d. Valor 0/1, salvo las horas."""
    w, horas = d["salario"], d["P6800"]
    m, m0 = d["anio"].map(SMLV), (d["anio"] - 1).map(SMLV)
    asal = b(d["asalariado"]) & b(w.notna())
    af = b(d["asal_formal"]) & b(w.notna())
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind = {}

    # Incumplimiento y concentración en el mínimo: asalariados de tiempo completo (la ventana la pone `niveles`)
    tc = b(horas.ge(40))
    bandas = {"bajo_ant": b(w < (1 - TOL) * m0), "entre": b(w >= (1 - TOL) * m0) & b(w < (1 - TOL) * m),
              "en_min": b(w >= (1 - TOL) * m) & b(w < (1 + TOL) * m), "sobre": b(w >= (1 + TOL) * m)}
    for g, u in (("asalariados", asal & tc), ("formal", af & tc), ("informal", asal & b(d["estado"].eq("informal")) & tc)):
        ind[f"bajo_min_{g}"] = (u, bandas["bajo_ant"] | bandas["entre"])
        for k in BANDAS:
            ind[f"{k}_{g}"] = (u, bandas[k])

    # Independientes que cotizan a pensión (sin los ya pensionados)
    indep = ocupado & b(d["P6430"].isin([4, 5])) & b(d["P6920"].isin([1, 2]))
    ind["cotiza_indep"] = (indep, b(d["P6920"].eq(1)))

    # Asalariados formales: horas y contrataciones del año
    ind["horas_formal"] = (af & b(horas.notna()), horas.fillna(0).to_numpy(dtype=float))
    ind["contratado_en_el_anio"] = (af & b(d["P6426"].notna()), b(d["P6426"] < d["mes"]))

    # Estados laborales de toda la población en edad de trabajar
    todos = np.ones(len(d), dtype=bool)
    for e in ESTADOS:
        ind[e] = (todos, b(d["estado"].eq(e)))
    ind["ocupados_cotizan"] = (ocupado & b(d["P6920"].isin([1, 2])), b(d["P6920"].eq(1)))     # § 1: los que no cotizan
    return ind


def sumas(d: pd.DataFrame, ind: dict) -> pd.DataFrame:
    """Numerador y denominador ponderados de cada indicador por año × mes."""
    x = d[["anio", "mes"]].copy()
    f = d["fex"].to_numpy(dtype=float)
    for k, (u, v) in ind.items():
        x[f"d_{k}"] = f * u
        x[f"n_{k}"] = f * u * v
    return x.groupby(["anio", "mes"], as_index=False).sum()


def niveles(sm: pd.DataFrame, ind: dict, variante: str) -> pd.DataFrame:
    """Nivel de cada indicador por año, en la ventana febrero–septiembre (MESES)."""
    x = sm[sm["mes"].isin(MESES)].groupby("anio").sum(numeric_only=True)
    t = pd.DataFrame({k: x[f"n_{k}"] / x[f"d_{k}"].where(x[f"d_{k}"] > 0) for k in ind})
    return t.reset_index().melt("anio", var_name="indicador", value_name="valor").assign(variante=variante)


def _decil(x: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """x y w ordenados por x, y el decil ponderado (0–9) de cada observación, por el punto medio de su peso acumulado."""
    o = np.argsort(x)
    x, w = x[o], w[o]
    return x, w, np.minimum((np.cumsum(w) - 0.5 * w) / w.sum() * 10, 9.999).astype(int)


def medias_decil(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Media ponderada de x por decil de x."""
    x, w, d_ = _decil(x, w)
    return np.bincount(d_, weights=w * x, minlength=10) / np.bincount(d_, weights=w, minlength=10)


def limites_decil(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Mínimo y máximo de x en cada decil de x (los mismos deciles de medias_decil), como arreglo 10 × 2."""
    x, _, d_ = _decil(x, w)
    return np.array([[x[d_ == k].min(), x[d_ == k].max()] for k in range(10)])


def deciles(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Media del log del salario y salario mínimo y máximo por decil, asalariados formales, febrero–septiembre."""
    m = b(d["asal_formal"]) & b(d["salario"].notna()) & b(d["mes"].isin(MESES)) & b(d["fex"] > 0)
    s, w = d.loc[m, "salario"].to_numpy(), d.loc[m, "fex"].to_numpy()
    return medias_decil(np.log(s), w), limites_decil(s, w)


def fracciones(d: pd.DataFrame, a: int) -> pd.DataFrame:
    d = d[d["mes"].isin(MESES)]
    x = pd.DataFrame({"total": "todas", "edad": pd.cut(d["edad"], EDADES[0], labels=EDADES[1]).astype(str),
                      "area": d["area"].astype(str), "fex": d["fex"], "sup": d["fex"] * b(d["educ"].eq("superior"))})
    dims = ["total"] + (["edad", "area"] if a >= 2025 else [])
    t = pd.concat([x.groupby(k)[["fex", "sup"]].sum().rename_axis("categoria").reset_index().assign(dimension=k) for k in dims])
    return t.assign(anio=a, superior=t["sup"] / t["fex"]).rename(columns={"fex": "poblacion"}).drop(columns="sup")


def salto_educativo(filas: list[pd.DataFrame]):
    """§ 4.3: fracción con educación superior, total por año y, en 2025–2026, por edad y área."""
    out = pd.concat(filas, ignore_index=True)
    out = out[["dimension", "categoria", "anio", "poblacion", "superior"]]

    # Autoverificación: la media de las áreas, ponderada por población, reproduce el total
    for a in (2025, 2026):
        x = out[out["anio"] == a]
        areas = x[x["dimension"] == "area"]
        assert np.isclose(np.average(areas["superior"], weights=areas["poblacion"]),
                          x.loc[x["dimension"] == "total", "superior"].iloc[0]), f"las áreas no reproducen el total de {a}"
    out.to_csv(SALIDA / "m2_salto_educativo.csv", index=False)

    tot = out[out["dimension"] == "total"].set_index("anio")["superior"]
    cambio = tot.diff()                                   # 2023 frente a 2022, porque 2020 y 2021 no están
    # Como § 4.3: frente a los cambios del marco 2018 (2023–2025) y, aparte, los del empalme (2011–2019)
    salto = cambio[2026]
    marco18, empalme = cambio[[2023, 2024, 2025]].abs(), cambio[[*range(2011, 2020)]].abs()
    print((tot * 100).round(1).to_string())
    print(f"2025 → 2026: {tot[2025]:.3f} → {tot[2026]:.3f} ({salto * 100:+.1f} pp); {salto / marco18.max():.1f} veces el "
          f"mayor cambio de 2022–2025 ({marco18.max() * 100:.1f} pp, en {marco18.idxmax()}); en el empalme, el mayor de "
          f"2011–2019 fue {empalme.max() * 100:.1f} pp (en {empalme.idxmax()})")
    por = out[out["anio"].isin([2025, 2026]) & (out["dimension"] != "total")]
    dif = por.pivot_table(index=["dimension", "categoria"], columns="anio", values="superior").diff(axis=1)[2026]
    print((dif.loc["edad"] * 100).round(1).to_string())
    print(f"Áreas que suben: {(dif.loc['area'] > 0).sum()} de {len(dif.loc['area'])}")


def main():
    niv, dec, lim, guardados, salto = [], {}, {}, {}, []
    for a in ANIOS:
        d = cargar(a)
        ind = indicadores(d)
        sm = sumas(d, ind)
        niv.append(niveles(sm, ind, "original"))
        dec[(a, "original")], lim[(a, "original")] = deciles(d)
        if a >= 2025:
            guardados[a] = d
        if a != 2021:                                 # § 4.3 compara con los años normales
            salto.append(fracciones(d, a))
        v = d[d["mes"].isin(MESES)]       # § 4.1: registros y población de febrero–septiembre
        print(a, len(v), "personas-mes;", round(v["fex"].sum() / v["mes"].nunique() / 1e6, 2), "millones", flush=True)

    # 2026 con la composición educativa de 2025 (en 2026 salta la fracción con educación superior)
    rep = reponderar(pd.concat([guardados[2025], guardados[2026]], ignore_index=True))
    rep = rep[rep["anio"] == 2026].reset_index(drop=True)
    ind = indicadores(rep)
    niv.append(niveles(sumas(rep, ind), ind, "composicion_fija"))
    dec[(2026, "composicion_fija")], lim[(2026, "composicion_fija")] = deciles(rep)

    niv = pd.concat(niv, ignore_index=True)
    jer = pd.DataFrame([{"anio": a, "variante": v, "decil": k + 1, "media_log": x[k], "en_minimos": np.exp(x[k]) / SMLV[a],
                         "desde_en_minimos": lim[(a, v)][k, 0] / SMLV[a], "hasta_en_minimos": lim[(a, v)][k, 1] / SMLV[a],
                         "crecimiento": np.exp(x[k] - dec[(a - 1, "original")][k]) - 1 if (a - 1, "original") in dec else np.nan,
                         "alza": SMLV[a] / SMLV[a - 1] - 1} for (a, v), x in dec.items() for k in range(10)])
    # Real: deflactado por el IPC de enero a agosto, los meses de los salarios de febrero–septiembre (como en 02)
    precios = ipc_ene_ago(range(ANIOS[0] - 1, ANIOS[-1] + 1))
    inflacion = jer["anio"].map(lambda a: precios[a] / precios[a - 1])
    jer["crecimiento_real"] = (1 + jer["crecimiento"]) / inflacion - 1
    jer["alza_real"] = (1 + jer["alza"]) / inflacion - 1
    j = jer.assign(grupo=pd.cut(jer["decil"], [0, 4, 7, 8, 9, 10], labels=["1-4", "5-7", "8", "9", "10"]))

    # Tablas 2 y A2: promedios y rango de los 12 años normales, por grupo de deciles. En m2_series_jerarquia.csv 2021 y
    # 2022 no son años normales (2022 frente a 2021 cruza el cambio de marco)
    t2 = j.pivot_table(index=["variante", "anio"], columns="grupo", values="crecimiento_real", observed=True)
    t2["alza_real"] = jer.groupby(["variante", "anio"])["alza_real"].first()
    o2 = t2.loc["original"]
    resumen = pd.DataFrame({"2011–2019, promedio": o2.loc[2011:2019].mean(), "2023–2025, promedio": o2.loc[2023:2025].mean(),
                            "mínimo de los 12 años normales": o2.loc[NORMALES].min(),
                            "máximo de los 12 años normales": o2.loc[NORMALES].max(),
                            "2026": t2.loc[("composicion_fija", 2026)], "2026 sin reponderar": o2.loc[2026]}).T

    # Autoverificación: bandas y estados suman 1
    t = niv.pivot_table(index=["variante", "anio"], columns="indicador", values="valor")
    for g in ("asalariados", "formal", "informal"):
        assert np.allclose(t[[f"{k}_{g}" for k in BANDAS]].sum(axis=1), 1.0), f"las bandas de {g} no suman 1"
    assert np.allclose(t[ESTADOS].sum(axis=1), 1.0), "los estados no suman 1"

    # Vara del ruido: cambio de 2026 frente a los cambios anuales entre años comparables (mismo marco y sin
    # pandemia): 2011–2019 dentro del empalme y 2023–2025 dentro del marco 2018
    o = t.loc["original"]
    dif = o.diff().loc[NORMALES]
    c26 = t.loc[("composicion_fija", 2026)] - o.loc[2025]
    cam = pd.DataFrame({"nivel_2025": o.loc[2025], "cambio_2026": c26, "cambio_2026_original": o.loc[2026] - o.loc[2025],
                        "minimo": dif.min(), "maximo": dif.max()})
    cam["fuera_del_rango"] = (cam["cambio_2026"] < cam["minimo"]) | (cam["cambio_2026"] > cam["maximo"])
    cam.to_csv(SALIDA / "m2_series_cambios.csv")

    niv.to_csv(SALIDA / "m2_series_niveles.csv", index=False)
    jer.to_csv(SALIDA / "m2_series_jerarquia.csv", index=False)
    resumen.rename_axis("periodo").to_csv(SALIDA / "m2_series_jerarquia_resumen.csv")

    pd.set_option("display.width", 250, "display.max_rows", 400, "display.max_columns", 30)
    print((t.loc["original"].T * 100).round(1).to_string())
    print((t.loc["composicion_fija"].T * 100).round(1).to_string())
    for c, alza in (("crecimiento", "alza"), ("crecimiento_real", "alza_real")):
        print((j.pivot_table(index=["variante", "anio"], columns="grupo", values=c, observed=True) * 100).round(1)
              .join(jer.groupby(["variante", "anio"])[alza].first().mul(100).round(1)).to_string())
    print(cam.round(4).to_string())
    salto_educativo(salto)


if __name__ == "__main__":
    main()

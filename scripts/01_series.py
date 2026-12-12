"""M2.6: series 2010–2026 de los indicadores de funciones.py, con formalidad por protección social.

Formal = ocupado que cotiza a pensión o ya es pensionado (P6920 = 1 o 3); informal = el resto de los ocupados.
Es la definición de protección social (Gasparini y Tornarolli, 2009) y la única comparable entre marcos: la
oficial del DANE usa preguntas que solo existen desde 2022. Los indicadores, las ventanas y las bandas son los
de funciones.py. Salen de aquí la figura 2, las tablas 2 y 3, § 2.4 y el apéndice del artículo.

§ 4.3: fracción ponderada de la población de 15 años o más con educación superior (educación armonizada de
dane-data), febrero–septiembre de cada año. El cambio de 2026 se compara con los cambios anuales de los años normales; para
2025 y 2026, también por grupo de edad (los de funciones.reponderar) y por área.

Datos: empalme de 2010–2020, GEIH original de 2021 (marco 2005) y marco 2018 desde 2022; 23 áreas, 15 años o más.
Asalariados: P6430 1, 2, 3 y jornaleros (8 hasta 2021, 7 desde 2022). 2020 (sin marzo ni abril, que no traen P6920) y 2021
solo entran en la figura 2; 2010, solo como año base.

Uso: python scripts/01_series.py
Salidas: output/m2_series_niveles.csv, m2_series_cambios.csv, m2_series_jerarquia.csv (por año),
m2_series_jerarquia_resumen.csv (las filas de las tablas 2 y A2), m2_salto_educativo.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

import funciones
from funciones import NORMALES, SMLV, b, cargar, reponderar

SALIDA = Path(__file__).resolve().parents[1] / "output"

ANIOS = range(2010, 2027)
EDADES = ([14, 24, 34, 44, 54, 200], ["15–24", "25–34", "35–44", "45–54", "55 o más"])


def indicadores(d: pd.DataFrame) -> dict:
    ind = funciones.indicadores(d, SMLV)
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind["ocupados_cotizan"] = (ocupado & b(d["P6920"].isin([1, 2])), b(d["P6920"].eq(1)))     # § 1: los que no cotizan
    return ind


def deciles(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Media del log del salario y salario mínimo y máximo por decil, asalariados formales, febrero–septiembre."""
    m = b(d["asal_formal"]) & b(d["salario"].notna()) & b(d["mes"].isin(funciones.MESES)) & b(d["fex"] > 0)
    s, w = d.loc[m, "salario"].to_numpy(), d.loc[m, "fex"].to_numpy()
    return funciones.medias_decil(np.log(s), w), funciones.limites_decil(s, w)


def fracciones(d: pd.DataFrame, a: int) -> pd.DataFrame:
    d = d[d["mes"].isin(funciones.MESES)]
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
        sm = funciones.sumas(d, ind)
        niv.append(funciones.niveles(sm, ind, "original"))
        dec[(a, "original")], lim[(a, "original")] = deciles(d)
        if a >= 2025:
            guardados[a] = d
        if a not in (2020, 2021):                     # § 4.3 compara con los años normales
            salto.append(fracciones(d, a))
        v = d[d["mes"].isin(funciones.MESES)]       # § 4.1: registros y población de febrero–septiembre
        print(a, len(v), "personas-mes;", round(v["fex"].sum() / v["mes"].nunique() / 1e6, 2), "millones", flush=True)

    # 2026 con la composición educativa de 2025 (en 2026 salta la fracción con educación superior)
    rep = reponderar(pd.concat([guardados[2025], guardados[2026]], ignore_index=True))
    rep = rep[rep["anio"] == 2026].reset_index(drop=True)
    ind = indicadores(rep)
    niv.append(funciones.niveles(funciones.sumas(rep, ind), ind, "composicion_fija"))
    dec[(2026, "composicion_fija")], lim[(2026, "composicion_fija")] = deciles(rep)

    niv = pd.concat(niv, ignore_index=True)
    jer = pd.DataFrame([{"anio": a, "variante": v, "decil": k + 1, "media_log": x[k], "en_minimos": np.exp(x[k]) / SMLV[a],
                         "desde_en_minimos": lim[(a, v)][k, 0] / SMLV[a], "hasta_en_minimos": lim[(a, v)][k, 1] / SMLV[a],
                         "crecimiento": np.exp(x[k] - dec[(a - 1, "original")][k]) - 1 if (a - 1, "original") in dec else np.nan,
                         "alza": SMLV[a] / SMLV[a - 1] - 1} for (a, v), x in dec.items() for k in range(10)])
    # Real: deflactado por el IPC de enero a agosto, los meses de los salarios de febrero–septiembre (como en 02)
    precios = funciones.ipc_ene_ago(range(ANIOS[0] - 1, ANIOS[-1] + 1))
    inflacion = jer["anio"].map(lambda a: precios[a] / precios[a - 1])
    jer["crecimiento_real"] = (1 + jer["crecimiento"]) / inflacion - 1
    jer["alza_real"] = (1 + jer["alza"]) / inflacion - 1
    j = jer.assign(grupo=pd.cut(jer["decil"], [0, 4, 7, 8, 9, 10], labels=["1-4", "5-7", "8", "9", "10"]))

    # Tablas 2 y A2: promedios y rango de los 12 años normales, por grupo de deciles. En m2_series_jerarquia.csv 2020–2022
    # no son años normales (2022 frente a 2021 cruza el cambio de marco)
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
        assert np.allclose(t[[f"{k}_{g}" for k in funciones.BANDAS]].sum(axis=1), 1.0), f"las bandas de {g} no suman 1"
    assert np.allclose(t[funciones.ESTADOS].sum(axis=1), 1.0), "los estados no suman 1"

    # Vara del ruido: cambio de 2026 frente a los cambios anuales entre años comparables (mismo marco y sin
    # pandemia): 2011–2019 dentro del empalme y 2023–2025 dentro del marco 2018
    o = t.loc["original"]
    dif = o.diff().loc[NORMALES]
    c26 = t.loc[("composicion_fija", 2026)] - o.loc[2025]
    cam = pd.DataFrame({"nivel_2025": o.loc[2025], "cambio_2026": c26, "cambio_2026_original": o.loc[2026] - o.loc[2025],
                        "minimo": dif.min(), "maximo": dif.max(), "desviacion": dif.std(), "z": (c26 - dif.mean()) / dif.std()})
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

"""M2.6: series 2007–2026 de los indicadores de comun.py, con formalidad por protección social.

Formal = ocupado que cotiza a pensión o ya es pensionado (P6920 = 1 o 3); informal = el resto de los ocupados.
Es la definición de protección social (Gasparini y Tornarolli, 2009) y la única comparable entre marcos: la
oficial del DANE usa preguntas que solo existen desde 2022. Los indicadores, las ventanas y las bandas son los
de comun.py. Salen de aquí la figura 2, las tablas 2 y 3, § 2.4 y el apéndice del artículo.

§ 4.3: fracción ponderada de la población de 15 años o más con educación superior (educación armonizada de
dane-data), enero–agosto de cada año. El cambio de 2026 se compara con los cambios anuales de los años normales; para
2025 y 2026, también por grupo de edad (los de comun.reponderar) y por área.

Datos: GEIH original de 2007–2009 y 2021 (marco 2005), empalme de 2010–2020 y marco 2018 desde 2022; 23 áreas,
15 años o más. Asalariados: P6430 1, 2, 3 y jornaleros (8 hasta 2021, 7 desde 2022).

Uso: python scripts/01_series_2007_2026.py
Salidas: output/m2_series_niveles.csv, m2_series_cambios.csv, m2_series_jerarquia.csv, m2_salto_educativo.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]                 # raíz del repositorio
SALIDA = RAIZ / "output"
sys.path.insert(0, str(RAIZ))                              # comun.py
import comun  # noqa: E402
from comun import SMLV, b, cargar, reponderar  # noqa: E402

ANIOS = range(2007, 2027)
NORMALES = [*range(2011, 2020), *range(2023, 2026)]
EDADES = ([14, 24, 34, 44, 54, 200], ["15–24", "25–34", "35–44", "45–54", "55 o más"])


def indicadores(d: pd.DataFrame) -> dict:
    ind = comun.indicadores(d, SMLV)
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind["ocupados_cotizan"] = (ocupado & b(d["P6920"].isin([1, 2])), b(d["P6920"].eq(1)))     # § 1: los que no cotizan
    ind["formales_salud_contributiva"] = (ocupado & b(d["estado"].eq("formal")), b(d["P6100"].isin([1, 2])))
    return ind


def deciles(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Media del log del salario y salario mínimo y máximo por decil, asalariados formales, febrero–junio."""
    m = b(d["asal_formal"]) & b(d["salario"].notna()) & b(d["mes"].between(2, 6)) & b(d["fex"] > 0)
    s, w = d.loc[m, "salario"].to_numpy(), d.loc[m, "fex"].to_numpy()
    return comun.medias_decil(np.log(s), w), comun.limites_decil(s, w)


def fracciones(d: pd.DataFrame, a: int) -> pd.DataFrame:
    d = d[d["mes"].between(1, 8)]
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
    salto, previo = cambio[2026], cambio[NORMALES].abs().max()
    print((tot * 100).round(1).to_string())
    print(f"2025 → 2026: {tot[2025]:.3f} → {tot[2026]:.3f} ({salto * 100:+.1f} pp); mayor cambio de los años normales "
          f"{previo * 100:.1f} pp (en {cambio[NORMALES].abs().idxmax()}); razón {salto / previo:.1f}")
    por = out[out["anio"].isin([2025, 2026]) & (out["dimension"] != "total")]
    dif = por.pivot_table(index=["dimension", "categoria"], columns="anio", values="superior").diff(axis=1)[2026]
    print((dif.loc["edad"] * 100).round(1).to_string())
    print(f"Áreas que suben: {(dif.loc['area'] > 0).sum()} de {len(dif.loc['area'])}")


def main():
    niv, dec, lim, guardados, salto = [], {}, {}, {}, []
    for a in ANIOS:
        d = cargar(a)
        ind = indicadores(d)
        sm = comun.sumas(d, ind)
        niv.append(comun.niveles(sm, ind, "original", ["anio"]))
        dec[(a, "original")], lim[(a, "original")] = deciles(d)
        if a >= 2025:
            guardados[a] = d
        if a >= 2010 and a not in (2020, 2021):      # los años del análisis
            salto.append(fracciones(d, a))
        print(a, len(d), "personas-mes;", round(d["fex"].sum() / d["mes"].nunique() / 1e6, 2), "millones", flush=True)

    # 2026 con la composición educativa de 2025 (en 2026 salta la fracción con educación superior)
    rep = reponderar(pd.concat([guardados[2025], guardados[2026]], ignore_index=True))
    rep = rep[rep["anio"] == 2026].reset_index(drop=True)
    ind = indicadores(rep)
    niv.append(comun.niveles(comun.sumas(rep, ind), ind, "composicion_fija", ["anio"]))
    dec[(2026, "composicion_fija")], lim[(2026, "composicion_fija")] = deciles(rep)

    niv = pd.concat(niv, ignore_index=True)
    jer = pd.DataFrame([{"anio": a, "variante": v, "decil": k + 1, "media_log": x[k], "en_minimos": np.exp(x[k]) / SMLV[a],
                         "desde_en_minimos": lim[(a, v)][k, 0] / SMLV[a], "hasta_en_minimos": lim[(a, v)][k, 1] / SMLV[a],
                         "crecimiento": np.exp(x[k] - dec[(a - 1, "original")][k]) - 1 if (a - 1, "original") in dec else np.nan,
                         "alza": SMLV[a] / SMLV[a - 1] - 1} for (a, v), x in dec.items() for k in range(10)])
    # Real: deflactado por el IPC de enero a mayo, los meses de los salarios de febrero–junio (como en 03)
    p = comun.ipc()
    inflacion = jer["anio"].map(lambda a: p.loc[(a, slice(1, 5))].mean() / p.loc[(a - 1, slice(1, 5))].mean())
    jer["crecimiento_real"] = (1 + jer["crecimiento"]) / inflacion - 1
    jer["alza_real"] = (1 + jer["alza"]) / inflacion - 1

    # Autoverificación: bandas y estados suman 1
    t = niv.pivot_table(index=["variante", "anio"], columns="indicador", values="valor")
    for g in ("asalariados", "formal", "informal"):
        assert np.allclose(t[[f"{k}_{g}" for k in comun.BANDAS]].sum(axis=1), 1.0), f"las bandas de {g} no suman 1"
    assert np.allclose(t[comun.ESTADOS].sum(axis=1), 1.0), "los estados no suman 1"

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

    pd.set_option("display.width", 250, "display.max_rows", 400, "display.max_columns", 30)
    print((t.loc["original"].T * 100).round(1).to_string())
    print((t.loc["composicion_fija"].T * 100).round(1).to_string())
    j = jer.assign(grupo=pd.cut(jer["decil"], [0, 4, 7, 8, 9, 10], labels=["1-4", "5-7", "8", "9", "10"]))
    for c, alza in (("crecimiento", "alza"), ("crecimiento_real", "alza_real")):
        print((j.pivot_table(index=["variante", "anio"], columns="grupo", values=c, observed=True) * 100).round(1)
              .join(jer.groupby(["variante", "anio"])[alza].first().mul(100).round(1)).to_string())
    print(cam.round(4).to_string())
    salto_educativo(salto)


if __name__ == "__main__":
    main()

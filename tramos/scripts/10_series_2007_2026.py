"""M2.6: series 2007–2026 de los indicadores de comun.py, con formalidad por protección social.

Formal = ocupado que cotiza a pensión o ya es pensionado (P6920 = 1 o 3); informal = el resto de los ocupados.
Es la definición de protección social (Gasparini y Tornarolli, 2009) y la única comparable entre marcos: la
oficial del DANE usa preguntas que solo existen desde 2022. Los indicadores, las ventanas y las bandas son los
de comun.py (los mismos de did/scripts/09_otros_efectos.py); aquí solo cambian la definición de formalidad y los años. Solo niveles: el δ por
exposición necesita reconstruir celdas y brecha para los años anteriores.

Datos: GEIH original de 2007–2009 y 2021 (marco 2005), empalme de 2010–2020 y marco 2018 desde 2022; 23 áreas,
15 años o más. Asalariados: P6430 1, 2, 3 y jornaleros (8 hasta 2021, 7 desde 2022).

Uso: python tramos/scripts/10_series_2007_2026.py
Salidas: output/m2_series_niveles.csv, m2_series_cambios.csv, m2_series_jerarquia.csv, m2_series_incidencia.csv
"""
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]                 # tramos/
SALIDA = RAIZ / "output"
sys.path.insert(0, str(RAIZ.parent))                       # comun.py, en la raíz de analisis/micro
import comun  # noqa: E402
from comun import SMLV, b, cargar, reponderar  # noqa: E402  11, 13, 14, 15 y 16 los usan como m10.*

ANIOS = range(2007, 2027)
MINIMO = types.SimpleNamespace(SMLMV=SMLV, alza=lambda s: SMLV[s] / SMLV[s - 1] - 1)


def indicadores(d: pd.DataFrame) -> dict:
    ind = comun.indicadores(d, SMLV)
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind["ocupados_cotizan"] = (ocupado & b(d["P6920"].isin([1, 2])), b(d["P6920"].eq(1)))     # para cotejar con 01b
    ind["formales_salud_contributiva"] = (ocupado & b(d["estado"].eq("formal")), b(d["P6100"].isin([1, 2])))
    return ind


def deciles(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Media del log del salario y salario mínimo y máximo por decil, asalariados formales, febrero–junio."""
    m = b(d["asal_formal"]) & b(d["salario"].notna()) & b(d["mes"].between(2, 6)) & b(d["fex"] > 0)
    s, w = d.loc[m, "salario"].to_numpy(), d.loc[m, "fex"].to_numpy()
    return comun.medias_decil(np.log(s), w), comun.limites_decil(s, w)


def main():
    niv, mens, dec, lim, inc, guardados = [], [], {}, {}, [], {}
    for a in ANIOS:
        d = cargar(a)
        ind = indicadores(d)
        sm = comun.sumas(d, ind)
        niv.append(comun.niveles(sm, ind, "original", ["anio"]))
        mens.append(comun.niveles(sm, {"ocupados_cotizan": ind["ocupados_cotizan"]}, "original", ["anio", "mes"]))
        dec[(a, "original")], lim[(a, "original")] = deciles(d)
        if 2010 <= a <= 2025:                       # antes de 2010 no está el tamaño del hogar
            inc.append(comun.incidencia(d, MINIMO, exps=[a + 1]))
        if a >= 2025:
            guardados[a] = d
        print(a, len(d), "personas-mes;", round(d["fex"].sum() / d["mes"].nunique() / 1e6, 2), "millones", flush=True)

    # 2026 con la composición educativa de 2025 (en 2026 salta la fracción con educación superior)
    rep = reponderar(pd.concat([guardados[2025], guardados[2026]], ignore_index=True))
    rep = rep[rep["anio"] == 2026].reset_index(drop=True)
    ind = indicadores(rep)
    niv.append(comun.niveles(comun.sumas(rep, ind), ind, "composicion_fija", ["anio"]))
    dec[(2026, "composicion_fija")], lim[(2026, "composicion_fija")] = deciles(rep)

    niv, mens, inc = pd.concat(niv, ignore_index=True), pd.concat(mens, ignore_index=True), pd.concat(inc, ignore_index=True)
    jer = pd.DataFrame([{"anio": a, "variante": v, "decil": k + 1, "media_log": x[k], "en_minimos": np.exp(x[k]) / SMLV[a],
                         "desde_en_minimos": lim[(a, v)][k, 0] / SMLV[a], "hasta_en_minimos": lim[(a, v)][k, 1] / SMLV[a],
                         "crecimiento": np.exp(x[k] - dec[(a - 1, "original")][k]) - 1 if (a - 1, "original") in dec else np.nan,
                         "alza": MINIMO.alza(a)} for (a, v), x in dec.items() for k in range(10)])
    # Real: deflactado por el IPC de enero a mayo, los meses de los salarios de febrero–junio (como en tramos/13)
    p = comun.ipc()
    inflacion = jer["anio"].map(lambda a: p.loc[(a, slice(1, 5))].mean() / p.loc[(a - 1, slice(1, 5))].mean())
    jer["crecimiento_real"] = (1 + jer["crecimiento"]) / inflacion - 1
    jer["alza_real"] = (1 + jer["alza"]) / inflacion - 1

    # Autoverificación: bandas y estados suman 1, y la cotización a pensión reproduce la serie de 01b
    t = niv.pivot_table(index=["variante", "anio"], columns="indicador", values="valor")
    for g in ("asalariados", "formal", "informal"):
        assert np.allclose(t[[f"{k}_{g}" for k in comun.BANDAS]].sum(axis=1), 1.0), f"las bandas de {g} no suman 1"
    assert np.allclose(t[comun.ESTADOS].sum(axis=1), 1.0), "los estados no suman 1"
    k = pd.read_csv(RAIZ / "insumos" / "kaitz_mensual.csv")[["anio", "mes", "inf_pension"]]
    c = mens.merge(k, on=["anio", "mes"])
    dif = (1 - c["valor"] - c["inf_pension"]).abs()
    print(f"Informalidad por pensión frente a 01b: {len(c)} meses, diferencia media {dif.mean():.4f}, máxima {dif.max():.4f}")
    assert dif.mean() < 0.005, "la serie no reproduce la informalidad por pensión de 01b"

    # Vara del ruido: cambio de 2026 frente a los cambios anuales entre años comparables (mismo marco y sin
    # pandemia): 2011–2019 dentro del empalme y 2023–2025 dentro del marco 2018
    o = t.loc["original"]
    dif = o.diff().loc[[*range(2011, 2020), *range(2023, 2026)]]
    c26 = t.loc[("composicion_fija", 2026)] - o.loc[2025]
    cam = pd.DataFrame({"nivel_2025": o.loc[2025], "cambio_2026": c26, "cambio_2026_original": o.loc[2026] - o.loc[2025],
                        "minimo": dif.min(), "maximo": dif.max(), "desviacion": dif.std(), "z": (c26 - dif.mean()) / dif.std()})
    cam["fuera_del_rango"] = (cam["cambio_2026"] < cam["minimo"]) | (cam["cambio_2026"] > cam["maximo"])
    cam.to_csv(SALIDA / "m2_series_cambios.csv")

    niv.to_csv(SALIDA / "m2_series_niveles.csv", index=False)
    jer.to_csv(SALIDA / "m2_series_jerarquia.csv", index=False)
    inc.to_csv(SALIDA / "m2_series_incidencia.csv", index=False)

    pd.set_option("display.width", 250, "display.max_rows", 400, "display.max_columns", 30)
    print((t.loc["original"].T * 100).round(1).to_string())
    print((t.loc["composicion_fija"].T * 100).round(1).to_string())
    j = jer.assign(grupo=pd.cut(jer["decil"], [0, 4, 7, 8, 9, 10], labels=["1-4", "5-7", "8", "9", "10"]))
    for c, alza in (("crecimiento", "alza"), ("crecimiento_real", "alza_real")):
        print((j.pivot_table(index=["variante", "anio"], columns="grupo", values=c, observed=True) * 100).round(1)
              .join(jer.groupby(["variante", "anio"])[alza].first().mul(100).round(1)).to_string())
    print(cam.round(4).to_string())
    g = inc.assign(grupo=pd.cut(inc["decil"], [0, 2, 5, 8, 10], labels=["1-2", "3-5", "6-8", "9-10"]))
    print((g.pivot_table(index="exp", columns="grupo", values="afectados", aggfunc="sum", observed=True) * 100).round(1).to_string())


if __name__ == "__main__":
    main()

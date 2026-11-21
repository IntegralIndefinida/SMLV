"""M2.7 (piloto): ¿quién absorbió el alza de 2026? Empleo asalariado por tramo salarial frente a años normales.

Enfoque de acumulación (Cengiz et al., 2019) con un mínimo nacional, como Harasztosi y Lindner (2019): para cada
año t se compara la distribución de empleos asalariados por persona en edad de trabajar, por tramo de salario real
en múltiplos del mínimo de t, entre t−1 y t. El contrafactual de 2026 es el cambio medio de los años normales
(2011–2019 y 2023–2025, siempre con t−1 en el mismo marco muestral). Cada año normal se usa también como falso
2026 contra el promedio de los demás: la posición de 2026 entre ellos es la inferencia.

- Salario del año t−1 llevado a precios de t con el IPC de enero–mayo (la encuesta de febrero–junio pregunta el
  salario del mes anterior).
- Empleos faltantes: cambio por debajo del nuevo mínimo; empleos en exceso: cambio entre el mínimo y 1 + W̄
  mínimos. Su suma es el efecto neto sobre los empleos de bajo salario. W̄ = 0,25, 0,5 y 1.
- Efecto salarial: cambio del salario medio de los empleos por debajo de 1 + W̄ mínimos.
- Grupos: todos los asalariados con salario, formales e informales (protección social, como 10).

Uso: python scripts/11_tramos_salariales.py
Salidas: output/m2_tramos_perfil.csv (cambio por tramo), m2_tramos_resumen.csv (estadísticos por año y grupo),
m2_tramos_inferencia.csv (posición de 2026), m2_tramos_cotas.csv (banda de los años normales), m2_tramos_sin_salario.csv
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from did_datos import RAIZ, SALIDA, reponderar

ANIOS = [*range(2010, 2020), *range(2022, 2027)]
NORMALES = [*range(2011, 2020), *range(2023, 2026)]
MESES = range(2, 7)
ANCHO, TOPE = 0.05, 4.0
BORDES = np.append(np.arange(0, TOPE + 1e-9, ANCHO), np.inf)
WBAR = (0.25, 0.5, 1.0)
GRUPOS = ("todos", "formal", "informal")


def modulo(nombre: str):
    ruta = Path(__file__).resolve().parent / nombre
    spec = importlib.util.spec_from_file_location("m" + ruta.stem, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m10 = modulo("10_series_2007_2026.py")


def ipc() -> pd.Series:
    """Índice de precios al consumidor del DANE por (año, mes), del anexo descargado en ../macro/data/raw."""
    x = pd.read_excel(RAIZ.parent / "macro" / "data" / "raw" / "anex-IPC-Indices-sep2026.xlsx", header=None)
    cab = x.index[x[0].astype(str).str.strip().eq("Mes")][0]
    t = x.iloc[cab + 1:cab + 13].set_index(0)
    t.columns = x.iloc[cab, 1:].astype(float).astype(int)
    t.index = range(1, 13)
    return t.stack().astype(float).rename_axis(["mes", "anio"]).swaplevel().sort_index()


def tramos(d: pd.DataFrame, factor: float, minimo: float) -> pd.DataFrame:
    """Empleos (y suma de r) por tramo de r = salario × factor / mínimo, por persona en edad de trabajar."""
    d = d[d["mes"].isin(MESES)]
    pet = d["fex"].sum()
    grupos = {"todos": m10.b(d["asalariado"]), "formal": m10.b(d["asal_formal"]),
              "informal": m10.b(d["asalariado"]) & m10.b(d["estado"].eq("informal"))}
    con_salario = d["salario"].notna().to_numpy()
    filas, sin = [], {}
    for g, todos_g in grupos.items():
        m = todos_g & con_salario
        x = d[m]
        # Los asalariados sin salario reportado (de 1 % a 9 % según el año) se reparten en proporción a los que sí
        sin[g] = 1 - x["fex"].sum() / d.loc[todos_g, "fex"].sum()
        escala = 1 / (1 - sin[g])
        r = x["salario"].to_numpy() * factor / minimo
        k = np.digitize(r, BORDES) - 1
        n = np.bincount(k, weights=x["fex"], minlength=len(BORDES) - 1) / pet * escala
        s = np.bincount(k, weights=x["fex"] * r, minlength=len(BORDES) - 1) / pet * escala
        filas.append(pd.DataFrame({"grupo": g, "tramo": BORDES[:-1], "empleos": n, "suma_r": s}))
    out = pd.concat(filas, ignore_index=True)
    out.attrs["sin_salario"] = sin["todos"]
    return out


def estadisticos(e: pd.DataFrame, pre: pd.DataFrame, post: pd.DataFrame, cf_crec: dict, crec: dict) -> list[dict]:
    """e: cambio en exceso sobre el contrafactual por tramo; pre/post: niveles por tramo, del mismo grupo."""
    filas = []
    for w in WBAR:
        abajo, ventana = e["tramo"] < 1, e["tramo"] < 1 + w
        faltan, sobran = e.loc[abajo, "cambio"].sum(), e.loc[~abajo & ventana, "cambio"].sum()
        b_pre = pre.loc[pre["tramo"] < 1, "empleos"].sum()
        filas.append({"wbar": w, "faltantes": faltan, "exceso": sobran, "neto": faltan + sobran, "total": e["cambio"].sum(),
                      "arriba": e.loc[~ventana, "cambio"].sum(), "bajo_minimo_antes": b_pre,
                      "cambio_empleo_pct": (faltan + sobran) / b_pre,
                      "efecto_salarial": crec[w] - cf_crec[w]})
    return filas


def crecimiento(pre: pd.DataFrame, post: pd.DataFrame) -> dict:
    """Crecimiento del salario medio (en múltiplos del mínimo de t) de los empleos por debajo de 1 + W̄."""
    out = {}
    for w in WBAR:
        a, b_ = pre[pre["tramo"] < 1 + w], post[post["tramo"] < 1 + w]
        out[w] = (b_["suma_r"].sum() / b_["empleos"].sum()) / (a["suma_r"].sum() / a["empleos"].sum()) - 1
    return out


def main():
    p = ipc()
    precios = {a: p.loc[(a, slice(1, 5))].mean() for a in ANIOS}     # salarios de enero–mayo
    datos, niveles, sin = {}, {}, {}
    for a in ANIOS:
        datos[a] = m10.cargar(a)
        print(a, len(datos[a]), flush=True)
    rep = reponderar(pd.concat([datos[2025], datos[2026]], ignore_index=True))
    datos["2026_cf"] = rep[rep["anio"] == 2026].reset_index(drop=True)      # composición educativa de 2025

    # Para cada t: post = t en múltiplos de su mínimo; pre = t−1 a precios de t, en múltiplos del mínimo de t
    eventos = {t: (t - 1, t) for t in [*NORMALES, 2026]}
    eventos["2026_cf"] = (2025, "2026_cf")
    for ev, (a0, a1) in eventos.items():
        t = 2026 if ev == "2026_cf" else ev
        niveles[(ev, "pre")] = tramos(datos[a0], precios[t] / precios[t - 1], m10.SMLV[t])
        niveles[(ev, "post")] = tramos(datos[a1], 1.0, m10.SMLV[t])
        sin[ev] = (niveles[(ev, "pre")].attrs["sin_salario"], niveles[(ev, "post")].attrs["sin_salario"])

    def cambio(ev, g):
        a, b_ = niveles[(ev, "pre")], niveles[(ev, "post")]
        return (b_.loc[b_["grupo"] == g, "empleos"].to_numpy() - a.loc[a["grupo"] == g, "empleos"].to_numpy())

    perfil, resumen = [], []
    for g in GRUPOS:
        cambios = {ev: cambio(ev, g) for ev in eventos}
        crec = {ev: crecimiento(niveles[(ev, "pre")].query("grupo == @g"), niveles[(ev, "post")].query("grupo == @g"))
                for ev in eventos}
        for ev in eventos:
            otros = [n for n in NORMALES if n != ev]                      # sin el propio año: falso 2026
            cf = np.mean([cambios[n] for n in otros], axis=0)
            cf_crec = {w: np.mean([crec[n][w] for n in otros]) for w in WBAR}
            e = pd.DataFrame({"tramo": BORDES[:-1], "cambio": cambios[ev] - cf})
            pre = niveles[(ev, "pre")].query("grupo == @g")
            post = niveles[(ev, "post")].query("grupo == @g")
            for f in estadisticos(e, pre, post, cf_crec, crec[ev]):
                resumen.append({"evento": str(ev), "grupo": g, **f})
            perfil.append(e.assign(evento=str(ev), grupo=g, cambio_bruto=cambios[ev], contrafactual=cf))
    resumen, perfil = pd.DataFrame(resumen), pd.concat(perfil, ignore_index=True)

    # Inferencia: posición de 2026 entre los 12 falsos 2026 (dos colas, por valor absoluto)
    def p_rango(col):
        def f(x):
            nor = x[x["evento"].isin([str(n) for n in NORMALES])][col].abs()
            return pd.Series({ev: (1 + (nor >= abs(v)).sum()) / (1 + len(nor))
                              for ev, v in x.set_index("evento")[col].items() if not ev.isdigit() or int(ev) == 2026})
        return resumen.groupby(["grupo", "wbar"]).apply(f, include_groups=False)
    pvals = pd.concat({c: p_rango(c).stack() for c in ("neto", "cambio_empleo_pct", "efecto_salarial", "faltantes")}, axis=1)

    # Autoverificación: los empleos por persona suman lo mismo por tramos que en total, y formal + informal = todos
    for ev in eventos:
        for lado in ("pre", "post"):
            n = niveles[(ev, lado)].groupby("grupo")["empleos"].sum()
            assert abs(n["formal"] + n["informal"] - n["todos"]) < 1e-9, "formal + informal no suma todos"

    # Banda de los años normales: efectos netos de 2026 compatibles con su rango (cubre cerca de 85 % con 12 años)
    nor = resumen[resumen["evento"].isin([str(n) for n in NORMALES])]
    lim = nor.groupby(["grupo", "wbar"])["neto"].agg(["min", "max"])
    cot = resumen[resumen["evento"].isin(["2026", "2026_cf"])].join(lim, on=["grupo", "wbar"])
    cot["neto_bajo"], cot["neto_alto"] = cot["neto"] - cot["max"], cot["neto"] - cot["min"]
    for c in ("neto", "neto_bajo", "neto_alto"):
        cot[c.replace("neto", "pct")] = cot[c] / cot["bajo_minimo_antes"]
        cot[c.replace("neto", "elasticidad")] = cot[c.replace("neto", "pct")] / cot["efecto_salarial"]
    cot.to_csv(SALIDA / "m2_tramos_cotas.csv", index=False)

    perfil.to_csv(SALIDA / "m2_tramos_perfil.csv", index=False)
    resumen.to_csv(SALIDA / "m2_tramos_resumen.csv", index=False)
    pvals.to_csv(SALIDA / "m2_tramos_inferencia.csv")
    pd.DataFrame(sin, index=["pre", "post"]).T.to_csv(SALIDA / "m2_tramos_sin_salario.csv")

    pd.set_option("display.width", 250, "display.max_rows", 300, "display.max_columns", 30)
    r = resumen[resumen["evento"].isin(["2026", "2026_cf"])].copy()
    print((r.set_index(["evento", "grupo", "wbar"]) * 100).round(2).to_string())
    nor = resumen[resumen["evento"].isin([str(n) for n in NORMALES])]
    print((nor.groupby(["grupo", "wbar"])[["faltantes", "exceso", "neto", "cambio_empleo_pct", "efecto_salarial"]]
           .agg(["min", "max"]) * 100).round(2).to_string())
    print(pvals.round(3).to_string())
    print(cot.set_index(["evento", "grupo", "wbar"])[["neto", "neto_bajo", "neto_alto", "pct", "pct_bajo", "pct_alto",
                                                      "elasticidad", "elasticidad_bajo", "elasticidad_alto"]].round(3).to_string())
    print(pd.DataFrame(sin, index=["pre", "post"]).T.round(3).to_string())


if __name__ == "__main__":
    main()

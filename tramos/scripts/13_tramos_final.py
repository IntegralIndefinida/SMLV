"""M2.9: corrida final del análisis por tramos, según `pipeline/plan_de_analisis_final.md` (fijado antes de correrla).

Reutiliza las funciones del piloto (11_tramos_salariales.py) con la rejilla de W̄ del plan, escoge W̄ con la regla
fijada (el menor W̄ cuyo cambio por encima de 1 + W̄ cae dentro del rango de los años normales, total de
asalariados, especificación principal) y corre las siete pruebas de robustez del plan con ese mismo W̄.

Uso: python tramos/scripts/13_tramos_final.py
Salidas: output/m2_tramos_final.csv (P1 y P2 por variante y grupo), m2_tramos_final_regla.csv (elección de W̄),
m2_tramos_final_perfil.csv (cambio por tramo de la especificación principal, para la figura 1),
m2_tramos_final_deflactor.csv (crecimiento de los salarios altos frente al IPC, para leer esa prueba)
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # comun.py, en la raíz de analisis/micro
from comun import reponderar  # noqa: E402


def modulo(nombre: str):
    ruta = Path(__file__).resolve().parent / nombre
    spec = importlib.util.spec_from_file_location("m" + ruta.stem, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m11 = modulo("11_tramos_salariales.py")
m10 = m11.m10
SMLV = m10.SMLV
GRID = (0.25, 0.5, 0.75, 1.0, 1.5)
NORMALES = m11.NORMALES
GRUPOS = m11.GRUPOS


def mediana_alta(d: pd.DataFrame, anio: int) -> float:
    """Mediana ponderada del salario de los asalariados formales que ganan más de 3 mínimos, febrero–junio."""
    x = d[m10.b(d["asal_formal"]) & m10.b(d["salario"] > 3 * SMLV[anio]) & m10.b(d["mes"].isin(m11.MESES))]
    o = np.argsort(x["salario"].to_numpy())
    s, w = x["salario"].to_numpy()[o], x["fex"].to_numpy()[o]
    return float(s[np.searchsorted(np.cumsum(w), w.sum() / 2)])


def p90_formal(d: pd.DataFrame) -> float:
    """Percentil 90 ponderado del salario de los asalariados formales, febrero–junio (desvío del plan, ver main)."""
    x = d[m10.b(d["asal_formal"]) & d["salario"].notna().to_numpy() & m10.b(d["mes"].isin(m11.MESES))]
    o = np.argsort(x["salario"].to_numpy())
    s, w = x["salario"].to_numpy()[o], x["fex"].to_numpy()[o]
    return float(s[np.searchsorted(np.cumsum(w), 0.9 * w.sum())])


def estimar(datos: dict, precios: dict, normales=NORMALES, ancho=0.05, deflactor="ipc"):
    """Estadísticos por evento, grupo y W̄ (como el piloto, con la rejilla del plan y el contrafactual dado)."""
    m11.WBAR = GRID
    m11.BORDES = bordes = np.append(np.arange(0, m11.TOPE + 1e-9, ancho), np.inf)
    eventos = {t: (t - 1, t) for t in [*normales, 2026]}
    eventos["2026_cf"] = (2025, "2026_cf")
    niveles = {}
    for ev, (a0, a1) in eventos.items():
        t = 2026 if ev == "2026_cf" else ev
        if deflactor == "ipc":
            f = precios[t] / precios[t - 1]
        elif deflactor == "alta":
            f = mediana_alta(datos[a1], t) / mediana_alta(datos[a0], t - 1)
        else:
            f = p90_formal(datos[a1]) / p90_formal(datos[a0])
        niveles[(ev, "pre")] = m11.tramos(datos[a0], f, SMLV[t])
        niveles[(ev, "post")] = m11.tramos(datos[a1], 1.0, SMLV[t])
    resumen, perfil = [], []
    for g in GRUPOS:
        cambios = {ev: niveles[(ev, "post")].query("grupo == @g")["empleos"].to_numpy()
                   - niveles[(ev, "pre")].query("grupo == @g")["empleos"].to_numpy() for ev in eventos}
        crec = {ev: m11.crecimiento(niveles[(ev, "pre")].query("grupo == @g"), niveles[(ev, "post")].query("grupo == @g"))
                for ev in eventos}
        for ev in eventos:
            otros = [n for n in normales if n != ev]
            cf = np.mean([cambios[n] for n in otros], axis=0)
            cf_crec = {w: np.mean([crec[n][w] for n in otros]) for w in GRID}
            e = pd.DataFrame({"tramo": bordes[:-1], "cambio": cambios[ev] - cf})
            pre = niveles[(ev, "pre")].query("grupo == @g")
            for fila in m11.estadisticos(e, pre, None, cf_crec, crec[ev]):
                resumen.append({"evento": str(ev), "grupo": g, **fila})
            perfil.append(e.assign(evento=str(ev), grupo=g, contrafactual=cf, cambio_bruto=cambios[ev]))
    return pd.DataFrame(resumen), pd.concat(perfil, ignore_index=True)


def regla_wbar(res: pd.DataFrame, normales, evento="2026_cf") -> tuple[float, pd.DataFrame]:
    """El menor W̄ con el cambio por encima de 1 + W̄ (total de asalariados) dentro del rango de los años normales."""
    t = res[res["grupo"] == "todos"]
    nor = t[t["evento"].isin([str(n) for n in normales])].groupby("wbar")["arriba"].agg(["min", "max"])
    tab = nor.join(t[t["evento"] == evento].set_index("wbar")["arriba"].rename("arriba_2026"))
    tab["dentro"] = tab["arriba_2026"].between(tab["min"], tab["max"])
    ok = tab.index[tab["dentro"]]
    return (float(ok.min()) if len(ok) else 1.5), tab.reset_index()


def resumir(res: pd.DataFrame, normales, wbar: float, evento: str, variante: str) -> list[dict]:
    filas = []
    for g in GRUPOS:
        x = res[(res["grupo"] == g) & (res["wbar"] == wbar)]
        nor = x[x["evento"].isin([str(n) for n in normales])]
        v = x[x["evento"] == evento].iloc[0]
        rango = lambda c: (1 + (nor[c].abs() >= abs(v[c])).sum()) / (1 + len(nor))
        bajo, alto = v["neto"] - nor["neto"].max(), v["neto"] - nor["neto"].min()
        pct = lambda n: n / v["bajo_minimo_antes"]
        filas.append({"variante": variante, "grupo": g, "wbar": wbar, "normales": len(nor),
                      "efecto_salarial": v["efecto_salarial"], "p_salarial": rango("efecto_salarial"),
                      "salarial_min_normales": nor["efecto_salarial"].min(), "salarial_max_normales": nor["efecto_salarial"].max(),
                      "empleo_pct": pct(v["neto"]), "empleo_pct_bajo": pct(bajo), "empleo_pct_alto": pct(alto),
                      "p_empleo": rango("neto"), "elasticidad": pct(v["neto"]) / v["efecto_salarial"],
                      "elasticidad_bajo": pct(bajo) / v["efecto_salarial"], "elasticidad_alto": pct(alto) / v["efecto_salarial"],
                      "total_asalariados_pp": v["total"], "arriba_pp": v["arriba"]})
    return filas


def con_composicion_fija(datos: dict) -> dict:
    rep = reponderar(pd.concat([datos[2025], datos[2026]], ignore_index=True))
    return {**datos, "2026_cf": rep[rep["anio"] == 2026].reset_index(drop=True)}


def main():
    p = m11.ipc()
    precios = {a: p.loc[(a, slice(1, 5))].mean() for a in m11.ANIOS}
    base = {a: m10.cargar(a) for a in m11.ANIOS}
    datos = con_composicion_fija(base)

    res, perfil = estimar(datos, precios)
    wbar, regla = regla_wbar(res, NORMALES)
    filas = resumir(res, NORMALES, wbar, "2026_cf", "principal")
    filas += resumir(res, NORMALES, wbar, "2026", "sin composición fija")

    r, _ = estimar(datos, precios, deflactor="alta")
    filas += resumir(r, NORMALES, wbar, "2026_cf", "deflactor: salarios formales sobre 3 mínimos")
    # Desvío del plan, declarado: el umbral de 3 mínimos sube con el mínimo, así que el deflactor anterior hereda el alza.
    # El percentil 90 del salario formal no depende del mínimo para escoger a quién mide.
    r, _ = estimar(datos, precios, deflactor="p90")
    filas += resumir(r, NORMALES, wbar, "2026_cf", "deflactor: percentil 90 del salario formal (desvío del plan)")
    r, _ = estimar(datos, precios, ancho=0.1)
    filas += resumir(r, NORMALES, wbar, "2026_cf", "tramos de 0,1")

    def tiempo_completo(d):
        d = d.copy()
        tc = m10.b(d["P6800"] >= 40)
        d["asalariado"], d["asal_formal"] = m10.b(d["asalariado"]) & tc, m10.b(d["asal_formal"]) & tc
        return d
    r, _ = estimar({k: tiempo_completo(v) for k, v in datos.items()}, precios)
    filas += resumir(r, NORMALES, wbar, "2026_cf", "solo tiempo completo")

    sin_bog = con_composicion_fija({k: v[v["area"] != 11].reset_index(drop=True) for k, v in base.items()})
    r, _ = estimar(sin_bog, precios)
    filas += resumir(r, NORMALES, wbar, "2026_cf", "sin Bogotá")

    for nombre, nor in (("contrafactual 2011–2019", [*range(2011, 2020)]), ("contrafactual 2023–2025", [2023, 2024, 2025])):
        r, _ = estimar(datos, precios, normales=nor)
        filas += resumir(r, nor, wbar, "2026_cf", nombre)

    # Para leer la prueba del deflactor: crecimiento de los salarios altos frente al IPC y al alza, por año
    defl = pd.DataFrame([{"anio": t, "ipc": precios[t] / precios[t - 1] - 1, "alza": SMLV[t] / SMLV[t - 1] - 1,
                          "mediana_sobre_3_minimos": mediana_alta(datos[t], t) / mediana_alta(datos[t - 1], t - 1) - 1,
                          "p90_formal": p90_formal(datos[t]) / p90_formal(datos[t - 1]) - 1}
                         for t in [*NORMALES, 2026]])
    defl.to_csv(SALIDA / "m2_tramos_final_deflactor.csv", index=False)

    final = pd.DataFrame(filas)
    assert (final.loc[final["variante"] == "principal", "normales"] == 12).all()
    final.to_csv(SALIDA / "m2_tramos_final.csv", index=False)
    regla.assign(elegido=lambda x: x["wbar"] == wbar).to_csv(SALIDA / "m2_tramos_final_regla.csv", index=False)
    perfil[perfil["evento"].isin(["2026_cf", *map(str, NORMALES)])].to_csv(SALIDA / "m2_tramos_final_perfil.csv", index=False)

    pd.set_option("display.width", 250, "display.max_rows", 200, "display.max_columns", 30)
    print(f"W̄ elegido: {wbar}")
    print((regla.set_index("wbar") * 100).round(2).to_string())
    cols = ["efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto", "p_empleo",
            "elasticidad", "elasticidad_bajo", "elasticidad_alto", "total_asalariados_pp"]
    print(final.set_index(["variante", "grupo"])[cols].round(3).to_string())
    print((defl.set_index("anio") * 100).round(1).to_string())


if __name__ == "__main__":
    main()

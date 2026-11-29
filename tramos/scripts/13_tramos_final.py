"""M2.9: corrida final del análisis por tramos (plan en `pipeline/plan_de_analisis_final.md`, revisado el 2026-11-29).

Reutiliza las funciones del piloto (11_tramos_salariales.py). Desde la revisión de W̄ (`docs/eleccion_wbar.md`):
- la estimación principal de empleo es el empleo asalariado total, que no depende de W̄;
- el efecto salarial y la elasticidad usan W̄ = 0,75, una banda de 0,25 por encima de donde se concentra el exceso de
  empleos (como el MW + $4 de Cengiz et al. con derrames hasta $3), y se reportan para toda la rejilla de W̄;
- la regla del plan (el menor W̄ con la cola de 2026 dentro del rango normal) queda como robustez, aplicada también a
  cada año normal.
Corre las pruebas de robustez del plan con W̄ = 0,75.

Uso: python tramos/scripts/13_tramos_final.py
Salidas: output/m2_tramos_final.csv (resultados por variante y grupo), m2_tramos_final_wbar.csv (los mismos para cada
W̄ de la rejilla), m2_tramos_final_derrames.csv (cambio por bandas de 0,25 desde el mínimo, con y sin salarios redondos),
m2_tramos_final_regla.csv (regla del plan en 2026) y m2_tramos_final_regla_placebos.csv (la regla en cada año),
m2_tramos_final_cobertura.csv (fracción de los asalariados de 2025 que cubre cada ventana),
m2_tramos_final_perfil.csv (cambio por tramo de la especificación principal, para la figura 3),
m2_tramos_final_deflactor.csv (crecimiento de los salarios altos frente al IPC, para leer esa prueba)
y m2_tramos_sin_salario.csv (asalariados sin salario reportado, por año)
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
GRID = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)   # rejilla de la tabla de estabilidad
REGLA = (0.25, 0.5, 0.75, 1.0, 1.5)                  # rejilla de la regla del plan, ahora solo robustez
WBAR = 0.75   # límite del efecto salarial y la elasticidad; main() comprueba que sale del perfil de derrames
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
    t = res[(res["grupo"] == "todos") & res["wbar"].isin(REGLA)]
    nor = t[t["evento"].isin([str(n) for n in normales])].groupby("wbar")["arriba"].agg(["min", "max"])
    tab = nor.join(t[t["evento"] == evento].set_index("wbar")["arriba"].rename("arriba_2026"))
    tab["dentro"] = tab["arriba_2026"].between(tab["min"], tab["max"])
    ok = tab.index[tab["dentro"]]
    return (float(ok.min()) if len(ok) else 1.5), tab.reset_index()


def resumir(res: pd.DataFrame, normales, wbar: float, evento: str, variante: str) -> list[dict]:
    """Por grupo: empleo asalariado total (estimación principal), empleo y salario de la ventana 1 + W̄ y elasticidad de
    la ventana. Empleo en fracción de b₋₁; banda = efecto de 2026 menos el máximo y el mínimo de los placebos; p de rango."""
    filas = []
    for g in GRUPOS:
        x = res[(res["grupo"] == g) & (res["wbar"] == wbar)]
        nor = x[x["evento"].isin([str(n) for n in normales])]
        v = x[x["evento"] == evento].iloc[0]
        rango = lambda c: (1 + (nor[c].abs() >= abs(v[c])).sum()) / (1 + len(nor))
        pct = lambda n: n / v["bajo_minimo_antes"]
        filas.append({"variante": variante, "grupo": g, "wbar": wbar, "normales": len(nor),
                      "empleo_pct": pct(v["total"]), "empleo_pct_bajo": pct(v["total"] - nor["total"].max()),
                      "empleo_pct_alto": pct(v["total"] - nor["total"].min()), "p_empleo": rango("total"),
                      "ventana_pct": pct(v["neto"]), "ventana_pct_bajo": pct(v["neto"] - nor["neto"].max()),
                      "ventana_pct_alto": pct(v["neto"] - nor["neto"].min()), "p_ventana": rango("neto"),
                      "efecto_salarial": v["efecto_salarial"], "p_salarial": rango("efecto_salarial"),
                      "salarial_min_normales": nor["efecto_salarial"].min(), "salarial_max_normales": nor["efecto_salarial"].max(),
                      "elasticidad": pct(v["neto"]) / v["efecto_salarial"],
                      "total_asalariados_pp": v["total"], "arriba_pp": v["arriba"]})
    return filas


def derrames(perfil: pd.DataFrame, normales, grupo="todos", evento="2026_cf", ancho=0.25) -> pd.DataFrame:
    """Cambio del empleo por bandas de `ancho` mínimos desde el nuevo mínimo hasta el tope (la última banda incluye el
    tramo abierto), 2026 frente al rango de los años normales, en fracción de la población de 15+ años."""
    p = perfil[(perfil["grupo"] == grupo) & (perfil["tramo"] >= 1 - 1e-9)]
    banda = np.minimum(np.floor((p["tramo"] + 1e-9 - 1) / ancho) * ancho + 1, m11.TOPE).round(3)
    t = p.assign(banda=banda).pivot_table(index="banda", columns="evento", values="cambio", aggfunc="sum")
    nor = t[[str(n) for n in normales]]
    out = pd.DataFrame({"cambio_2026": t[evento], "min_normales": nor.min(axis=1), "max_normales": nor.max(axis=1)})
    out["fuera"] = ~out["cambio_2026"].between(out["min_normales"], out["max_normales"])
    return out.reset_index()


def regla_en_placebos(res: pd.DataFrame, normales) -> pd.DataFrame:
    """La regla del plan aplicada a 2026 y a cada año normal (frente a los otros once): W̄ que escoge, empleo de su
    ventana y la posición de 2026 entre los trece."""
    filas = []
    for ev in [*map(str, normales), "2026_cf"]:
        w, _ = regla_wbar(res, [n for n in normales if str(n) != ev], ev)
        x = res[(res["grupo"] == "todos") & (res["evento"] == ev) & (res["wbar"] == w)].iloc[0]
        filas.append({"evento": ev, "wbar_regla": w, "neto_pp": x["neto"], "ventana_pct": x["neto"] / x["bajo_minimo_antes"]})
    t = pd.DataFrame(filas)
    nor, v = t.loc[t["evento"] != "2026_cf", "neto_pp"], t.loc[t["evento"] == "2026_cf", "neto_pp"].iloc[0]
    return t.assign(p_2026=(1 + (nor.abs() >= abs(v)).sum()) / (1 + len(nor)))


def sin_redondos(d: pd.DataFrame) -> pd.DataFrame:
    """Sin los asalariados con salario múltiplo de 500.000 pesos, que se apilan y cambian de tramo con el mínimo."""
    d = d.copy()
    r = (d["salario"] % 500_000 == 0).to_numpy()
    d["asalariado"], d["asal_formal"] = m10.b(d["asalariado"]) & ~r, m10.b(d["asal_formal"]) & ~r
    return d


def con_composicion_fija(datos: dict) -> dict:
    rep = reponderar(pd.concat([datos[2025], datos[2026]], ignore_index=True))
    return {**datos, "2026_cf": rep[rep["anio"] == 2026].reset_index(drop=True)}


def main():
    p = m11.ipc()
    precios = {a: p.loc[(a, slice(1, 5))].mean() for a in m11.ANIOS}
    base = {a: m10.cargar(a) for a in m11.ANIOS}
    datos = con_composicion_fija(base)

    # § 4.2: fracción de los asalariados sin salario reportado (tramos() los reparte entre los tramos)
    sin = pd.Series({str(a): m11.tramos(d, 1.0, 1.0).attrs["sin_salario"] for a, d in datos.items()}, name="sin_salario")
    sin.rename_axis("anio").to_csv(SALIDA / "m2_tramos_sin_salario.csv")

    res, perfil = estimar(datos, precios)
    # Qué parte de los asalariados con salario de 2025 cubre cada ventana (mínimos de 2026, a precios de 2026)
    n = m11.tramos(datos[2025], precios[2026] / precios[2025], SMLV[2026]).query("grupo == 'todos'")
    cob = pd.DataFrame({"hasta_minimos": [1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4]})
    cob["fraccion_asalariados_2025"] = [n.loc[n["tramo"] < k - 1e-9, "empleos"].sum() / n["empleos"].sum()
                                        for k in cob["hasta_minimos"]]
    _, perfil_sr = estimar(con_composicion_fija({a: sin_redondos(v) for a, v in base.items()}), precios)
    der = pd.concat([derrames(perfil, NORMALES).assign(muestra="completa"),
                     derrames(perfil_sr, NORMALES).assign(muestra="sin salarios múltiplos de 500.000")], ignore_index=True)
    # W̄ = fin del exceso + una banda de margen. El fin es el borde superior de la última banda de 0,25 fuera del rango
    # normal antes de 2,5 mínimos; por encima, las bandas fuera alternan de signo y son los salarios de 5 y 6 millones,
    # que cambian de tramo. Sin salarios redondos ninguna banda sale del rango: el fin del exceso es aproximado.
    fuera = der.query("muestra == 'completa' and fuera and banda < 2.5")["banda"]
    assert np.isclose(fuera.max() + 0.25 - 1 + 0.25, WBAR), f"el perfil de derrames ya no da W̄ = {WBAR}: {fuera.tolist()}"
    wbar = WBAR
    w_regla, regla = regla_wbar(res, NORMALES)
    placebos = regla_en_placebos(res, NORMALES)
    estab = pd.DataFrame([f for w in GRID for f in resumir(res, NORMALES, w, "2026_cf", "estabilidad")])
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
    estab.to_csv(SALIDA / "m2_tramos_final_wbar.csv", index=False)
    der.to_csv(SALIDA / "m2_tramos_final_derrames.csv", index=False)
    cob.to_csv(SALIDA / "m2_tramos_final_cobertura.csv", index=False)
    regla.assign(elegido=lambda x: x["wbar"] == w_regla).to_csv(SALIDA / "m2_tramos_final_regla.csv", index=False)
    placebos.to_csv(SALIDA / "m2_tramos_final_regla_placebos.csv", index=False)
    perfil[perfil["evento"].isin(["2026_cf", *map(str, NORMALES)])].to_csv(SALIDA / "m2_tramos_final_perfil.csv", index=False)

    pd.set_option("display.width", 250, "display.max_rows", 200, "display.max_columns", 30)
    print(f"W̄ = {wbar}; la regla del plan escoge {w_regla}")
    print(cob.round(3).to_string(index=False))
    print(der.assign(**{c: der[c] * 100 for c in ("cambio_2026", "min_normales", "max_normales")}).round(2).to_string(index=False))
    print((regla.set_index("wbar") * 100).round(2).to_string())
    print(placebos.round(4).to_string(index=False))
    cols = ["efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto", "p_empleo",
            "ventana_pct", "ventana_pct_bajo", "ventana_pct_alto", "p_ventana", "elasticidad", "total_asalariados_pp"]
    print(estab.set_index(["grupo", "wbar"])[cols].round(3).to_string())
    print(final.set_index(["variante", "grupo"])[cols].round(3).to_string())
    print((defl.set_index("anio") * 100).round(1).to_string())


if __name__ == "__main__":
    main()

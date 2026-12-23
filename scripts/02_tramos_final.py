"""M2.9: corrida final del análisis por tramos (plan en `pipeline/plan_de_analisis_final.md`, revisado el 2026-11-29).

Enfoque de acumulación (Cengiz et al., 2019) con un mínimo nacional, como Harasztosi y Lindner (2019): para cada
año t se compara la distribución de empleos asalariados por persona en edad de trabajar, por tramo de salario real
en múltiplos del mínimo de t, entre t−1 y t. El contrafactual de 2026 es el cambio medio de los años normales
(2011–2019 y 2023–2025, siempre con t−1 en el mismo marco muestral). Cada año normal se usa también como falso
2026 contra el promedio de los demás: la posición de 2026 entre ellos es la inferencia. El salario del año t−1 se
lleva a precios de t con el IPC de enero–agosto (la encuesta de febrero–septiembre pregunta el salario del mes anterior).
Grupos: todos los asalariados con salario, formales e informales (protección social, como 01). Como en § 5.1 del
artículo:
- la estimación principal de empleo es el empleo asalariado total, que no depende de W̄;
- el efecto salarial y la elasticidad usan W̄ = 0,75, una banda de 0,25 por encima de donde se concentra el exceso de
  empleos (como el MW + $4 de Cengiz et al. con derrames hasta $3), y se reportan para toda la rejilla de W̄ (tabla 4).
Corre las pruebas de robustez de la tabla 7 con W̄ = 0,75.

Uso: python scripts/02_tramos_final.py
Salidas: output/m2_tramos_final.csv (resultados por variante y grupo), m2_tramos_final_wbar.csv (los mismos para cada
W̄ de la rejilla), m2_tramos_final_derrames.csv (cambio por bandas de 0,25 desde el mínimo, con y sin salarios redondos),
m2_tramos_final_cobertura.csv (fracción de los asalariados de 2025 que cubre cada ventana),
m2_tramos_final_perfil.csv (cambio por tramo de la especificación principal, para la figura 3),
m2_tramos_final_deflactor.csv (crecimiento de los salarios altos frente al IPC, para leer esa prueba)
y m2_tramos_sin_salario.csv (asalariados sin salario reportado, por año)
"""
import numpy as np
import pandas as pd

from funciones import MESES, MESES_2026, NORMALES, SALIDA, SMLV, b, cargar, cuantil, ipc_ene_ago, reponderar  # 04, 07, 08 y 09 los usan como m02.*

ANIOS = [*range(2010, 2020), *range(2022, 2027)]
ANCHO, TOPE = 0.05, 4.0
BORDES = np.append(np.arange(0, TOPE + 1e-9, ANCHO), np.inf)
GRUPOS = ("todos", "formal", "informal")
GRID = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)   # rejilla de W̄ de la tabla 4
WBAR = 0.75   # límite del efecto salarial y la elasticidad; main() comprueba que sale del perfil de derrames


def grupos(d: pd.DataFrame) -> dict:
    """Máscara de los asalariados de cada grupo de GRUPOS."""
    return {"todos": b(d["asalariado"]), "formal": b(d["asal_formal"]),
            "informal": b(d["asalariado"]) & b(d["estado"].eq("informal"))}


def tramos(d: pd.DataFrame, factor: float, minimo: float) -> pd.DataFrame:
    """Empleos (y suma de r) por tramo de r = salario × factor / mínimo, por persona en edad de trabajar."""
    d = d[d["mes"].isin(MESES)]
    pet = d["fex"].sum()
    con_salario = d["salario"].notna().to_numpy()
    filas, sin = [], {}
    for g, todos_g in grupos(d).items():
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


def estadisticos(e: pd.DataFrame, pre: pd.DataFrame, cf_crec: dict, crec: dict) -> list[dict]:
    """e: cambio en exceso sobre el contrafactual por tramo; pre: niveles por tramo antes del alza, del mismo grupo."""
    filas = []
    for w in GRID:
        ventana = e["tramo"] < 1 + w
        neto = e.loc[ventana, "cambio"].sum()   # faltantes bajo el mínimo + exceso hasta 1 + W̄
        filas.append({"wbar": w, "neto": neto, "total": e["cambio"].sum(), "arriba": e.loc[~ventana, "cambio"].sum(),
                      "bajo_minimo_antes": pre.loc[pre["tramo"] < 1, "empleos"].sum(),
                      "efecto_salarial": crec[w] - cf_crec[w]})
    return filas


def crecimiento(pre: pd.DataFrame, post: pd.DataFrame) -> dict:
    """Crecimiento del salario medio (en múltiplos del mínimo de t) de los empleos por debajo de 1 + W̄."""
    out = {}
    for w in GRID:
        a, b_ = pre[pre["tramo"] < 1 + w], post[post["tramo"] < 1 + w]
        out[w] = (b_["suma_r"].sum() / b_["empleos"].sum()) / (a["suma_r"].sum() / a["empleos"].sum()) - 1
    return out


def p90_formal(d: pd.DataFrame) -> float:
    """Percentil 90 ponderado del salario de los asalariados formales, febrero–septiembre (deflactor de la tabla 7)."""
    x = d[b(d["asal_formal"]) & d["salario"].notna().to_numpy() & b(d["mes"].isin(MESES))]
    return cuantil(x["salario"].to_numpy(), x["fex"].to_numpy(), 0.9)


def indice_p90(datos: dict) -> dict:
    """Índice encadenado con el crecimiento del percentil 90 del salario formal (2026 con la composición fija), para
    pasarlo a `estimar` en lugar del IPC: estimar solo usa precios[t] / precios[t − 1]."""
    f = {t: p90_formal(datos["2026_cf" if t == 2026 else t]) / p90_formal(datos[t - 1]) for t in [*NORMALES, 2026]}
    p = {t - 1: 1.0 for t in f if t - 1 not in f}   # el comienzo de cada tramo de años seguidos (2010 y 2022)
    for t in sorted(f):
        p[t] = p[t - 1] * f[t]
    return p


def estimar(datos: dict, precios: dict, normales=NORMALES, post: dict | None = None):
    """Estadísticos por evento, grupo y W̄ de la rejilla GRID, con el contrafactual dado.
    precios: índice con el que el salario de t − 1 pasa a precios de t (el IPC de `ipc_ene_ago` o `indice_p90`).
    post: datos del año t de cada evento, si difieren de los del año t como base del evento t + 1 (04 los repondera)."""
    eventos = {t: (t - 1, t) for t in [*normales, 2026]}
    eventos["2026_cf"] = (2025, "2026_cf")
    niveles = {}
    for ev, (a0, a1) in eventos.items():
        t = 2026 if ev == "2026_cf" else ev
        f = precios[t] / precios[t - 1]
        niveles[(ev, "pre")] = tramos(datos[a0], f, SMLV[t])
        niveles[(ev, "post")] = tramos((post or datos)[a1], 1.0, SMLV[t])
    resumen, perfil = [], []
    for g in GRUPOS:
        cambios = {ev: niveles[(ev, "post")].query("grupo == @g")["empleos"].to_numpy()
                   - niveles[(ev, "pre")].query("grupo == @g")["empleos"].to_numpy() for ev in eventos}
        crec = {ev: crecimiento(niveles[(ev, "pre")].query("grupo == @g"), niveles[(ev, "post")].query("grupo == @g"))
                for ev in eventos}
        for ev in eventos:
            otros = [n for n in normales if n != ev]
            cf = np.mean([cambios[n] for n in otros], axis=0)
            cf_crec = {w: np.mean([crec[n][w] for n in otros]) for w in GRID}
            e = pd.DataFrame({"tramo": BORDES[:-1], "cambio": cambios[ev] - cf})
            pre = niveles[(ev, "pre")].query("grupo == @g")
            for fila in estadisticos(e, pre, cf_crec, crec[ev]):
                resumen.append({"evento": str(ev), "grupo": g, **fila})
            perfil.append(e.assign(evento=str(ev), grupo=g, contrafactual=cf, cambio_bruto=cambios[ev]))
    return pd.DataFrame(resumen), pd.concat(perfil, ignore_index=True)


def p_rango(nor: pd.Series, v: float) -> float:
    """p de rango a dos colas: qué tan arriba queda |v| entre los |placebos| (cada año normal como falso 2026)."""
    return (1 + (nor.abs() >= abs(v)).sum()) / (1 + len(nor))


def banda(nor: pd.Series | pd.DataFrame, v):
    """Banda de efectos compatibles, la contraparte de p_rango: los θ con los que |v − θ| no supera al mayor |placebo|.
    Un θ queda fuera de la banda si y solo si p_rango da el mínimo (1/13) bajo θ. Con 12 años normales cubre 12/13.
    nor también puede ser una tabla con una fila por medida y una columna por año normal (v, una Series por medida)."""
    m = nor.abs().max(axis=nor.ndim - 1)
    return v - m, v + m


def contra_normales(cambio: pd.DataFrame) -> pd.DataFrame:
    """cambio: una fila por medida y una columna por evento (los años normales como texto, 2026 y 2026_cf). Resta a cada
    evento el cambio medio de los años normales sin él: cada año normal es un falso 2026 frente a los otros once."""
    nor = [str(n) for n in NORMALES]
    return pd.DataFrame({ev: c - cambio[[n for n in nor if n != ev]].mean(axis=1) for ev, c in cambio.items()})


def efectos(res: pd.DataFrame, grupo: str) -> pd.DataFrame:
    """Por evento, con W̄ = WBAR: efecto sobre el empleo asalariado total, en fracción del b₋₁ de 2026 como en `resumir`
    (el de cada año normal puede ser casi cero e inflar su efecto), y efecto salarial."""
    x = res[(res["grupo"] == grupo) & (res["wbar"] == WBAR)].set_index("evento")
    return pd.DataFrame({"empleo": x["total"] / x["bajo_minimo_antes"]["2026_cf"], "salarial": x["efecto_salarial"]})


def frente_a_placebos(s: pd.Series) -> dict:
    """Una serie por evento (p. ej. la diferencia entre dos zonas): 2026 con composición fija, rango de los años
    normales y p de rango."""
    nor, v = s[[str(n) for n in NORMALES]], s["2026_cf"]
    return {"diferencia": v, "min_normales": nor.min(), "max_normales": nor.max(), "p_rango": p_rango(nor, v)}


def resumir(res: pd.DataFrame, normales, wbar: float, evento: str, variante: str) -> list[dict]:
    """Por grupo: empleo asalariado total (estimación principal), empleo y salario de la ventana 1 + W̄ y elasticidad de
    la ventana. Empleo en fracción de b₋₁ (columna b1, en fracción de la población de 15+); banda simétrica de `banda`;
    p de rango."""
    filas = []
    for g in GRUPOS:
        x = res[(res["grupo"] == g) & (res["wbar"] == wbar)]
        nor = x[x["evento"].isin([str(n) for n in normales])]
        v = x[x["evento"] == evento].iloc[0]
        rango = lambda c: p_rango(nor[c], v[c])
        pct = lambda n: n / v["bajo_minimo_antes"]
        bt, bn = banda(nor["total"], v["total"]), banda(nor["neto"], v["neto"])
        filas.append({"variante": variante, "grupo": g, "wbar": wbar, "normales": len(nor),
                      "empleo_pct": pct(v["total"]), "empleo_pct_bajo": pct(bt[0]),
                      "empleo_pct_alto": pct(bt[1]), "p_empleo": rango("total"),
                      "ventana_pct": pct(v["neto"]), "ventana_pct_bajo": pct(bn[0]),
                      "ventana_pct_alto": pct(bn[1]), "p_ventana": rango("neto"),
                      "efecto_salarial": v["efecto_salarial"], "p_salarial": rango("efecto_salarial"),
                      "salarial_min_normales": nor["efecto_salarial"].min(), "salarial_max_normales": nor["efecto_salarial"].max(),
                      "arriba_min_normales": nor["arriba"].min(), "arriba_max_normales": nor["arriba"].max(),
                      "elasticidad": pct(v["neto"]) / v["efecto_salarial"],
                      "total_asalariados_pp": v["total"], "arriba_pp": v["arriba"], "b1": v["bajo_minimo_antes"]})
    return filas


def derrames(perfil: pd.DataFrame, normales, grupo="todos", evento="2026_cf", ancho=0.25, desde=1.0) -> pd.DataFrame:
    """Cambio del empleo por bandas de `ancho` mínimos desde `desde` (el nuevo mínimo; 08 empieza en 0) hasta el tope (la
    última banda incluye el tramo abierto), 2026 frente al rango de los años normales, en fracción de la población de 15+."""
    p = perfil[(perfil["grupo"] == grupo) & (perfil["tramo"] >= desde - 1e-9)]
    banda = np.minimum(np.floor((p["tramo"] + 1e-9 - desde) / ancho) * ancho + desde, TOPE).round(3)
    t = p.assign(banda=banda).pivot_table(index="banda", columns="evento", values="cambio", aggfunc="sum")
    nor = t[[str(n) for n in normales]]
    out = pd.DataFrame({"cambio_2026": t[evento], "min_normales": nor.min(axis=1), "max_normales": nor.max(axis=1)})
    out["fuera"] = ~out["cambio_2026"].between(out["min_normales"], out["max_normales"])
    return out.reset_index()


def solo(d: pd.DataFrame, quedan) -> pd.DataFrame:
    """d con los asalariados (y los formales) reducidos a los de `quedan`: las variantes de robustez que dejan fuera a
    algunos (salarios redondos, tiempo parcial y, en 04, comercio y alojamiento)."""
    d = d.copy()
    d["asalariado"], d["asal_formal"] = b(d["asalariado"]) & quedan, b(d["asal_formal"]) & quedan
    return d


def sin_redondos(d: pd.DataFrame) -> pd.DataFrame:
    """Sin los asalariados con salario múltiplo de 500.000 pesos, que se apilan y cambian de tramo con el mínimo. Quien gana
    el mínimo del año se queda: el de 2022 fue de un millón justo."""
    # shortcut: los que no reportan salario quedan todos entre los no redondos; mueve las bandas 0,07 pp como mucho
    return solo(d, ~((d["salario"] % 500_000 == 0) & (d["salario"] != d["anio"].map(SMLV))).to_numpy())


def sin_comercio(d: pd.DataFrame) -> pd.DataFrame:
    """Sin los asalariados de comercio (CIIU 45–47) ni de alojamiento y comida (55–56): 04 estima y 07 compara con la misma
    muestra."""
    return solo(d, ~b(d["RAMA2D_R4"].isin([45, 46, 47, 55, 56])))


def superior(d: pd.DataFrame) -> float:
    """Fracción ponderada con educación superior: la autoverificación de `con_composicion_fija` y la de 04."""
    return np.average(b(d["educ"].eq("superior")), weights=d["fex"])


def con_composicion_fija(datos: dict) -> dict:
    """datos con el evento «2026_cf»: 2026 con la composición educativa de 2025."""
    rep = reponderar(pd.concat([datos[2025], datos[2026]], ignore_index=True))
    cf = rep[rep["anio"] == 2026].reset_index(drop=True)
    # Autoverificación: en enero–septiembre, la ventana de `reponderar`, 2026 queda con la fracción con educación superior
    # de 2025 (41,4 % sin reponderar). Si P3042 llegara vacío, reponderar dejaría los pesos igual sin fallar.
    s25, s26 = superior(datos[2025][datos[2025]["mes"].isin(MESES_2026)]), superior(cf)
    assert abs(s26 - s25) < 0.005, f"la composición fija no lleva 2026 a la educación de 2025: {s26:.4f} frente a {s25:.4f}"
    return {**datos, "2026_cf": cf}


def main():
    precios = ipc_ene_ago(ANIOS)
    base = {a: cargar(a) for a in ANIOS}
    datos = con_composicion_fija(base)

    # § 4.2: fracción de los asalariados sin salario reportado (tramos() los reparte entre los tramos)
    sin = pd.Series({str(a): tramos(d, 1.0, 1.0).attrs["sin_salario"] for a, d in datos.items()}, name="sin_salario")
    sin.rename_axis("anio").to_csv(SALIDA / "m2_tramos_sin_salario.csv")

    res, perfil = estimar(datos, precios)
    # Qué parte de los asalariados con salario de 2025 cubre cada ventana (mínimos de 2026, a precios de 2026)
    n = tramos(datos[2025], precios[2026] / precios[2025], SMLV[2026]).query("grupo == 'todos'")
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
    estab = pd.DataFrame([f for w in GRID for f in resumir(res, NORMALES, w, "2026_cf", "estabilidad")])
    filas = resumir(res, NORMALES, WBAR, "2026_cf", "principal")
    filas += resumir(res, NORMALES, WBAR, "2026", "sin composición fija")
    # El percentil 90 del salario formal no depende del mínimo para escoger a quién mide
    p90 = indice_p90(datos)
    r, _ = estimar(datos, p90)
    filas += resumir(r, NORMALES, WBAR, "2026_cf", "deflactor: percentil 90 del salario formal (desvío del plan)")

    r, _ = estimar({k: solo(v, b(v["P6800"] >= 40)) for k, v in datos.items()}, precios)
    filas += resumir(r, NORMALES, WBAR, "2026_cf", "solo tiempo completo")

    # «Sin Bogotá» de la tabla 7 es la variante «resto» de m2_rev_bogota_resumen.csv (04)

    for nombre, nor in (("contrafactual 2011–2019", [*range(2011, 2020)]), ("contrafactual 2023–2025", [2023, 2024, 2025])):
        r, _ = estimar(datos, precios, normales=nor)
        filas += resumir(r, nor, WBAR, "2026_cf", nombre)

    # Para leer la prueba del deflactor: crecimiento de los salarios altos frente al IPC y al alza, por año. 2026 con la
    # composición educativa de 2025, la misma base del deflactor de la tabla 7 y del resto del artículo
    defl = pd.DataFrame([{"anio": t, "ipc": precios[t] / precios[t - 1] - 1, "alza": SMLV[t] / SMLV[t - 1] - 1,
                          "p90_formal": p90[t] / p90[t - 1] - 1}
                         for t in [*NORMALES, 2026]])
    defl.to_csv(SALIDA / "m2_tramos_final_deflactor.csv", index=False)

    final = pd.DataFrame(filas)
    assert (final.loc[final["variante"] == "principal", "normales"] == 12).all()
    final.to_csv(SALIDA / "m2_tramos_final.csv", index=False)
    estab.to_csv(SALIDA / "m2_tramos_final_wbar.csv", index=False)
    der.to_csv(SALIDA / "m2_tramos_final_derrames.csv", index=False)
    cob.to_csv(SALIDA / "m2_tramos_final_cobertura.csv", index=False)
    perfil[perfil["evento"].isin(["2026_cf", *map(str, NORMALES)])].to_csv(SALIDA / "m2_tramos_final_perfil.csv", index=False)

    pd.set_option("display.width", 250, "display.max_rows", 200, "display.max_columns", 30)
    print(f"W̄ = {WBAR}")
    print(cob.round(3).to_string(index=False))
    print(der.assign(**{c: der[c] * 100 for c in ("cambio_2026", "min_normales", "max_normales")}).round(2).to_string(index=False))
    cols = ["efecto_salarial", "p_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto", "p_empleo",
            "ventana_pct", "ventana_pct_bajo", "ventana_pct_alto", "p_ventana", "elasticidad", "total_asalariados_pp",
            "arriba_pp", "arriba_min_normales", "arriba_max_normales"]
    print(estab.set_index(["grupo", "wbar"])[cols].round(3).to_string())
    print(final.set_index(["variante", "grupo"])[cols].round(3).to_string())
    print((defl.set_index("anio") * 100).round(1).to_string())


if __name__ == "__main__":
    main()

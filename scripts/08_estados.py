"""§ 6.3 y § 6.5 del artículo: adónde fueron los empleos (seis estados de la población) y efecto faro en los cuenta
propia (§ 6.1).

Estados: la población de 15 años o más de las 23 ciudades, febrero–septiembre, se reparte en seis estados que suman uno:
asalariado formal y asalariado informal (como en 02), cuenta propia (P6430 = 4), otros ocupados (patrones,
trabajadores sin remuneración y demás), desempleo e inactividad. El efecto de 2026 en cada estado es su cambio frente
a 2025 (2026 con la composición educativa de 2025) menos el cambio medio de los 12 años normales, en fracción de la
población; cada año normal es un falso 2026 frente al promedio de los otros once, y la banda y el p salen de ellos como
en 02. Como los estados suman uno, los efectos suman cero. Se repite en Bogotá y en las otras 22 ciudades, con la
diferencia entre las dos frente a la de los falsos 2026. La fila «ocupados» suma los cuatro estados de ocupados.

Efecto faro: el estimador de 02 con los cuenta propia en lugar de los asalariados y su ingreso laboral (INGLABO) en
lugar del salario; formales son los que cotizan a pensión o están pensionados. Los que no reportan ingreso o reportan
cero (de 2 % a 13 % según el año) se reparten entre los tramos como los asalariados sin salario.

Uso: python scripts/08_estados.py   (después de 02)
Salidas: output/m2_estados.csv (efecto por zona y estado, con banda y p), m2_estados_diferencia.csv (Bogotá menos las
otras 22 ciudades), m2_faro_cuenta_propia.csv (resumen de 02 para los cuenta propia, en cada W̄ de la rejilla) y
m2_faro_cuenta_propia_perfil.csv (cambio de los cuenta propia por bandas de 0,25 mínimos, en fracción de la población)
y m2_faro_acumulacion.csv (acumulación de asalariados informales y cuenta propia en el tramo del nuevo mínimo),
m2_estados_eventos.csv (efecto de cada estado en cada falso 2026, 23 ciudades) y m2_empleos.csv (efectos de la tabla 1
y la predicción de Flórez et al. para febrero–septiembre en número de empleos)
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
ruta = Path(__file__).resolve().parent / "02_tramos_final.py"
spec = importlib.util.spec_from_file_location("m02", ruta)
m02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m02)
b, NOR = m02.b, [str(n) for n in m02.NORMALES]
BOGOTA = 11
OCUPADOS = ["asal_formal", "asal_informal", "cuenta_propia", "otros_ocupados"]


def estados(d: pd.DataFrame) -> pd.Series:
    """Fracción de la población de 15 años o más en cada estado, febrero–septiembre."""
    d = d[b(d["mes"].isin(m02.MESES))]
    asal, ocup = b(d["asalariado"]), b(d["estado"].isin(["formal", "informal"]))
    cp = ocup & b(d["P6430"].eq(4))
    m = {"asal_formal": b(d["asal_formal"]), "asal_informal": asal & b(d["estado"].eq("informal")),
         "cuenta_propia": cp, "otros_ocupados": ocup & ~asal & ~cp,
         "desempleo": b(d["estado"].eq("desempleo")), "inactividad": b(d["estado"].eq("inactividad"))}
    w = d["fex"].to_numpy()
    return pd.Series({k: w[v].sum() / w.sum() for k, v in m.items()})


def efectos(datos: dict) -> pd.DataFrame:
    """Cambio de cada estado en exceso sobre el contrafactual, por evento (filas: estados; columnas: 2026_cf y años
    normales, cada uno frente al promedio de los otros once). Columna «nivel_2025»: niveles antes del alza."""
    niv = {k: estados(v) for k, v in datos.items()}
    assert all(np.isclose(s.sum(), 1) for s in niv.values()), "los estados no suman la población"
    niv = {k: pd.concat([s, pd.Series({"ocupados": s[OCUPADOS].sum()})]) for k, s in niv.items()}   # fila total (RF-07)
    cambio = {str(t): niv[t] - niv[t - 1] for t in m02.NORMALES} | {"2026_cf": niv["2026_cf"] - niv[2025]}
    e = pd.DataFrame({ev: c - pd.concat([cambio[n] for n in NOR if n != ev], axis=1).mean(axis=1)
                      for ev, c in cambio.items()})
    return e.assign(nivel_2025=niv[2025])


def resumen(e: pd.DataFrame, zona: str) -> pd.DataFrame:
    """Efecto de 2026, banda simétrica (efecto ± el mayor |placebo|, como `m02.banda`) y p de rango, por estado."""
    nor, v = e[NOR], e["2026_cf"]
    return pd.DataFrame({"zona": zona, "estado": e.index, "nivel_2025": e["nivel_2025"], "efecto": v,
                         "banda_baja": v - nor.abs().max(axis=1), "banda_alta": v + nor.abs().max(axis=1),
                         "p": [m02.p_rango(nor.loc[k], v[k]) for k in e.index]}).reset_index(drop=True)


def como_cuenta_propia(d: pd.DataFrame) -> pd.DataFrame:
    """Los cuenta propia en el lugar de los asalariados de 02 y su ingreso laboral en el del salario."""
    cp = b(d["estado"].isin(["formal", "informal"])) & b(d["P6430"].eq(4))
    return d.assign(asalariado=cp, asal_formal=cp & b(d["estado"].eq("formal")),
                    salario=d["INGLABO"].where(cp & b(d["INGLABO"].gt(0))))


def main():
    precios = m02.ipc_ene_ago(m02.ANIOS)
    datos = m02.con_composicion_fija({a: m02.cargar(a) for a in m02.ANIOS})

    zonas = {"23 ciudades": efectos(datos),
             "Bogotá": efectos({k: v[v["area"] == BOGOTA] for k, v in datos.items()}),
             "otras 22 ciudades": efectos({k: v[v["area"] != BOGOTA] for k, v in datos.items()})}
    tabla = pd.concat([resumen(e, z) for z, e in zonas.items()], ignore_index=True)
    dif = zonas["Bogotá"] - zonas["otras 22 ciudades"]
    dif = pd.DataFrame({"estado": dif.index, "diferencia": dif["2026_cf"], "min_normales": dif[NOR].min(axis=1),
                        "max_normales": dif[NOR].max(axis=1),
                        "p": [m02.p_rango(dif.loc[k, NOR], dif.loc[k, "2026_cf"]) for k in dif.index]})

    # Autoverificación: los asalariados coinciden con el empleo asalariado total de la tabla 1, y los efectos suman 0
    t1 = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante == 'principal'").set_index("grupo")
    e23 = zonas["23 ciudades"]["2026_cf"]
    assert np.isclose(e23["asal_formal"], t1.loc["formal", "total_asalariados_pp"])
    assert np.isclose(e23["asal_formal"] + e23["asal_informal"], t1.loc["todos", "total_asalariados_pp"])
    assert all(np.isclose(z.drop("ocupados")[["2026_cf", *NOR]].sum(), 0).all() for z in zonas.values())

    # § 6.3, § 7 y § 9 (RF-02): efectos en número de empleos, con la población de 15 años o más de las 23 ciudades en
    # febrero–septiembre de 2025 (promedio mensual). Fracción de b₋₁ × b₋₁ (fracción de la población) × población.
    d25 = datos[2025][b(datos[2025]["mes"].isin(m02.MESES))]
    pob = d25["fex"].sum() / d25["mes"].nunique()
    b1 = t1["total_asalariados_pp"] / t1["empleo_pct"]
    pred = pd.read_csv(SALIDA / "m2_predicciones.csv")
    fl = pred[pred["fuente"].eq("Flórez et al. (2022)") & pred["horizonte"].eq("febrero–septiembre")].squeeze()
    filas_emp = [(g, c, t1.loc[g, c]) for g in m02.GRUPOS for c in ("empleo_pct", "empleo_pct_bajo", "empleo_pct_alto")]
    filas_emp += [("formal", "Flórez et al. (2022), febrero–septiembre, baja", fl["prediccion_baja"]),
                  ("formal", "Flórez et al. (2022), febrero–septiembre, alta", fl["prediccion_alta"])]
    empleos = pd.DataFrame([{"grupo": g, "concepto": c, "fraccion_b1": v, "empleos": v * b1[g] * pob} for g, c, v in filas_emp])
    empleos["poblacion_15_mas"], empleos["b1_empleos"] = pob, empleos["grupo"].map(b1 * pob)

    # Efecto faro en los cuenta propia
    cp = {k: como_cuenta_propia(v) for k, v in datos.items()}
    res, perfil = m02.estimar(cp, precios)
    faro = pd.DataFrame([f for w in m02.GRID for f in m02.resumir(res, m02.NORMALES, w, "2026_cf", "cuenta propia")])
    # Perfil de los cuenta propia en bandas de 0,25 mínimos (la última incluye el tramo abierto desde 4), 2026 frente al
    # rango de los falsos 2026: explica por qué la ventana de hasta 1,25 mínimos no muestra efecto
    p = perfil[perfil["grupo"] == "todos"]
    t = p.assign(banda=np.minimum(np.floor((p["tramo"] + 1e-9) / 0.25) * 0.25, m02.TOPE).round(2)).pivot_table(
        index="banda", columns="evento", values="cambio", aggfunc="sum")
    der = pd.DataFrame({"cambio_2026": t["2026_cf"], "min_normales": t[NOR].min(axis=1), "max_normales": t[NOR].max(axis=1)})
    der["fuera"] = ~der["cambio_2026"].between(der["min_normales"], der["max_normales"])
    der = der.reset_index()
    # Firma del efecto faro (§ 6.1): acumulación en el tramo del nuevo mínimo, [0,95; 1,05) mínimos, frente a los falsos
    # 2026. Los asalariados informales salen del perfil de 02; abajo, las dos bandas de los cuenta propia que cita § 6.1
    asal = pd.read_csv(SALIDA / "m2_tramos_final_perfil.csv")

    def acumulacion(pf, grupo, desde, hasta, quien):
        x = pf[(pf["grupo"] == grupo) & (pf["tramo"] >= desde - 1e-9) & (pf["tramo"] < hasta - 1e-9)]
        s = x.groupby(x["evento"].astype(str))["cambio"].sum()
        nor, v = s[NOR], s["2026_cf"]
        return {"quien": quien, "desde": desde, "hasta": hasta, "efecto_pp": v, "min_placebos": nor.min(),
                "max_placebos": nor.max(), "p": m02.p_rango(nor, v)}
    acum = pd.DataFrame([acumulacion(asal, "informal", 0.95, 1.05, "asalariados informales"),
                         acumulacion(perfil, "todos", 0.95, 1.05, "cuenta propia"),
                         acumulacion(perfil, "informal", 0.95, 1.05, "cuenta propia que no cotizan"),
                         acumulacion(perfil, "todos", 0.0, 0.5, "cuenta propia"),
                         acumulacion(perfil, "todos", 1.25, 1.75, "cuenta propia")])
    # Prueba del deflactor de § 6.6: crecimiento del percentil 90 del salario de los asalariados formales en lugar del
    # IPC. estimar solo usa precios[t] / precios[t − 1], así que basta un índice encadenado con ese crecimiento.
    f = {t: m02.p90_formal(datos["2026_cf" if t == 2026 else t]) / m02.p90_formal(datos[t - 1]) for t in [*m02.NORMALES, 2026]}
    p90 = {2010: 1.0, 2022: 1.0}
    for t in sorted(f):
        p90[t] = p90[t - 1] * f[t]
    r, _ = m02.estimar(datos, p90)   # con los asalariados reproduce la variante del percentil 90 de la tabla 7
    t7 = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante.str.startswith('deflactor') and grupo == 'todos'")
    assert np.isclose(m02.efectos(r, "todos").loc["2026_cf", "salarial"], t7["efecto_salarial"].iloc[0])
    r, _ = m02.estimar(cp, p90)
    faro = pd.concat([faro, pd.DataFrame(m02.resumir(r, m02.NORMALES, m02.WBAR, "2026_cf",
                                                     "cuenta propia, deflactor: percentil 90 del salario formal"))],
                     ignore_index=True)
    n = m02.tramos(cp[2025], precios[2026] / precios[2025], m02.SMLV[2026]).query("grupo == 'todos'")
    faro["bajo_nuevo_minimo_2025"] = n.loc[n["tramo"] < 1, "empleos"].sum() / n["empleos"].sum()
    # el empleo total de los cuenta propia es la fila de los estados
    assert np.isclose(faro.query("grupo == 'todos'")["total_asalariados_pp"].iloc[0], e23["cuenta_propia"])

    tabla.to_csv(SALIDA / "m2_estados.csv", index=False)
    # § 5.3 (RF-11): cada año normal como falso 2026, para comparar con 2014 y 2018, también electorales
    zonas["23 ciudades"].drop(columns="nivel_2025").rename_axis("estado").to_csv(SALIDA / "m2_estados_eventos.csv")
    empleos.to_csv(SALIDA / "m2_empleos.csv", index=False)
    dif.to_csv(SALIDA / "m2_estados_diferencia.csv", index=False)
    faro.to_csv(SALIDA / "m2_faro_cuenta_propia.csv", index=False)
    der.to_csv(SALIDA / "m2_faro_cuenta_propia_perfil.csv", index=False)
    acum.to_csv(SALIDA / "m2_faro_acumulacion.csv", index=False)

    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 100)
    pp = ["nivel_2025", "efecto", "banda_baja", "banda_alta"]
    print(tabla.assign(**{c: tabla[c] * 100 for c in pp}).round(3).to_string(index=False))
    print(dif.assign(**{c: dif[c] * 100 for c in ("diferencia", "min_normales", "max_normales")}).round(3).to_string(index=False))
    cols = ["variante", "grupo", "wbar", "efecto_salarial", "p_salarial", "salarial_min_normales", "salarial_max_normales",
            "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto", "p_empleo", "elasticidad", "bajo_nuevo_minimo_2025"]
    print(faro[cols].round(3).to_string(index=False))
    print(der.assign(**{c: der[c] * 100 for c in ("cambio_2026", "min_normales", "max_normales")}).round(2).to_string(index=False))
    print(acum.assign(**{c: acum[c] * 100 for c in ("efecto_pp", "min_placebos", "max_placebos")}).round(2).to_string(index=False))
    print(empleos.round(4).to_string(index=False))
    print(zonas["23 ciudades"].loc[["cuenta_propia", "ocupados"], [*NOR, "2026_cf"]].mul(100).round(2).to_string())


if __name__ == "__main__":
    main()

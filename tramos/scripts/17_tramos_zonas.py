"""El análisis por tramos fuera de las 23 ciudades: las demás cabeceras y la zona rural, frente a las 23 ciudades.

Especificación principal de 13 (W̄ = 0,5, IPC, composición educativa de 2025 en 2026, los 12 años normales como
falsos 2026), con el departamento en lugar del área para fijar la composición educativa. Por zona:
- los estadísticos de 13: efecto salarial, efecto sobre el empleo y su banda, elasticidad;
- la regla de W̄ del plan aplicada a la zona, para ver si la ventana de 1,5 mínimos basta fuera de las ciudades;
- la diferencia con las 23 ciudades y su posición entre esa misma diferencia en los 12 años normales (como Bogotá en 15);
- la mordida del mínimo en 2025: razón mínimo / mediana y fracción de asalariados bajo el mínimo.
Las otras cabeceras usan solo los departamentos que la encuesta cubre todos los años: las capitales de Arauca, Casanare,
Putumayo y la Amazonía entran en 2014 y moverían el año normal 2014. La zona rural tiene los mismos 24 departamentos
todos los años.

Uso: python tramos/scripts/17_tramos_zonas.py
Salidas: output/m2_zonas.csv (estadísticos por zona y grupo), m2_zonas_diferencias.csv (zona − 23 ciudades),
m2_zonas_regla.csv (regla de W̄ por zona), m2_zonas_muestra.csv (asalariados con salario por año y mordida de 2025)
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # comun.py, en la raíz de analisis/micro
from comun import SMLV, ZONAS, b, cargar  # noqa: E402

ruta = Path(__file__).resolve().parent / "13_tramos_final.py"
spec = importlib.util.spec_from_file_location("m13", ruta)
m13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m13)
m11, WBAR, NOR = m13.m11, 0.5, m13.NORMALES


def efectos(res: pd.DataFrame, grupo: str) -> pd.DataFrame:
    x = res[(res["grupo"] == grupo) & (res["wbar"] == WBAR)].set_index("evento")
    return pd.DataFrame({"empleo": x["neto"] / x["bajo_minimo_antes"], "salarial": x["efecto_salarial"]})


def mediana(s: np.ndarray, w: np.ndarray) -> float:
    o = np.argsort(s)
    return float(s[o][np.searchsorted(np.cumsum(w[o]), w.sum() / 2)])


def main():
    p = m11.ipc()
    precios = {a: p.loc[(a, slice(1, 5))].mean() for a in m11.ANIOS}
    filas, reglas, muestra, ef = [], [], [], {}
    for zona in ZONAS:
        base = {a: cargar(a, zona) for a in m11.ANIOS}
        if zona == "otras_cabeceras":
            siempre = set.intersection(*(set(v["area"]) for v in base.values()))
            base = {a: v[v["area"].isin(siempre)].reset_index(drop=True) for a, v in base.items()}
        for a, v in base.items():
            m = b(v["asalariado"]) & v["salario"].notna().to_numpy() & b(v["mes"].isin(m11.MESES))
            fila = {"zona": zona, "anio": a, "asalariados_con_salario": int(m.sum()), "unidades_geograficas": v["area"].nunique()}
            if a == 2025:
                s, w = v.loc[m, "salario"].to_numpy(), v.loc[m, "fex"].to_numpy()
                fila |= {"razon_minimo_mediana": SMLV[2025] / mediana(s, w), "bajo_minimo": w[s < SMLV[2025]].sum() / w.sum()}
            muestra.append(fila)
        res, _ = m13.estimar(m13.con_composicion_fija(base), precios)
        filas += m13.resumir(res, NOR, WBAR, "2026_cf", zona)
        wbar, tab = m13.regla_wbar(res, NOR)
        reglas.append(tab.assign(zona=zona, elegido=tab["wbar"] == wbar))
        if wbar != WBAR:
            filas += m13.resumir(res, NOR, wbar, "2026_cf", f"{zona} (W̄ de su regla)")
        for g in m13.GRUPOS:
            ef[(zona, g)] = efectos(res, g)
        print(zona, "listo", flush=True)

    final = pd.DataFrame(filas)
    # Autoverificación: las 23 ciudades reproducen la especificación principal de 13
    ref = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante == 'principal'").set_index("grupo")
    c = final[final["variante"] == "23_ciudades"].set_index("grupo")
    assert np.allclose(c[["efecto_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto"]],
                       ref.loc[c.index, ["efecto_salarial", "empleo_pct", "empleo_pct_bajo", "empleo_pct_alto"]]), "no reproduce 13"

    dif = []
    for zona in ZONAS[1:]:
        for g in m13.GRUPOS:
            for medida in ("empleo", "salarial"):
                d = ef[(zona, g)][medida] - ef[("23_ciudades", g)][medida]
                nor, v = d[[str(n) for n in NOR]], d["2026_cf"]
                dif.append({"zona": zona, "grupo": g, "medida": medida, "zona_2026": ef[(zona, g)][medida]["2026_cf"],
                            "ciudades_2026": ef[("23_ciudades", g)][medida]["2026_cf"], "diferencia": v,
                            "min_normales": nor.min(), "max_normales": nor.max(),
                            "p_rango": (1 + (nor.abs() >= abs(v)).sum()) / (1 + len(nor))})
    dif, reglas, muestra = pd.DataFrame(dif), pd.concat(reglas, ignore_index=True), pd.DataFrame(muestra)

    final.to_csv(SALIDA / "m2_zonas.csv", index=False)
    dif.to_csv(SALIDA / "m2_zonas_diferencias.csv", index=False)
    reglas.to_csv(SALIDA / "m2_zonas_regla.csv", index=False)
    muestra.to_csv(SALIDA / "m2_zonas_muestra.csv", index=False)

    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(muestra.pivot(index="anio", columns="zona", values="asalariados_con_salario").to_string())
    print(muestra.dropna(subset=["razon_minimo_mediana"])[["zona", "razon_minimo_mediana", "bajo_minimo"]].round(3).to_string(index=False))
    print((reglas.set_index(["zona", "wbar"])[["min", "max", "arriba_2026"]] * 100).round(2).join(reglas.set_index(["zona", "wbar"])["elegido"]).to_string())
    cols = ["efecto_salarial", "p_salarial", "salarial_min_normales", "salarial_max_normales", "empleo_pct", "empleo_pct_bajo",
            "empleo_pct_alto", "p_empleo", "elasticidad", "elasticidad_bajo", "elasticidad_alto"]
    print(final.set_index(["variante", "grupo"])[cols].round(3).to_string())
    print(dif.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

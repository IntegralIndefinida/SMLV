"""Los antecedentes del resultado de los informales, la medida de la mordida y la jornada legal.

1. El efecto de cada año normal frente a los otros once (los falsos 2026), la correlación entre años seguidos y con qué
   frecuencia, con esa correlación, 2026 saldría como el más extremo sin ningún efecto (1/13 con años intercambiables).
2. Las 22 ciudades sin Bogotá con solo 2023–2025 como contrafactual.
3. Las 22 ciudades separadas por mordida con tres medidas; la tabla A5 usa la primera.
4. La jornada legal media de febrero–septiembre frente a las horas de los formales.

Uso: python scripts/12_antecedentes_mordida.py   (después de 01, 02 y 04)
Salidas: output/m2_falsos_2026.csv, output/m2_falsos_2026_autocorrelacion.csv, output/m2_contrafactual_reciente.csv,
output/m2_mordida_area.csv, output/m2_mordida_medidas.csv, output/m2_jornada.csv, output/m2_cobertura.csv
"""
import importlib

import numpy as np
import pandas as pd

import funciones as f
from funciones import SALIDA, b

m02 = importlib.import_module("02_tramos_final")
m11 = importlib.import_module("11_educacion_trayectoria")
NOR, CF = m02.NORMALES, "2026_cf"
RECIENTES = [2023, 2024, 2025]
SEC = "secundaria o menos"
# Ley 2101 de 2021, art. 3: jornada máxima semanal antes y después del 15 de julio de cada año
JORNADA = {2022: (48, 48), 2023: (48, 47), 2024: (47, 46), 2025: (46, 44), 2026: (44, 42)}


def efecto(c: dict, ev, normales: list) -> float:
    return c[ev] - np.mean([c[n] for n in normales if n != ev])


def razon(c: dict, ev, normales: list) -> float:
    return abs(efecto(c, ev, normales)) / max(abs(efecto(c, n, normales)) for n in normales)


def falso_extremo(rho: float, n: int = 200_000) -> float:
    """Fracción de simulaciones sin efecto en que 2026 queda como el más extremo, con choques normales y correlación
    rho^(años de distancia)."""
    anios = np.array([*NOR, 2026])
    corr = np.where(anios[:, None] == anios, 1.0, float(rho) ** np.abs(anios[:, None] - anios))
    z = np.random.default_rng(0).standard_normal((n, len(anios))) @ np.linalg.cholesky(corr).T
    nor, v = z[:, :-1], z[:, -1]
    falsos = nor - (nor.sum(1, keepdims=True) - nor) / (len(NOR) - 1)
    return float(np.mean(np.abs(v - nor.mean(1)) > np.abs(falsos).max(1)))


def main():
    precios = f.ipc_ene_ago(m02.ANIOS)
    nacional = m02.con_composicion_fija({a: f.cargar(a) for a in m02.ANIOS})
    resto = [a for a in f.AREAS_23 if a != 11]   # sin Bogotá

    def en(areas):
        return {a: d[d["area"].astype(int).isin(areas)] for a, d in nacional.items()}

    def cambios(datos, g):
        """Cambio de cada evento por parte, como fracción de b₋₁ de 2026."""
        n = m02.tramos(datos[2025], precios[2026] / precios[2025], f.SMLV[2026])
        b1 = n.loc[(n["grupo"] == g) & (n["tramo"] < 1), "empleos"].sum()
        c = {ev: m11.partes(*(datos[a] for a in m11.par(ev)), g) for ev in m11.EVENTOS}
        return {p: {ev: c[ev][p] / b1 for ev in c} for p in ("total", SEC)}

    falsos, auto, reciente = [], [], []
    for zona, datos in {"23 ciudades": nacional, "sin Bogotá": en(resto)}.items():
        for g in m02.GRUPOS:
            c = cambios(datos, g)
            e = [efecto(c["total"], n, NOR) for n in NOR]
            falsos += [{"zona": zona, "grupo": g, "anio": n, "efecto_pct": x} for n, x in zip(NOR, e)]
            seguidos = [(x, y) for n, x, y in zip(NOR, e, e[1:]) if n != 2019]   # 2019 y 2023 no son seguidos
            auto.append({"zona": zona, "grupo": g, "pares": len(seguidos), "correlacion": np.corrcoef(*zip(*seguidos))[0, 1]})
            reciente += [{"zona": zona, "grupo": g, "parte": p, "composicion_2026": comp, "contrafactual": k,
                          "efecto_pct": efecto(x, ev, v), "razon": razon(x, ev, v)}
                         for p, x in c.items() for ev, comp in ((CF, "fija en 2025"), (2026, "sin fijar"))
                         for k, v in (("12 años", NOR), ("2023-2025", RECIENTES))]
    falsos, auto, reciente = map(pd.DataFrame, (falsos, auto, reciente))
    rho = auto.set_index(["zona", "grupo"]).loc[("23 ciudades", "todos"), "correlacion"]
    cobertura = pd.DataFrame([{"correlacion": r, "falso_extremo": falso_extremo(r)} for r in (0.0, rho)])
    publicado = pd.read_csv(SALIDA / "m2_rev_bogota_resumen.csv").query("variante == 'resto'").set_index("grupo")["empleo_pct"]
    r = reciente.query("zona == 'sin Bogotá' and parte == 'total' and composicion_2026 == 'fija en 2025' and contrafactual == '12 años'")
    assert np.allclose(r["efecto_pct"], publicado[r["grupo"]]), "no reproduce la tabla 6"

    d = nacional[2025]
    d = d[d["mes"].isin(f.MESES) & b(d["asalariado"]) & d["salario"].notna()]

    def kaitz(x):
        return f.SMLV[2025] / m02.cuantil(x["salario"].to_numpy(), x["fex"].to_numpy(), 0.5)
    area = pd.DataFrame([{"area": a, "minimo_mediana_formal": kaitz(x[b(x["asal_formal"])]), "minimo_mediana_todos": kaitz(x),
                          "bajo_minimo": np.average(x["salario"] < f.SMLV[2025], weights=x["fex"])}
                         for a, x in d.groupby(d["area"].astype(int))]).set_index("area")
    k = area.loc[resto]
    # 0,995: las medianas son salarios redondos, a unos pesos del mínimo
    alta = {"minimo_mediana_formal": k["minimo_mediana_formal"] >= 0.85, "minimo_mediana_todos": k["minimo_mediana_todos"] >= 0.995,
            "bajo_minimo": k["bajo_minimo"].rank() > 11}
    filas = []
    for medida, m in alta.items():
        for lado, quien in (("baja", ~m), ("alta", m)):
            datos = en(k.index[quien])
            for g in m02.GRUPOS:
                x = cambios(datos, g)["total"]
                filas += [{"medida": medida, "mordida": lado, "ciudades": int(quien.sum()), "grupo": g, "composicion_2026": comp,
                           "efecto_pct": efecto(x, ev, NOR), "razon": razon(x, ev, NOR)}
                          for ev, comp in ((CF, "fija en 2025"), (2026, "sin fijar"))]
    medidas = pd.DataFrame(filas)

    horas = pd.read_csv(SALIDA / "m2_series_niveles.csv").query("indicador == 'horas_formal'").set_index(["anio", "variante"])["valor"]
    j = pd.DataFrame({"jornada_legal": {a: (5.5 * x + 2.5 * y) / 8 for a, (x, y) in JORNADA.items()},
                      "horas_formales": {a: horas[a, "composicion_fija" if a == 2026 else "original"] for a in JORNADA}})
    j = j.join(j.diff(), rsuffix="_cambio").rename_axis("anio").reset_index()

    for nombre, x in (("falsos_2026", falsos), ("falsos_2026_autocorrelacion", auto), ("contrafactual_reciente", reciente),
                      ("mordida_area", area.reset_index()), ("mordida_medidas", medidas), ("jornada", j),
                      ("cobertura", cobertura)):
        x.to_csv(SALIDA / f"m2_{nombre}.csv", index=False)
        print(nombre, "\n", x.round(3).to_string(index=False), "\n")


if __name__ == "__main__":
    main()

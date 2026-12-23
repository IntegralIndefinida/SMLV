"""De dónde sale el efecto sobre el empleo asalariado: por nivel educativo y por meses de la ventana, y la elasticidad al
salario propio con la definición de Cengiz et al. (2019).

El efecto por nivel educativo separa el cambio de los empleos por persona de 15 años o más en lo que cambia dentro de
cada nivel (superior; secundaria o menos) y lo que cambia la composición. Con la educación de 2026 fija en la de 2025, la
parte de composición no es cero: en los años normales la educación sigue subiendo, y ese aumento está en el contrafactual.

La banda de la elasticidad aplica al cociente la regla de los falsos 2026: los θ con los que |empleo − θ × salario| de 2026
no supera al del mayor año normal. Con el percentil 90 como deflactor algún año normal tiene un efecto salarial parecido al
de 2026: la banda es más ancha y, en los informales, no tiene fin (queda vacía).

Uso: python scripts/11_educacion_trayectoria.py   (después de 02)
Salidas: output/m2_educacion.csv, output/m2_educacion_expuestos.csv, output/m2_trayectoria.csv, output/m2_elasticidad_cengiz.csv
"""
import importlib

import numpy as np
import pandas as pd

import funciones as f
from funciones import SALIDA, b

m02 = importlib.import_module("02_tramos_final")
NOR, CF = m02.NORMALES, "2026_cf"
EVENTOS = [*NOR, 2026, CF]
TOPE = 1 + m02.WBAR
BIMESTRES = {"feb-mar": (2, 3), "abr-may": (4, 5), "jun-jul": (6, 7), "ago-sep": (8, 9)}


def par(ev):
    return (2025, ev) if ev == CF else (ev - 1, ev)


def efecto(c: dict, ev=CF) -> float:
    """Cambio del evento menos el cambio medio de los años normales sin él, la regla de los falsos 2026 de 02."""
    return c[ev] - np.mean([c[n] for n in NOR if n != ev])


def razon(c: dict, ev=CF) -> float:
    return abs(efecto(c, ev)) / max(abs(efecto(c, n)) for n in NOR)


def banda_elasticidad(e: dict, w: dict) -> tuple:
    """e y w: efecto sobre el empleo y salarial de cada año normal y de 2026 (CF). Sin banda si llega al borde de la rejilla."""
    t = np.linspace(-20, 20, 400_001)   # shortcut: rejilla de 0,0001; el texto da dos decimales
    mayor = np.max([np.abs(e[n] - t * w[n]) for n in NOR], axis=0)
    dentro = t[np.abs(e[CF] - t * w[CF]) <= mayor]
    return (np.nan, np.nan) if dentro[0] == t[0] or dentro[-1] == t[-1] else (dentro[0], dentro[-1])


def es(d: pd.DataFrame, g: str) -> np.ndarray:
    return {"todos": b(d["asalariado"]), "formal": b(d["asal_formal"]),
            "informal": b(d["asalariado"]) & b(d["estado"].eq("informal"))}[g]


def partes(d0: pd.DataFrame, d1: pd.DataFrame, g: str) -> dict:
    """Cambio de los empleos por persona de 15+ entre d0 y d1: dentro de cada nivel (con su peso medio) y composición."""
    def celdas(d):
        d = d[d["mes"].isin(f.MESES)]
        w, s, y = d["fex"].to_numpy(float), b(d["educ"].eq("superior")), es(d, g)
        return {k: (w[s == k].sum() / w.sum(), w[(s == k) & y].sum() / w[s == k].sum()) for k in (True, False)}
    p, q = celdas(d0), celdas(d1)
    r = {("superior" if k else "secundaria o menos"): (p[k][0] + q[k][0]) / 2 * (q[k][1] - p[k][1]) for k in (True, False)}
    r["composicion"] = sum((q[k][0] - p[k][0]) * (p[k][1] + q[k][1]) / 2 for k in (True, False))
    return {**r, "total": sum(r.values())}


def main():
    precios = f.ipc_ene_ago(m02.ANIOS)
    nacional = m02.con_composicion_fija({a: f.cargar(a) for a in m02.ANIOS})
    # Bogotá es el área 11; la composición ya está fija dentro de cada área, así que se puede separar después
    zonas = {"23 ciudades": nacional, "sin Bogotá": {a: d[d["area"].astype(int) != 11] for a, d in nacional.items()}}
    t1 = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante == 'principal'").set_index("grupo")
    resto = pd.read_csv(SALIDA / "m2_rev_bogota_resumen.csv").query("variante == 'resto'").set_index("grupo")
    publicado = {"23 ciudades": t1, "sin Bogotá": resto}

    filas = []
    for zona, datos in zonas.items():
        for g in m02.GRUPOS:
            b1 = publicado[zona].loc[g, "b1"]
            c = {ev: partes(*(datos[a] for a in par(ev)), g) for ev in EVENTOS}
            for ev, comp in ((CF, "fija en 2025"), (2026, "sin fijar")):
                filas += [{"zona": zona, "grupo": g, "composicion_2026": comp, "parte": h, "efecto_pct": efecto(x, ev) / b1,
                           "razon": razon(x, ev)} for h in c[CF] for x in [{e: c[e][h] for e in EVENTOS}]]
            # la suma de las partes es el efecto que publican las tablas 1 y 6
            assert np.isclose(efecto({e: c[e]["total"] for e in EVENTOS}) / b1, publicado[zona].loc[g, "empleo_pct"])
    educ = pd.DataFrame(filas)
    educ.to_csv(SALIDA / "m2_educacion.csv", index=False)

    filas = []
    for nivel, quedan in (("superior", True), ("secundaria o menos", False)):
        d = nacional[2025]
        n = m02.tramos(m02.solo(d, b(d["educ"].eq("superior")) == quedan), precios[2026] / precios[2025], f.SMLV[2026])
        n = n[n["grupo"] == "formal"]
        filas.append({"nivel": nivel, "formales_bajo_nuevo_minimo_2025": n.loc[n["tramo"] < 1, "empleos"].sum() / n["empleos"].sum()})
    exp = pd.DataFrame(filas)
    exp.to_csv(SALIDA / "m2_educacion_expuestos.csv", index=False)

    def tasas(meses, g):
        def t(d):
            d = d[d["mes"].isin(meses)]
            return d.loc[es(d, g), "fex"].sum() / d["fex"].sum()
        return {ev: t(nacional[par(ev)[1]]) - t(nacional[par(ev)[0]]) for ev in EVENTOS}
    filas = []
    for g in m02.GRUPOS:
        c = {k: tasas(v, g) for k, v in BIMESTRES.items()}
        ini, fin = tasas((2, 3, 4, 5), g), tasas((6, 7, 8, 9), g)
        c["jun-sep menos feb-may"] = {ev: fin[ev] - ini[ev] for ev in EVENTOS}
        filas += [{"grupo": g, "meses": k, "efecto_pct": efecto(x) / t1.loc[g, "b1"], "razon": razon(x)} for k, x in c.items()]
    tray = pd.DataFrame(filas)
    tray.to_csv(SALIDA / "m2_trayectoria.csv", index=False)

    # Cengiz et al. (2019, ec. 2): el salario medio de los empleos bajo el nuevo mínimo, w₋₁ = wb₋₁/b₋₁, pasa a
    # (wb₋₁ + Δwb)/(b₋₁ + Δe), con Δwb y Δe de la ventana. El efecto salarial de 02 es el de todos los empleos de la ventana.
    filas = []
    for deflactor, p in (("IPC", precios), ("percentil 90 formal", m02.indice_p90(nacional))):
        niv = {}
        for ev in EVENTOS:
            t = 2026 if ev == CF else ev
            a0, a1 = par(ev)
            niv[ev] = m02.tramos(nacional[a0], p[t] / p[t - 1], f.SMLV[t]), m02.tramos(nacional[a1], 1.0, f.SMLV[t])
        for g in m02.GRUPOS:
            def suma(ev, i, col, tope):
                x = niv[ev][i]
                return x.loc[(x["grupo"] == g) & (x["tramo"] < tope), col].sum()
            de, dwb = ({ev: suma(ev, 1, col, TOPE) - suma(ev, 0, col, TOPE) for ev in EVENTOS} for col in ("empleos", "suma_r"))
            # el efecto de cada año normal, también con el b₋₁ y el wb₋₁ de 2026, como `efectos` en 02
            e, wb = ({ev: efecto(x, ev) / suma(CF, 0, col, 1) for ev in EVENTOS} for x, col in ((de, "empleos"), (dwb, "suma_r")))
            if deflactor == "IPC":
                assert np.isclose(e[CF], t1.loc[g, "ventana_pct"])
            w = {ev: (wb[ev] - e[ev]) / (1 + e[ev]) for ev in EVENTOS}
            baja, alta = banda_elasticidad(e, w)
            filas.append({"deflactor": deflactor, "grupo": g, "ventana_pct": e[CF], "salario_bajo_nuevo_minimo": w[CF],
                          "elasticidad": e[CF] / w[CF], "elasticidad_baja": baja, "elasticidad_alta": alta})
    ela = pd.DataFrame(filas)
    ela.to_csv(SALIDA / "m2_elasticidad_cengiz.csv", index=False)

    for x in (educ, exp, tray, ela):
        print(x.round(3).to_string(index=False), "\n")


if __name__ == "__main__":
    main()

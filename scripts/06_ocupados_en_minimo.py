"""§ 1 del artículo: qué parte de los ocupados del país gana el salario mínimo; y § 6.1.1: cuántos informales lo ganan.

Ocupados de 15 años o más de todo el país (las 23 ciudades, las demás cabeceras y la zona rural), febrero–septiembre,
porque la encuesta pregunta el ingreso del mes anterior. Gana el mínimo quien tiene un
ingreso laboral (INGLABO) entre 95 % y 105 % del mínimo de su año; los que no reportan ingreso se reparten como los
que sí, salvo los familiares sin remuneración (P6430 = 6), que no tienen ingreso y cuentan como que no ganan el mínimo.

Los informales (ocupados que no cotizan a pensión ni están pensionados) van en dos periodos: enero–marzo, el que usa Anif
según la prensa, y febrero–septiembre, el del artículo.

Uso: python scripts/06_ocupados_en_minimo.py
Salidas: output/m2_ocupados_en_minimo.csv (año, ocupados en millones, fracción que gana el mínimo, sin ingreso),
output/m2_informales_en_minimo.csv (miles de informales que ganan el mínimo, por año y periodo)
"""
import numpy as np
import pandas as pd

from funciones import MESES, SALIDA, SMLV, TOL, ZONAS, b, cargar


def pais(a: int) -> pd.DataFrame:
    zonas = [cargar(a, z) for z in ZONAS]
    assert all(len(z) for z in zonas), f"alguna zona de {a} quedó vacía"
    return pd.concat(zonas, ignore_index=True)


def gana_minimo(d: pd.DataFrame, a: int) -> np.ndarray:
    return d["INGLABO"].between((1 - TOL) * SMLV[a], (1 + TOL) * SMLV[a]).to_numpy()


def fila(d: pd.DataFrame, a: int) -> dict:
    d = d[b(d["estado"].isin(["formal", "informal"])) & b(d["mes"].isin(MESES))]
    con = (d["INGLABO"].notna() | d["P6430"].eq(6)).to_numpy()
    gana = gana_minimo(d, a)
    w = d["fex"].to_numpy()
    return {"anio": a, "ocupados_millones": w.sum() / d["mes"].nunique() / 1e6,
            "gana_minimo": np.average(gana[con], weights=w[con]), "sin_ingreso": 1 - np.average(con, weights=w)}


def main():
    datos = {a: pais(a) for a in (2025, 2026)}
    t = pd.DataFrame([fila(d, a) for a, d in datos.items()])
    t.to_csv(SALIDA / "m2_ocupados_en_minimo.csv", index=False)
    i = pd.DataFrame([{"anio": a, "periodo": p, "informales_en_minimo_miles":
                       d.loc[b(d["estado"].eq("informal")) & b(d["mes"].isin(m)) & gana_minimo(d, a), "fex"].sum() / len(m) / 1e3}
                      for a, d in datos.items() for p, m in (("enero-marzo", (1, 2, 3)), ("febrero-septiembre", MESES))])
    i.to_csv(SALIDA / "m2_informales_en_minimo.csv", index=False)
    print(t.round(3).to_string(index=False), "\n", i.round(1).to_string(index=False))


if __name__ == "__main__":
    main()

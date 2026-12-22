"""§ 1 del artículo: qué parte de los ocupados del país gana el salario mínimo.

Ocupados de 15 años o más de todo el país (las 23 ciudades, las demás cabeceras y la zona rural), febrero–septiembre,
porque la encuesta pregunta el ingreso del mes anterior. Gana el mínimo quien tiene un
ingreso laboral (INGLABO) entre 95 % y 105 % del mínimo de su año; los que no reportan ingreso se reparten como los
que sí, salvo los familiares sin remuneración (P6430 = 6), que no tienen ingreso y cuentan como que no ganan el mínimo.

Uso: python scripts/06_ocupados_en_minimo.py
Salida: output/m2_ocupados_en_minimo.csv (año, ocupados en millones, fracción que gana el mínimo, sin ingreso)
"""
import numpy as np
import pandas as pd

from funciones import MESES, SALIDA, SMLV, TOL, ZONAS, b, cargar


def fila(a: int) -> dict:
    zonas = [cargar(a, z) for z in ZONAS]
    assert all(len(z) for z in zonas), f"alguna zona de {a} quedó vacía"
    d = pd.concat(zonas, ignore_index=True)
    d = d[b(d["estado"].isin(["formal", "informal"])) & b(d["mes"].isin(MESES))]
    con = (d["INGLABO"].notna() | d["P6430"].eq(6)).to_numpy()
    gana = d["INGLABO"].between((1 - TOL) * SMLV[a], (1 + TOL) * SMLV[a]).to_numpy()
    w = d["fex"].to_numpy()
    return {"anio": a, "ocupados_millones": w.sum() / d["mes"].nunique() / 1e6,
            "gana_minimo": np.average(gana[con], weights=w[con]), "sin_ingreso": 1 - np.average(con, weights=w)}


def main():
    t = pd.DataFrame([fila(a) for a in (2025, 2026)])
    t.to_csv(SALIDA / "m2_ocupados_en_minimo.csv", index=False)
    print(t.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

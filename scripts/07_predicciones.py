"""§ 6.8 del artículo: qué elasticidades previas del empleo al mínimo caben en la banda del empleo formal, y la mordida
del alza de 2026 frente a la de otras alzas estudiadas.

Cada fuente da una elasticidad del empleo al mínimo real, ε (positiva = pérdida). Se aplica al exceso del alza real de
2026 sobre la de un año normal, d = ln(1 + alza real de 2026) − media de ln(1 + alza real) en los 12 años normales, con
el IPC de enero–agosto de 02. Si ε se refiere a todo el empleo formal E, la predicción en fracción de b₋₁ (los empleos
formales bajo el nuevo mínimo antes del alza) es −ε·d·E/b₋₁; si se refiere a los empleos del mínimo, −ε·d. E es el
empleo asalariado formal sin los empleados del gobierno, porque las fuentes miden empleo en firmas privadas. La
elasticidad máxima compatible es la que deja la predicción en la cota inferior de la banda de 02 (empleo asalariado
formal, especificación principal). Aproximación de primer orden, como las elasticidades de las fuentes.

Mordida: mínimo de 2026 sobre la mediana del salario de 2025 llevado a precios de 2026 (la r de 02), como el «nuevo
mínimo sobre la mediana al momento del alza» de Cengiz et al. (2019).

Uso: python scripts/07_predicciones.py   (después de 01, 02 y 04)
Salidas: output/m2_predicciones.csv (una fila por fuente y horizonte), output/m2_predicciones_insumos.csv (d, E/b₋₁,
banda y mordida) y output/m2_predicciones_sin_comercio.csv (Flórez et al. frente a la banda sin comercio ni alojamiento)
"""
import importlib

import numpy as np
import pandas as pd

from funciones import SALIDA

m02 = importlib.import_module("02_tramos_final")

# Flórez et al. (2022, tabla 1) dan el efecto por 1 % de costo de cumplimiento; Arango et al. (2022, p. 21) lo llevan a
# 1 % del mínimo real multiplicando por 0,49, la fracción media de empleados en el mínimo por establecimiento.
CC_A_MINIMO = 0.49
# Ávila-Montealegre et al. (2026, recuadro 1, p. 43): caída de las horas formales de baja calificación (en el modelo ganan
# el mínimo) ante un choque de 17,2 pp. El texto da el impacto y el largo plazo; los trimestres 1 a 3 se leyeron de las
# coordenadas de la curva (gráfico R1.1, panel D), y su promedio pesa los meses de cada uno en febrero–septiembre
CHOQUE = 17.2
CAIDA_FEB_SEP = np.average([12.1, 20.2, 21.8], weights=[2, 3, 3])
FUENTES = [  # fuente, qué mide, horizonte, unidad («empleo» = todo el empleo formal; «b1» = los empleos del mínimo), ε
    ("Bell (1997)", "empleo no calificado, manufactura", "anual, con rezagos", "empleo", 0.15, 0.33),          # p. S126
    ("Bell (1997)", "trabajadores del mínimo, manufactura", "anual, con rezagos", "b1", 0.55, 1.22),           # p. S126
    ("Arango y Rivera (2020)", "empleo formal, manufactura", "1 a 2 años", "empleo", 0.686, 0.741),     # tabla 3, col. 1–5
    # crecimiento neto del empleo en la ventana febrero–septiembre: del efecto del primer trimestre (β1) al acumulado
    # al tercero (β1 + (β1 + β2) + (β1 + β3))
    ("Flórez et al. (2022)", "empleo formal (PILA)", "febrero–septiembre", "empleo",
     CC_A_MINIMO * 1.0239, CC_A_MINIMO * (1.0239 + 0.1211 + 0.4908)),
    ("Flórez et al. (2022)", "empleo formal (PILA)", "un año", "empleo", CC_A_MINIMO * 2.0088, CC_A_MINIMO * 2.0088),
    ("Ávila-Montealegre et al. (2026)", "horas formales de baja calificación", "impacto", "b1", 10 / CHOQUE, 10 / CHOQUE),
    ("Ávila-Montealegre et al. (2026)", "horas formales de baja calificación", "febrero–septiembre", "b1",
     CAIDA_FEB_SEP / CHOQUE, CAIDA_FEB_SEP / CHOQUE),
    ("Ávila-Montealegre et al. (2026)", "horas formales de baja calificación", "largo plazo", "b1", 20 / CHOQUE, 20 / CHOQUE),
]


def main():
    precios = m02.ipc_ene_ago(m02.ANIOS)
    real = {t: m02.SMLV[t] / m02.SMLV[t - 1] * precios[t - 1] / precios[t] - 1 for t in [*m02.NORMALES, 2026]}
    # la misma alza real de 2026 que la tabla 2 (01, con el mismo IPC)
    jer = pd.read_csv(SALIDA / "m2_series_jerarquia.csv").query("anio == 2026")
    assert np.isclose(real[2026], jer["alza_real"].iloc[0]), f"alza real de 2026: {real[2026]:.4f}"
    d = np.log1p(real[2026]) - np.mean([np.log1p(real[t]) for t in m02.NORMALES])

    d25 = m02.cargar(2025)
    formales = lambda d_: m02.tramos(d_, precios[2026] / precios[2025], m02.SMLV[2026]).query("grupo == 'formal'")

    def e_b1(x):
        n = formales(x)
        privado = formales(x.assign(asal_formal=m02.b(x["asal_formal"]) & m02.b(x["P6430"].ne(2))))   # 2 = gobierno
        return privado["empleos"].sum() / n.loc[n["tramo"] < 1, "empleos"].sum()
    e_sobre_b1 = e_b1(d25)

    x = d25[m02.b(d25["mes"].isin(m02.MESES)) & d25["salario"].notna().to_numpy()]

    def mordida(m):
        mediana = m02.cuantil(x.loc[m, "salario"].to_numpy(), x.loc[m, "fex"].to_numpy(), 0.5)
        return m02.SMLV[2026] / (mediana * precios[2026] / precios[2025])
    kaitz = {"todos": mordida(m02.b(x["asalariado"])), "formal": mordida(m02.b(x["asal_formal"]))}

    f = pd.read_csv(SALIDA / "m2_tramos_final.csv").query("variante == 'principal' and grupo == 'formal'").iloc[0]
    cota = f["empleo_pct_bajo"]
    escala = {"empleo": e_sobre_b1, "b1": 1.0}        # de un cambio en fracción de E (o de b₋₁) a fracción de b₋₁
    filas = []
    for fuente, mide, horizonte, unidad, e_baja, e_alta in FUENTES:
        e_max = -cota / (d * escala[unidad])
        filas.append({"fuente": fuente, "mide": mide, "horizonte": horizonte, "unidad": unidad,
                      "eps_baja": e_baja, "eps_alta": e_alta, "eps_max_compatible": e_max,
                      "prediccion_baja": -e_baja * d * escala[unidad], "prediccion_alta": -e_alta * d * escala[unidad],
                      "compatible": "sí" if e_alta <= e_max else ("en parte" if e_baja <= e_max else "no")})
    pred = pd.DataFrame(filas)
    insumos = pd.DataFrame([{"alza_real_2026": real[2026],
                             "alza_real_media_normales": np.mean([real[t] for t in m02.NORMALES]),
                             "d": d, "empleo_formal_sobre_b1": e_sobre_b1, "efecto_formal": f["empleo_pct"],
                             # elasticidad que implica la estimación puntual, en cada unidad
                             "eps_puntual_empleo": -f["empleo_pct"] / (d * e_sobre_b1), "eps_puntual_b1": -f["empleo_pct"] / d,
                             "banda_formal_baja": cota, "banda_formal_alta": f["empleo_pct_alto"],
                             "mordida_todos": kaitz["todos"], "mordida_formal": kaitz["formal"]}])
    pred.to_csv(SALIDA / "m2_predicciones.csv", index=False)

    # la elasticidad de Flórez et al. para febrero–septiembre frente a la banda formal sin comercio ni alojamiento (04),
    # con el E/b₋₁ de esa muestra
    e_sc = e_b1(m02.sin_comercio(d25))
    cota_sc = pd.read_csv(SALIDA / "m2_rev_sin_comercio.csv").query("grupo == 'formal'")["empleo_pct_bajo"].iloc[0]
    fl = pred.query("fuente == 'Flórez et al. (2022)' and horizonte == 'febrero–septiembre'").iloc[0]
    sc = pd.DataFrame([{"empleo_formal_sobre_b1": e_sc, "banda_formal_baja": cota_sc, "eps_max_compatible": -cota_sc / (d * e_sc),
                        "florez_baja": -fl["eps_baja"] * d * e_sc, "florez_alta": -fl["eps_alta"] * d * e_sc}])
    sc.to_csv(SALIDA / "m2_predicciones_sin_comercio.csv", index=False)
    insumos.to_csv(SALIDA / "m2_predicciones_insumos.csv", index=False)


if __name__ == "__main__":
    main()

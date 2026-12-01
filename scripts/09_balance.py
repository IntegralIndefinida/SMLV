"""§ 4.3 del artículo: prueba de balance de la muestra de 2026.

La especificación principal lleva 2026 a la composición educativa de 2025 (`funciones.reponderar`). Si el salto de 2026
fuera solo educativo, las características de la vivienda, que no entran en la reponderación y cambian despacio, no
deberían cambiar de 2025 a 2026 más que en un año normal. Para la población de 15 años o más de las 23 ciudades,
febrero–septiembre: fracción con educación superior (la que fija la reponderación), estrato de la vivienda para la
tarifa de energía (P4030S1A1; 1–2 y 4–6, entre los que tienen estrato de 1 a 6), vivienda propia (P5090 = 1 o 2),
arriendo (P5090 = 3) y número de cuartos (P5000). Para cada una, el cambio de 2026 frente a 2025 (sin reponderar y con
la composición fija) menos el cambio medio de los 12 años normales, con la banda y el p de los falsos 2026 como en 02.

Uso: python scripts/09_balance.py   (después de 02)
Salida: output/m2_balance.csv
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
spec = importlib.util.spec_from_file_location("m02", Path(__file__).resolve().parent / "02_tramos_final.py")
m02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m02)
EXTRA = ("P4030S1A1", "P5090", "P5000")
NOR = [str(n) for n in m02.NORMALES]


def indicadores(d: pd.DataFrame) -> pd.Series:
    d = d[m02.b(d["mes"].isin(m02.MESES))]
    w, est, ten, cuartos = d["fex"].to_numpy(), d["P4030S1A1"], d["P5090"], d["P5000"]
    media = lambda x, m=slice(None): np.average(np.asarray(x, float)[m], weights=w[m])
    valido, cv = est.between(1, 6).to_numpy(), cuartos.between(1, 20).to_numpy()
    return pd.Series({"educacion_superior": media(m02.b(d["educ"].eq("superior"))),
                      "estrato_1_2": media(est.isin([1, 2]), valido), "estrato_4_6": media(est.isin([4, 5, 6]), valido),
                      "vivienda_propia": media(ten.isin([1, 2])), "arriendo": media(ten.eq(3)),
                      "cuartos": media(cuartos, cv)})


def main():
    datos = m02.con_composicion_fija({a: m02.cargar(a, extra=EXTRA) for a in m02.ANIOS})
    niv = {k: indicadores(v) for k, v in datos.items()}
    cambio = {str(t): niv[t] - niv[t - 1] for t in m02.NORMALES}
    media_otros = lambda ev: pd.concat([cambio[n] for n in NOR if n != ev], axis=1).mean(axis=1)
    placebo = pd.DataFrame({n: cambio[n] - media_otros(n) for n in NOR})
    media = pd.concat(cambio.values(), axis=1).mean(axis=1)
    sin, cf = niv[2026] - niv[2025] - media, niv["2026_cf"] - niv[2025] - media
    out = pd.DataFrame({"nivel_2025": niv[2025], "efecto_sin_reponderar": sin, "efecto_composicion_fija": cf,
                        "banda_baja": cf - placebo.abs().max(axis=1), "banda_alta": cf + placebo.abs().max(axis=1),
                        "min_placebos": placebo.min(axis=1), "max_placebos": placebo.max(axis=1),
                        "p_sin_reponderar": [m02.p_rango(placebo.loc[k], sin[k]) for k in sin.index],
                        "p_composicion_fija": [m02.p_rango(placebo.loc[k], cf[k]) for k in cf.index]})
    # Autoverificación, como en 02: en enero–septiembre, la ventana con la que repondera `reponderar`, la composición fija
    # lleva la educación superior de 2026 a la de 2025 (en febrero–septiembre queda un residuo: la fila educacion_superior)
    sup = lambda d: np.average(m02.b(d["educ"].eq("superior")), weights=d["fex"])
    s25 = sup(datos[2025][datos[2025]["mes"].isin(m02.MESES_2026)])
    assert abs(sup(datos["2026_cf"]) - s25) < 0.005, f"la composición fija no lleva 2026 a la educación de 2025"
    out.rename_axis("indicador").to_csv(SALIDA / "m2_balance.csv")
    pd.set_option("display.width", 250)
    print(out.round(4).to_string())


if __name__ == "__main__":
    main()

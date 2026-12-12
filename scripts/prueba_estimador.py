"""Prueba del estimador de 02 y de `funciones.reponderar` con datos inventados: corre en segundos y sin la GEIH.

Comprueba lo que los `assert` de la corrida completa no ven: que sin cambios todo efecto sea cero, que un alza que solo
sube salarios del mínimo no mueva el empleo, que cada año normal se compare con los otros once (no consigo mismo), que
la banda y el p de rango digan lo mismo y que la reponderación conserve los totales y fije la composición.

Uso: python scripts/prueba_estimador.py
"""
import importlib

import numpy as np
import pandas as pd

from funciones import MESES, NORMALES, SMLV, reponderar

m02 = importlib.import_module("02_tramos_final")
R = np.arange(0.525, 3.0, 0.05)   # salarios en múltiplos del mínimo, en el centro de cada tramo de 0,05
ANIOS = [*range(2010, 2020), *range(2022, 2027)]
PRECIOS = {a: float(SMLV[a]) for a in ANIOS}   # el IPC sube como el mínimo: el salario real en mínimos no cambia


def anio(a: int, r=R) -> pd.DataFrame:
    """Un año inventado: los mismos asalariados, uno formal y uno informal por salario, con peso 1, en cada mes."""
    d = pd.DataFrame({"anio": a, "mes": np.repeat(list(MESES), len(r)), "fex": 1.0, "asalariado": True,
                      "salario": np.tile(r, len(MESES)) * SMLV[a]})
    return pd.concat([d.assign(asal_formal=f, estado=e) for f, e in ((True, "formal"), (False, "informal"))],
                     ignore_index=True)


def alza(r: np.ndarray) -> np.ndarray:
    """Los 4 salarios de [0,8; 1) mínimos pasan a 1,025: cambian de tramo y el número de empleos no cambia."""
    return np.where((r >= 0.8) & (r < 1), 1.025, r)


QUIETO = {a: anio(a) for a in ANIOS} | {"2026_cf": anio(2026)}
MASA = 4 / len(R)   # fracción de la población que cambia de tramo con alza()


def principal(res: pd.DataFrame) -> dict:
    return m02.resumir(res, NORMALES, m02.WBAR, "2026_cf", "prueba")[0]   # grupo «todos»


# 1. Sin cambios, todo efecto es cero y el p de rango es 1 (empates: cuenta los |placebos| >= |efecto|)
res, _ = m02.estimar(QUIETO, PRECIOS)
assert np.allclose(res[["neto", "total", "arriba", "efecto_salarial"]], 0)
with np.errstate(invalid="ignore"):   # la elasticidad es 0 / 0
    assert principal(res)["p_empleo"] == 1

# 2. Un alza que solo sube los salarios bajo el mínimo: empleo igual, salario mayor, 2026 por encima de los 12 normales
res, perfil = m02.estimar(QUIETO | {2026: anio(2026, alza(R)), "2026_cf": anio(2026, alza(R))}, PRECIOS)
f = principal(res)
assert np.isclose(f["total_asalariados_pp"], 0) and np.isclose(f["ventana_pct"], 0)
assert f["efecto_salarial"] > 0 and np.isclose(f["p_salarial"], 1 / 13)
p = perfil[(perfil["evento"] == "2026_cf") & (perfil["grupo"] == "todos")].set_index("tramo")["cambio"]
assert np.isclose(p[p.index.to_series().between(0.99, 1.01)].sum(), MASA)

# 3. Cada año normal frente a los otros once: con el alza en 2015, 2015 sube MASA en el tramo del mínimo y 2016 (que
# parte de 2015) baja MASA, así que el placebo de 2015 es MASA + MASA / 11; 2026 se compara con los 12 y queda en 0
_, perfil = m02.estimar(QUIETO | {2015: anio(2015, alza(R))}, PRECIOS)
en_1 = perfil[(perfil["grupo"] == "todos") & perfil["tramo"].between(0.99, 1.01)].set_index("evento")["cambio"]
assert np.isclose(en_1["2015"], MASA * 12 / 11) and np.isclose(en_1["2026_cf"], 0)

# 4. La banda es el conjunto de θ con los que el p de rango no da el mínimo
nor = pd.Series(np.random.default_rng(0).normal(size=12))
bajo, alto = m02.banda(nor, 0.3)
assert all((bajo <= t <= alto) == (m02.p_rango(nor, 0.3 - t) > 1 / 13) for t in np.linspace(-4, 4, 81))

# 5. La reponderación conserva el total de cada área × sexo × edad × mes y lleva 2026 a la educación de 2025
celdas = pd.MultiIndex.from_product([[11, 5], [0, 1], [20, 40], range(1, 10)],
                                    names=["area", "mujer", "edad", "mes"]).to_frame(index=False)
gente = lambda a, sup: pd.concat([celdas.assign(P3042=10 if k < sup else 3) for k in range(10)]).assign(anio=a, fex=1.0)
rep = reponderar(pd.concat([gente(2025, 4), gente(2026, 6)], ignore_index=True))   # 40 % y 60 % con superior
r26 = rep[rep["anio"] == 2026]
assert np.allclose(r26.groupby(["area", "mujer", "edad", "mes"])["fex"].sum(), 10)
assert np.isclose(np.average(r26["P3042"].eq(10), weights=r26["fex"]), 0.4)

print("prueba_estimador: todo bien")

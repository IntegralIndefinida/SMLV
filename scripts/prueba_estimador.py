"""Prueba del estimador de 02, de las reponderaciones de `funciones` y de 04, y de las reglas por año de
`funciones.leer`, con datos inventados: corre en segundos y sin la GEIH. `ejecutar.py` la corre antes de 01–12.

Comprueba lo que los `assert` de la corrida completa no ven: que sin cambios todo efecto sea cero, que un alza que solo
sube salarios del mínimo no mueva el empleo, que cada año normal se compare con los otros once (no consigo mismo), que
la banda y el p de rango digan lo mismo, que la reponderación conserve los totales y fije la composición, y que `leer`
deje vacíos los montos «no sabe» y «no informa», cuente como formal al pensionado, cambie el código del jornalero en
2022, use la CIIU rev. 3 hasta 2019 y se detenga si falta un mes o si AREA no separa las ciudades, como en 2020.

Uso: python scripts/prueba_estimador.py
"""
import importlib
from unittest import mock

import numpy as np
import pandas as pd

import funciones
from funciones import MESES, NORMALES, SMLV, reponderar

m01, m02, m04, m06, m11 = (importlib.import_module(m) for m in ("01_series", "02_tramos_final", "04_revision_robustez", "06_ocupados_en_minimo",
                                                           "11_educacion_trayectoria"))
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

# 3b. El efecto salarial descuenta el crecimiento medio de los otros años: en 2015 cuatro salarios salen de la ventana, que
# crece g en 2015 y vuelve a su nivel en 2016
sale = np.where((R >= 0.8) & (R < 1), 2.025, R)
g = sale[sale < 1 + m02.WBAR].mean() / R[R < 1 + m02.WBAR].mean() - 1
res, _ = m02.estimar(QUIETO | {2015: anio(2015, sale)}, PRECIOS)
assert np.isclose(m02.efectos(res, "todos")["salarial"]["2015"], g - (1 / (1 + g) - 1) / 11)

# 3c. contra_normales (08 y 09) y efecto (11 y 12) también comparan cada año normal con los otros once: un cambio de 1
# solo en 2015
uno = pd.DataFrame(0.0, index=[0], columns=[*map(str, NORMALES), "2026_cf"]).assign(**{"2015": 1.0})
assert np.allclose(m02.contra_normales(uno)[["2015", "2016", "2026_cf"]], [[1, -1 / 11, -1 / 12]])
c = {**dict.fromkeys(NORMALES, 0.0), 2015: 1.0, "2026_cf": 0.0}
assert np.allclose([m11.efecto(c, ev) for ev in (2015, 2016, "2026_cf")], [1, -1 / 11, -1 / 12])

# 3d. El índice del percentil 90 (02): si los salarios siguen al mínimo, crece lo mismo que él; 2026 sale de «2026_cf»
p90 = m02.indice_p90(QUIETO | {2026: anio(2026, 2 * R)})
assert all(np.isclose(p90[t] / p90[t - 1], SMLV[t] / SMLV[t - 1]) for t in [*NORMALES, 2026])

# 3e. Un salario justo en el borde de un tramo cae en el que empieza ahí (780.000 en 2024 son 0,6 mínimos)
borde = m02.tramos(anio(2024, np.array([0.6])), 1.0, SMLV[2024]).query("grupo == 'todos' and empleos > 0")["tramo"]
assert borde.tolist() == [0.6]

# 4. La banda es el conjunto de θ con los que el p de rango no da el mínimo
nor = pd.Series(np.random.default_rng(0).normal(size=12))
bajo, alto = m02.banda(nor, 0.3)
assert all((bajo <= t <= alto) == (m02.p_rango(nor, 0.3 - t) > 1 / 13) for t in np.linspace(-4, 4, 81))

# 4b. La diferencia entre zonas (04 y 05) mide todos los eventos con el b₋₁ de 2026, no cada uno con el suyo
x = pd.DataFrame({"evento": ["2015", "2026_cf"], "grupo": "todos", "wbar": m02.WBAR, "total": 0.02,
                  "bajo_minimo_antes": [0.01, 0.4], "efecto_salarial": 0.0})
assert np.allclose(m02.efectos(x, "todos")["empleo"], 0.05)

# 5. La reponderación conserva el total de cada área × sexo × edad × mes y lleva 2026 a la educación de 2025
celdas = pd.MultiIndex.from_product([[11, 5], [0, 1], [20, 40], range(1, 10)],
                                    names=["area", "mujer", "edad", "mes"]).to_frame(index=False)
gente = lambda a, sup: pd.concat([celdas.assign(P3042=10 if k < sup else 3) for k in range(10)]).assign(anio=a, fex=1.0)
rep = reponderar(pd.concat([gente(2025, 4), gente(2026, 6)], ignore_index=True))   # 40 % y 60 % con superior
r26 = rep[rep["anio"] == 2026]
assert np.allclose(r26.groupby(["area", "mujer", "edad", "mes"])["fex"].sum(), 10)
assert np.isclose(np.average(r26["P3042"].eq(10), weights=r26["fex"]), 0.4)
# también si la educación cambia de un mes a otro: aquí en los meses pares de 2026 nadie tiene superior
d = pd.concat([gente(2025, 4), gente(2026, 6).query("mes % 2 or P3042 == 3")], ignore_index=True)
k = ["anio", "area", "mujer", "edad", "mes"]
assert np.allclose(reponderar(d).groupby(k)["fex"].sum(), d.groupby(k)["fex"].sum())

# 6. Las reglas por año de funciones.leer, con filas inventadas en lugar de la GEIH: ningún assert de la corrida
# completa falla si una se rompe (las bandas y los estados siguen sumando 1)
FILAS = [  # (mes, P6430, P6920, P6500): ocupadas de Bogotá
    (5, 1, 1, 98), (5, 1, 1, 99), (5, 1, 1, 999_999_999), (5, 1, 1, 100_000_000),  # 0–2 «no sabe/no informa»; 3 salario alto
    (5, 1, 3, 2_000_000), (5, 1, 2, 2_000_000),                                    # 4 pensionada: formal; 5 no cotiza
    (5, 8, 1, 2_000_000), (5, 7, 1, 2_000_000),                                    # jornalero: 8 hasta 2021, 7 desde 2022
    *((m, 1, 1, 2_000_000) for m in range(1, 10))]                                 # los meses que exige leer
RURAL = "Rural (centros poblados y disperso)"


def geih_falsa(a, **_):
    x = pd.DataFrame(FILAS, columns=["mes", "P6430", "P6920", "P6500"])
    return x.assign(AREA=11, zona="Urbano (cabecera)", dpto=11, edad=30, sexo="Mujer", nivel_educativo="Superior",
                    ocupado=1, desocupado=0, fex=1.0, P6800=48, P6426=12, INGLABO=x["P6500"],
                    RAMA2D=52, RAMA2D_R4=10)


with mock.patch.object(funciones.dd.geih, "load", geih_falsa):
    c = {a: funciones.leer(a) for a in (2015, 2021, 2022)}   # leer y no cargar: sin tocar data/cache/
for v in ("salario", "INGLABO"):
    assert c[2021][v].iloc[:4].isna().tolist() == [True, True, True, False], v
assert c[2021]["estado"].iloc[4:6].tolist() == ["formal", "informal"] and c[2021]["asal_formal"].iloc[4]
assert c[2021]["asalariado"].iloc[6:8].tolist() == [True, False]
assert c[2022]["asalariado"].iloc[6:8].tolist() == [False, True]
assert len(c[2021]) == len(FILAS)
assert (c[2015]["RAMA2D_R4"] == 47).all() and (c[2021]["RAMA2D_R4"] == 10).all()   # 2015 trae las dos CIIU
for malo in (lambda x: x.assign(zona=RURAL), lambda x: x[x["mes"] != 7]):   # AREA de ciudad en la zona rural; falta julio
    with mock.patch.object(funciones.dd.geih, "load", lambda a, **_: malo(geih_falsa(a))):
        try:
            funciones.leer(2021)
        except AssertionError:
            continue
        raise SystemExit("leer aceptó datos que no sirven")

# 6b. Otras reglas de leer, una persona por mes: 14 y 15 años; comercio (50–52), hoteles (55) y otra rama de la CIIU rev. 3;
# el cuenta propia que cotiza (en marzo) es formal pero no asalariado; un salario de cero; un inactivo; otra cabecera; y la zona rural
raros = geih_falsa(2015).iloc[-9:].assign(
    edad=[14, 15, *[30] * 7], RAMA2D=[50, 50, 51, 52, 55, 70, 70, 70, 70], P6430=[1, 1, 4, 2, 3, 1, 1, 1, 1], P6500=[*[2e6] * 5, 0, *[2e6] * 3],
    ocupado=[*[1] * 6, 0, 1, 1], sexo=["Mujer", "Mujer", "Hombre", *["Mujer"] * 6], AREA=[*[11] * 7, np.nan, np.nan], dpto=[*[11] * 7, 25, 44],
    zona=[*["Urbano (cabecera)"] * 8, RURAL])
with mock.patch.object(funciones.dd.geih, "load", lambda a, **_: raros):
    d, *fuera = (funciones.leer(2015, z) for z in funciones.ZONAS)
assert d["mes"].tolist() == [2, 3, 4, 5, 6, 7] and d["RAMA2D_R4"].tolist() == [47, 47, 47, 55, 0, 0]
assert d["estado"].tolist() == [*["formal"] * 5, "inactividad"] and d["mujer"].tolist() == [1, 0, 1, 1, 1, 1]
assert d["asalariado"].tolist() == d["asal_formal"].tolist() == [True, False, True, True, True, False]
assert d["salario"].notna().tolist() == [True, False, True, True, False, False]
assert [x[["mes", "area"]].to_numpy().tolist() for x in fuera] == [[[8, 125]], [[9, 144]]]

# 7. Reponderar solo por área × sexo × edad (04): cada mes de 2026 queda con la participación de cada celda en
# enero–septiembre de 2025 (40 % de mujeres; octubre, con 90 %, no cuenta) y conserva su total
sexos = lambda a, muj: pd.DataFrame([{"anio": a, "mes": m, "area": 11, "edad": 30, "mujer": s, "fex": p}
                                     for m, k in muj.items() for s, p in ((1, k), (0, 10 - k))])
ase = m04.solo_area_sexo_edad(sexos(2025, {**dict.fromkeys(range(1, 10), 4), 10: 9}), sexos(2026, {2: 6, 3: 7}))
assert np.allclose(ase.groupby(["mes", "mujer"])["fex"].sum(), [6, 4, 6, 4])

# 8. Salarios faltantes por celdas (04): el peso de quien no reporta pasa a quien sí reporta en su celda (la formal) y,
# si en la celda no reporta nadie (la informal), se queda donde está; el no asalariado no cambia
faltan = pd.DataFrame({"area": 11, "mujer": 0, "edad": 30, "educ": "superior", "mes": 5, "fex": [1.0, 3.0, 2.0, 5.0],
                       "asalariado": [True, True, True, False], "asal_formal": [True, True, False, False],
                       "salario": [2e6, np.nan, np.nan, np.nan]})
assert m04.por_celdas(faltan)["fex"].tolist() == [4, 0, 2, 5]

# 9. Contrafactual con el ciclo (04): si el empleo sigue al PIB en línea recta, el único efecto es el que se añade a 2026;
# con una recta de grado 0 es la especificación principal, cada año normal frente a los otros once
pib = pd.Series(np.random.default_rng(1).normal(size=13), index=[*NORMALES, 2026])
cambio = pd.Series({**{str(n): 1 + 2 * pib[n] for n in NORMALES}, "2026_cf": 1 + 2 * pib[2026] + 0.5})
e = m04.con_recta(cambio, pib, 1)
assert np.isclose(e["2026_cf"], 0.5) and np.allclose(e.drop("2026_cf"), 0)
assert np.allclose(m04.con_recta(cambio, pib, 0), m02.contra_normales(cambio.to_frame().T).iloc[0])

# 10. Reponderación simétrica (04): si la educación sube lo mismo todos los años y solo trabajan los que tienen superior,
# fijar solo la de 2026 da una caída igual a esa subida, y fijar la de todos los años da cero
def escalera(a):
    d = pd.concat([celdas.assign(sup=s, fex=x) for s, x in ((True, 0.2 + (a - 2010) / 100), (False, 0.8 - (a - 2010) / 100))])
    return d.assign(anio=a, P3042=np.where(d["sup"], 10, 3), educ=np.where(d["sup"], "superior", "secundaria"), asalariado=d["sup"],
                    asal_formal=d["sup"], estado=np.where(d["sup"], "formal", "inactivo"), salario=np.where(d["sup"], 0.9 * SMLV[a], np.nan))


sube = {a: escalera(a) for a in ANIOS}
total = lambda res: m02.efectos(res, "formal")["empleo"]["2026_cf"] * res.query("evento == '2026_cf' and grupo == 'formal'")["bajo_minimo_antes"].iloc[0]
with np.errstate(invalid="ignore", divide="ignore"):   # no hay informales: su salario medio es 0 / 0
    solo_2026 = m02.estimar(m02.con_composicion_fija(sube), PRECIOS)[0]
    assert np.isclose(total(solo_2026), -0.01)
    for detallada in (False, True):
        post = m04.a_la_anterior(sube, detallada)
        assert np.isclose(total(m02.estimar(sube, PRECIOS, post=post)[0]), 0)

# 11. La banda de la elasticidad (11): con efecto salarial nulo en los años normales es la banda del empleo sobre el salario
# de 2026, y no tiene fin si un año normal tiene un efecto salarial mayor
emp = {**{n: 0.05 * (-1) ** n for n in NORMALES}, "2026_cf": -0.02}
sal = {**dict.fromkeys(NORMALES, 0.0), "2026_cf": 0.1}
assert np.allclose(m11.banda_elasticidad(emp, sal), (-0.7, 0.3), atol=0.002)
assert np.isnan(m11.banda_elasticidad(emp, {**sal, 2015: 0.2})).all()

# 12. «Sin salarios redondos» (02) deja a quien gana el mínimo aunque sea múltiplo de 500.000, como en 2022
d = pd.DataFrame({"anio": 2022, "asalariado": True, "asal_formal": True, "salario": [SMLV[2022], 1_500_000, 1_100_000, np.nan]})
assert SMLV[2022] == 1_000_000 and m02.sin_redondos(d)["asalariado"].tolist() == [True, False, True, True]

# 13. Quien no reporta ingreso se reparte como los que sí, y el familiar sin remuneración no gana el mínimo (06)
d = pd.DataFrame({"estado": "informal", "mes": 5, "fex": 1.0, "P6430": [4, 4, 4, 6], "INGLABO": [SMLV[2026], 3e6, np.nan, np.nan]})
assert np.isclose(m06.fila(d, 2026)["gana_minimo"], 1 / 3)

# 14. Los deciles de 01 (tablas 2, 3 y A2): con pesos, el decil sale de la masa acumulada y no del número de personas
x, w = np.arange(1.0, 12), np.array([1.0] * 9 + [0.5, 0.5])   # las dos últimas personas suman el décimo decil
assert np.allclose(m01.medias_decil(x, w), [*range(1, 10), 10.5])
assert m01.limites_decil(x, w)[[0, 9]].tolist() == [[1, 1], [10, 11]]

# 15. Los indicadores de 01 (figura 2 y tablas 2 y 3), con seis asalariados de tiempo completo o parcial, dos independientes,
# un desempleado y un inactivo en mayo, y un asalariado de enero que no cuenta
m0, m = SMLV[2023], SMLV[2024]
d = pd.DataFrame([  # mes, fex, estado, P6430, P6920, salario, horas, meses en la empresa
    (5, 1, "formal", 1, 1, 0.5 * m0, 40, 1), (5, 2, "formal", 1, 1, m0, 40, 12), (5, 3, "formal", 1, 1, m, 40, 12),
    (5, 4, "formal", 1, 1, 2 * m, 40, 12), (5, 10, "formal", 1, 1, m, 20, 1), (5, 2, "informal", 1, 2, m, 40, 12),
    (5, 3, "formal", 4, 1, np.nan, 40, 12), (5, 1, "informal", 4, 2, np.nan, 40, 12), (5, 4, "desempleo", *[np.nan] * 5),
    (5, 10, "inactividad", *[np.nan] * 5), (1, 100, "formal", 1, 1, 0.5 * m0, 40, 12)],
    columns=["mes", "fex", "estado", "P6430", "P6920", "salario", "P6800", "P6426"]).assign(anio=2024)
d["asalariado"], d["asal_formal"] = d["P6430"].eq(1), d["P6430"].eq(1) & d["P6920"].eq(1)
ind = m01.indicadores(d)
v = m01.niveles(m01.sumas(d, ind), ind, "").set_index("indicador")["valor"]
espera = {"bajo_min_formal": 0.3, "bajo_ant_formal": 0.1, "entre_formal": 0.2, "en_min_formal": 0.3, "sobre_formal": 0.4,
          "en_min_asalariados": 5 / 12, "en_min_informal": 1, "cotiza_indep": 3 / 4, "horas_formal": 30, "contratado_en_el_anio": 11 / 20,
          "formal": 23 / 40, "informal": 3 / 40, "desempleo": 4 / 40, "inactividad": 10 / 40, "ocupados_cotizan": 23 / 26}
assert np.allclose(v[list(espera)], list(espera.values()))

print("prueba_estimador: todo bien")

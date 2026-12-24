"""Prueba del estimador de 02, de las reponderaciones de `funciones` y de 04, y de las reglas por año de
`funciones.leer`, con datos inventados: corre en segundos y sin la GEIH. `ejecutar.py` la corre antes de 01–12.

Comprueba lo que los `assert` de la corrida completa no ven: que sin cambios todo efecto sea cero, que un alza que solo
sube salarios del mínimo no mueva el empleo, que cada año normal se compare con los otros once (no consigo mismo), que
la banda y el p de rango digan lo mismo, que la reponderación conserve los totales y fije la composición, que los
indicadores, los estados y las partes por educación den lo que se calcula a mano, que la inflación y el PIB de los
anexos sean los que publica el DANE, y que `leer` deje vacíos los montos
«no sabe» y «no informa», cuente como formal al pensionado, cambie el código del jornalero en 2022, use la CIIU rev. 3
hasta 2019 y se detenga si falta un mes o si AREA no separa las ciudades, como en 2020.

Uso: python scripts/prueba_estimador.py
"""
import importlib
from unittest import mock

import numpy as np
import pandas as pd

import funciones
from funciones import MESES, NORMALES, SMLV, reponderar

m01, m02, m04, m06, m08, m09, m11, m12 = (importlib.import_module(m) for m in (
    "01_series", "02_tramos_final", "04_revision_robustez", "06_ocupados_en_minimo", "08_estados", "09_balance",
    "11_educacion_trayectoria", "12_antecedentes_mordida"))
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
assert np.isclose(p[p.index.to_series().between(0.749, 0.999)].sum(), -MASA) and np.isclose(p.sum(), 0)
der = m02.derrames(perfil).set_index("banda")   # lo que sale de [0,75; 1), debajo de las bandas, entra en [1; 1,25)
assert np.allclose(der["cambio_2026"], np.where(der.index == 1, MASA, 0)) and der.index[[0, -1]].tolist() == [1, 4]
assert der.index[der["fuera"]].tolist() == [1]

# 3. Cada año normal frente a los otros once: con el alza en 2015, 2015 sube MASA en el tramo del mínimo y 2016 (que
# parte de 2015) baja MASA, así que el placebo de 2015 es MASA + MASA / 11; 2026 se compara con los 12 y queda en 0
_, perfil = m02.estimar(QUIETO | {2015: anio(2015, alza(R))}, PRECIOS)
en_1 = perfil[(perfil["grupo"] == "todos") & perfil["tramo"].between(0.99, 1.01)].set_index("evento")["cambio"]
assert np.isclose(en_1["2015"], MASA * 12 / 11) and np.isclose(en_1["2026_cf"], 0)
x = m02.derrames(perfil).iloc[0]
assert np.allclose([x["min_normales"], x["max_normales"]], [-MASA * 12 / 11, MASA * 12 / 11])

# 3b. El efecto salarial descuenta el crecimiento medio de los otros años: en 2015 cuatro salarios salen de la ventana, que
# crece g en 2015 y vuelve a su nivel en 2016
sale = np.where((R >= 0.8) & (R < 1), 2.025, R)
g = sale[sale < 1 + m02.WBAR].mean() / R[R < 1 + m02.WBAR].mean() - 1
res, _ = m02.estimar(QUIETO | {2015: anio(2015, sale)}, PRECIOS)
assert np.isclose(res[res["grupo"].eq("todos") & res["wbar"].eq(m02.WBAR)].set_index("evento")["efecto_salarial"]["2015"], g - (1 / (1 + g) - 1) / 11)

# 3c. contra_normales (08 y 09) y efecto (11 y 12) también comparan cada año normal con los otros once: un cambio de 1
# solo en 2015
uno = pd.DataFrame(0.0, index=[0], columns=[*map(str, NORMALES), "2026_cf"]).assign(**{"2015": 1.0})
assert np.allclose(m02.contra_normales(uno)[["2015", "2016", "2026_cf"]], [[1, -1 / 11, -1 / 12]])
c = {**dict.fromkeys(NORMALES, 0.0), 2015: 1.0, "2026_cf": 0.0}
assert np.allclose([m11.efecto(c, ev) for ev in (2015, 2016, "2026_cf")], [1, -1 / 11, -1 / 12])
assert all(np.isclose(m11.razon({k: s * v for k, v in c.items()}, 2016), 1 / 11) for s in (2, -2))   # el mayor en valor absoluto

# 3d. El índice del percentil 90 (02): si los salarios formales siguen al mínimo, crece lo mismo que él, hagan lo que hagan los
# informales; 2026 sale de «2026_cf»
p90 = m02.indice_p90({a: d.assign(salario=d["salario"].where(d["asal_formal"], d["salario"] * (1 + d["anio"] % 3))) for a, d in QUIETO.items()}
                     | {2026: anio(2026, 2 * R)})
assert all(np.isclose(p90[t] / p90[t - 1], SMLV[t] / SMLV[t - 1]) for t in [*NORMALES, 2026])
p90 = m02.p90_formal(pd.concat([anio(2024), anio(2024, 9 * R).assign(mes=1)]))   # enero no cuenta
assert np.isclose(np.mean(R * SMLV[2024] <= p90), 0.9, atol=0.021)   # deja debajo a 9 de cada 10

# 3e. Un salario justo en el borde de un tramo cae en el que empieza ahí (780.000 en 2024 son 0,6 mínimos)
borde = m02.tramos(anio(2024, np.array([0.6])), 1.0, SMLV[2024]).query("grupo == 'todos' and empleos > 0")["tramo"]
assert borde.tolist() == [0.6]

# 3f. Quien no reporta salario se reparte entre los tramos como los que sí, dentro de su grupo: la mitad de los formales
d = anio(2024, np.array([0.625, 0.875]))
d.loc[d["asal_formal"] & (d["salario"] > 0.7 * SMLV[2024]), "salario"] = np.nan
t = m02.tramos(d, 1.0, SMLV[2024]).groupby("grupo")[["empleos", "suma_r"]].sum()
assert np.allclose(t.loc[["todos", "formal"]], [[1, (2 * 0.625 + 0.875) / 3], [0.5, 0.5 * 0.625]])

# 3g. Lo que publica resumir: en 2026 pierden el empleo 2 de los 10 salarios bajo el mínimo y 3 desde el borde de la ventana, y en 2015 lo
# mismo (2016 los recupera): los años normales llegan a ± 12 / 11 de ese cambio
def pierden(a, quienes):
    return anio(a).assign(asalariado=lambda d: ~quienes(d["salario"] / SMLV[a]), asal_formal=lambda d: d["asal_formal"] & d["asalariado"])


cinco = lambda r: r.between(0.55, 0.6) | r.between(0.9, 0.95) | r.between(1 + m02.WBAR, 1.9)
f = principal(m02.estimar(QUIETO | {2015: pierden(2015, cinco), "2026_cf": pierden(2026, cinco)}, PRECIOS)[0])
assert np.allclose([f["b1"], f["empleo_pct"], f["empleo_pct_bajo"], f["empleo_pct_alto"]], [0.2, -0.5, -0.5 - 0.5 * 12 / 11, -0.5 + 0.5 * 12 / 11])
assert np.allclose([f["ventana_pct"], f["ventana_pct_bajo"], f["ventana_pct_alto"], f["arriba_pp"]], [-0.2, -0.2 - 0.2 * 12 / 11, -0.2 + 0.2 * 12 / 11, -0.06])
assert np.allclose([f["arriba_min_normales"], f["arriba_max_normales"]], [-0.06 * 12 / 11, 0.06 * 12 / 11])
g = R[(R < 1.75) & ~cinco(pd.Series(R))].mean() / R[R < 1.75].mean() - 1   # sube g en 2026 y en 2015, y en 2016 vuelve a su nivel
h = 1 / (1 + g) - 1
assert np.isclose(f["efecto_salarial"], g - (g + h) / 12) and np.isclose(f["elasticidad"], -0.2 / f["efecto_salarial"])
assert np.allclose([f["salarial_min_normales"], f["salarial_max_normales"]], [h - g / 11, g - h / 11])

# 4. La banda es el conjunto de θ con los que el p de rango no da el mínimo
nor = -pd.Series(np.random.default_rng(0).normal(size=12))   # el mayor en valor absoluto es negativo
bajo, alto = m02.banda(nor, 0.3)
assert all((bajo <= t <= alto) == (m02.p_rango(nor, 0.3 - t) > 1 / 13) for t in np.linspace(-4, 4, 81))

# 4b. La diferencia entre zonas (04 y 05) mide todos los eventos con el b₋₁ de 2026, no cada uno con el suyo
x = pd.DataFrame({"evento": ["2015", "2026_cf"], "grupo": "todos", "wbar": m02.WBAR, "total": 0.02,
                  "bajo_minimo_antes": [0.01, 0.4], "efecto_salarial": 0.0})
assert np.allclose(m02.efectos(x, "todos"), 0.05)
x = m02.frente_a_placebos(pd.Series({**dict.fromkeys(map(str, NORMALES), 0.0), "2015": -1.0, "2016": 2.0, "2026_cf": 0.5}))
assert np.allclose([x["diferencia"], x["min_normales"], x["max_normales"], x["p_rango"]], [0.5, -1, 2, 3 / 13])

# 5. La reponderación conserva el total de cada área × sexo × edad × mes y lleva 2026 a la educación de 2025
celdas = pd.MultiIndex.from_product([[11, 5], [0, 1], [20, 40], range(1, 10)],
                                    names=["area", "mujer", "edad", "mes"]).to_frame(index=False)
gente = lambda a, sup: pd.concat([celdas.assign(P3042=10 if k < sup else 3) for k in range(10)]).assign(anio=a, fex=1.0)
otono = lambda a: gente(a, 10).query("mes <= 3").assign(mes=lambda d: d["mes"] + 9)   # octubre a diciembre no cuentan ni cambian
rep = reponderar(pd.concat([gente(2025, 4), otono(2025), gente(2026, 6), otono(2026)], ignore_index=True))   # 40 % y 60 % con superior
assert rep.loc[rep["mes"] > 9, "fex"].eq(1).all()
r26 = rep[(rep["anio"] == 2026) & (rep["mes"] <= 9)]
assert np.allclose(r26.groupby(["area", "mujer", "edad", "mes"])["fex"].sum(), 10)
assert np.isclose(np.average(r26["P3042"].eq(10), weights=r26["fex"]), 0.4)
# también si la educación cambia de un mes a otro: aquí en los meses pares de 2026 nadie tiene superior
d = pd.concat([gente(2025, 4), gente(2026, 6).query("mes % 2 or P3042 == 3")], ignore_index=True)
k = ["anio", "area", "mujer", "edad", "mes"]
assert np.allclose(reponderar(d).groupby(k)["fex"].sum(), d.groupby(k)["fex"].sum())
# quien tiene en 2026 una educación que no hay en su celda en 2025 conserva su peso antes de ajustar el total: 4 + 6 + 1 pasan a 10
d = pd.concat([gente(2025, 4), gente(2026, 5)], ignore_index=True)
d.loc[d.index[-len(celdas):], "P3042"] = 7   # la última persona de cada celda
r26 = reponderar(d).query("anio == 2026")
assert np.isclose(np.average(r26["P3042"].eq(7), weights=r26["fex"]), 1 / 11)
# los grupos de edad: 15–24, 25–34, 35–44, 45–54 y 55 o más
x = funciones.celda(pd.DataFrame({"area": 11, "mujer": 0, "edad": [15, 24, 25, 34, 35, 44, 45, 54, 55, 99]}))
assert (x - 1100).tolist() == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]

# 6. Las reglas por año de funciones.leer, con filas inventadas en lugar de la GEIH: ningún assert de la corrida
# completa falla si una se rompe (las bandas y los estados siguen sumando 1)
FILAS = [  # (mes, P6430, P6920, P6500): ocupadas de Bogotá
    (5, 1, 1, 98), (5, 1, 1, 99), (5, 1, 1, 999_999_999), (5, 1, 1, 100_000_000),  # 0–2 «no sabe/no informa»; 3 salario alto
    (5, 1, 3, 2_000_000), (5, 1, 2, 2_000_000),                                    # 4 pensionada: formal; 5 no cotiza
    (5, 8, 1, 2_000_000), (5, 7, 1, 2_000_000),                                    # jornalero: 8 hasta 2021, 7 desde 2022
    (5, 1, 1, 999), (5, 1, 1, 9_999), (5, 1, 1, 99_999),                           # 8–10 otros «no informa»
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
    assert c[2021][v].iloc[:4].isna().tolist() == [True, True, True, False] and c[2021][v].iloc[8:].isna().tolist() == [True] * 3 + [False] * 9, v
assert c[2021]["estado"].iloc[4:6].tolist() == ["formal", "informal"] and c[2021]["asal_formal"].iloc[4:6].tolist() == [True, False]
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
# el cuenta propia que cotiza (en marzo) es formal pero no asalariado; un salario de cero; un desempleado; otra cabecera; y la zona rural
raros = geih_falsa(2015).iloc[-9:].assign(
    edad=[14, 15, *[30] * 7], RAMA2D=[50, 50, 51, 52, 55, 70, 70, 70, 70], P6430=[1, 1, 4, 2, 3, 1, 1, 1, 1], P6500=[*[2e6] * 5, 0, *[2e6] * 3],
    ocupado=[*[1] * 6, 0, 1, 1], desocupado=[*[0] * 6, 1, 0, 0], sexo=["Mujer", "Mujer", "Hombre", *["Mujer"] * 6], AREA=[*[11] * 7, np.nan, np.nan], dpto=[*[11] * 7, 25, 44],
    zona=[*["Urbano (cabecera)"] * 8, RURAL])
with mock.patch.object(funciones.dd.geih, "load", lambda a, **_: raros):
    d, *fuera = (funciones.leer(2015, z) for z in funciones.ZONAS)
assert d["mes"].tolist() == [2, 3, 4, 5, 6, 7] and d["RAMA2D_R4"].tolist() == [47, 47, 47, 55, 0, 0]
assert d["estado"].tolist() == [*["formal"] * 5, "desempleo"] and d["mujer"].tolist() == [1, 0, 1, 1, 1, 1]
assert d["asalariado"].tolist() == d["asal_formal"].tolist() == [True, False, True, True, True, False]
assert d["salario"].notna().tolist() == [True, False, True, True, False, False] and d["area"].eq(11).all()
assert [x[["mes", "area"]].to_numpy().tolist() for x in fuera] == [[[8, 125]], [[9, 144]]]

# 7. Reponderar solo por área × sexo × edad (04): cada mes de 2026 queda con la participación de cada celda en
# enero–septiembre de 2025 (40 % de mujeres, en dos filas; octubre, con 90 %, no cuenta) y conserva su total
sexos = lambda a, muj: pd.DataFrame([{"anio": a, "mes": m, "area": 11, "edad": 30, "mujer": s, "fex": p}
                                     for m, k in muj.items() for s, p in ((1, k / 2), (1, k / 2), (0, 10 - k))])
ase = m04.solo_area_sexo_edad(sexos(2025, {**dict.fromkeys(range(1, 10), 4), 10: 9}), sexos(2026, {2: 6, 3: 7, 4: 5}))
assert np.allclose(ase.groupby(["mes", "mujer"])["fex"].sum(), [6, 4] * 3)

# 8. Salarios faltantes por celdas (04): el peso de quien no reporta pasa a quien sí reporta en su celda (la formal) y,
# si en la celda no reporta nadie (la informal de mayo), se queda donde está; el no asalariado no cambia
faltan = pd.DataFrame({"area": 11, "mujer": 0, "edad": 30, "educ": "superior", "mes": [5, 5, 5, 5, 6, 6, 6], "fex": [2.0, 3.0, 2.0, 5.0, 1.0, 1.0, 5.0],
                       "asalariado": [True, True, True, False, True, True, False], "asal_formal": [True, True, *[False] * 5],
                       "salario": [2e6, np.nan, np.nan, np.nan, 2e6, np.nan, np.nan]})
assert m04.por_celdas(faltan)["fex"].tolist() == [5, 0, 2, 5, 2, 0, 5]

# 9. Contrafactual con el ciclo (04): si el empleo sigue al PIB en línea recta, el único efecto es el que se añade a 2026;
# con una recta de grado 0 es la especificación principal, cada año normal frente a los otros once
pib = pd.Series(np.random.default_rng(1).normal(size=13), index=[*NORMALES, 2026])
cambio = pd.Series({**{str(n): 1 + 2 * pib[n] for n in NORMALES}, "2026_cf": 1 + 2 * pib[2026] + 0.5})
e = m04.con_recta(cambio, pib, 1)
assert np.isclose(e["2026_cf"], 0.5) and np.allclose(e.drop("2026_cf"), 0)
assert np.allclose(m04.con_recta(cambio, pib, 0), m02.contra_normales(cambio.to_frame().T).iloc[0])

# 9b. El PIB y la inflación de los anexos son los que publica el DANE: tasa año corrido al tercer trimestre y variación anual
assert (100 * m04.pib_ene_sep()[[2019, 2025, 2026]]).round(2).tolist() == [3.22, 2.75, 2.05]
assert [round(100 * funciones.inflacion_dic()[a], 2) for a in (2022, 2023, 2024)] == [13.12, 9.28, 5.2]

# 9c. Los rasgos de Bogotá y del resto (04) en 2025, con cinco asalariados, un independiente y un inactivo en dos meses, y uno de enero
m, n = SMLV[2025], SMLV[2026]
d = pd.DataFrame([(5, 2, "formal", True, m), (5, 1, "formal", True, 1.2 * m), (6, 4, "informal", True, 0.95 * m), (6, 1, "formal", True, np.nan),
                  (6, 1, "informal", False, np.nan), (6, 1, "inactividad", False, np.nan), (1, 50, "formal", True, 9 * m)],
                 columns=["mes", "fex", "estado", "asalariado", "salario"])
x = m04.describir(d.assign(asal_formal=d["asalariado"] & d["estado"].eq("formal")), "prueba", 0.9 * n / m)   # con la inflación, m queda en 0,9 n
assert np.allclose(list(x.values())[1:], [5e-6, 4 / 9, 4 / 8, m, 3.2 / 3 * m, 0.95 * m, 1, 1, 4 / 7, 6 / 7])

# 10. Reponderación simétrica (04): si la educación sube lo mismo todos los años y solo trabajan los que tienen superior,
# fijar solo la de 2026 da una caída igual a esa subida, y fijar la de todos los años da cero
def escalera(a):
    d = pd.concat([celdas.assign(sup=s, fex=x) for s, x in ((True, 0.2 + (a - 2010) / 100), (False, 0.8 - (a - 2010) / 100))])
    return d.assign(anio=a, P3042=np.where(d["sup"], 10, 3), educ=np.where(d["sup"], "superior", "secundaria"), asalariado=d["sup"],
                    asal_formal=d["sup"], estado=np.where(d["sup"], "formal", "inactividad"), P6430=np.where(d["sup"], 1, np.nan), salario=np.where(d["sup"], 0.9 * SMLV[a], np.nan))


sube = {a: escalera(a) for a in ANIOS}
total = lambda res: m02.efectos(res, "formal")["2026_cf"] * res.query("evento == '2026_cf' and grupo == 'formal'")["bajo_minimo_antes"].iloc[0]
with np.errstate(invalid="ignore", divide="ignore"):   # no hay informales: su salario medio es 0 / 0
    fija = m02.con_composicion_fija(sube)
    assert fija["2026_cf"]["anio"].eq(2026).all()   # con 2025 en su lugar los efectos de aquí serían los mismos
    solo_2026 = m02.estimar(fija, PRECIOS)[0]
    assert np.isclose(total(solo_2026), -0.01)
    for detallada in (False, True):
        post = m04.a_la_anterior(sube, detallada)
        assert np.isclose(total(m02.estimar(sube, PRECIOS, post=post)[0]), 0)
# con `detallada`, desde 2023 fija también los títulos dentro de la educación superior (P3042), que `educ` no distingue
titulos = {a: pd.concat([celdas.assign(P3042=k, fex=w) for k, w in ((10, 1.0), (11, a - 2009.0))]).assign(anio=a, educ="superior") for a in ANIOS}
once = lambda d: np.average(d["P3042"].eq(11), weights=d["fex"])
for detallada in (False, True):
    post = m04.a_la_anterior(titulos, detallada)
    assert all(post[t]["anio"].eq(t).all() and np.isclose(once(post[t]), once(titulos[t - 1 if detallada and t >= 2023 else t])) for t in [*NORMALES, 2026])
# 10b. Los efectos por estado (08): si en 2026 no sube el empleo formal, que sube 0,01 cada año, el efecto es −0,01
e = m08.efectos(sube | {"2026_cf": escalera(2025)})
assert np.allclose(e.loc[["asal_formal", "ocupados", "inactividad"], ["2026_cf", "2015", "nivel_2025"]], [[-0.01, 0, 0.35], [-0.01, 0, 0.35], [0.01, 0, 0.65]])

# 11. La banda de la elasticidad (11): con efecto salarial nulo en los años normales es la banda del empleo sobre el salario
# de 2026, y no tiene fin si un año normal tiene un efecto salarial mayor
emp = {**{n: 0.05 * (-1) ** n for n in NORMALES}, "2026_cf": -0.02}
sal = {**dict.fromkeys(NORMALES, 0.0), "2026_cf": 0.1}
assert np.allclose(m11.banda_elasticidad(emp, sal), (-0.7, 0.3), atol=0.002)
assert np.isnan(m11.banda_elasticidad(emp, {**sal, 2015: 0.2})).all()
emp, sal = {**dict.fromkeys(NORMALES, 0.05), "2026_cf": -0.02}, {**dict.fromkeys(NORMALES, 0.02), "2026_cf": 0.1}
assert np.allclose(m11.banda_elasticidad(emp, sal), (-0.875, 0.25), atol=0.002)   # |0,02 + 0,1 t| <= |0,05 − 0,02 t|
assert np.allclose(m11.banda_elasticidad({k: -v for k, v in emp.items()}, sal), (-0.25, 0.875), atol=0.002)

# 11b. Las partes por educación (11): los de superior pasan de 50 a 60 %, y trabajan 60 y 70 % de ellos y 20 y 10 % del resto
d0, d1 = (pd.DataFrame([(5, e, y, "informal", False, p) for e, y, p in (("superior", True, s * u), ("superior", False, s * (1 - u)),
                        ("secundaria", True, (1 - s) * v), ("secundaria", False, (1 - s) * (1 - v)))],
                       columns=["mes", "educ", "asalariado", "estado", "asal_formal", "fex"]) for s, u, v in ((0.5, 0.6, 0.2), (0.6, 0.7, 0.1)))
x = m11.partes(d0, d1, "todos")
assert np.allclose([x["superior"], x["secundaria o menos"], x["composicion"], x["total"]], [0.055, -0.045, 0.05, 0.06])

# 12. «Sin salarios redondos» (02) deja a quien gana el mínimo aunque sea múltiplo de 500.000, como en 2022
d = pd.DataFrame({"anio": 2022, "asalariado": True, "asal_formal": True, "salario": [SMLV[2022], 1_500_000, 1_100_000, np.nan]})
assert SMLV[2022] == 1_000_000 and m02.sin_redondos(d)["asalariado"].tolist() == [True, False, True, True]
# y «sin comercio ni alojamiento» quita las divisiones 45–47 y 55–56 de los asalariados y de los formales
d = pd.DataFrame({"RAMA2D_R4": [44, 45, 46, 47, 48, 54, 55, 56, 57, np.nan, 10], "asalariado": [*[True] * 10, False], "asal_formal": [False, *[True] * 9, False]})
quedan = np.array([True, False, False, False, True, True, False, False, True, True, False])
assert (m02.sin_comercio(d)[["asalariado", "asal_formal"]].to_numpy() == np.c_[quedan, quedan & d["asal_formal"]]).all()

# 12b. El deflactor es el IPC medio de enero a agosto: los salarios de febrero–septiembre son los del mes anterior
with mock.patch.object(funciones, "ipc", lambda: pd.Series({(2024, k): float(k) for k in range(1, 13)})):
    assert funciones.ipc_ene_ago([2024]) == {2024: 4.5}

# 13. Quien no reporta ingreso se reparte como los que sí, y el familiar sin remuneración no gana el mínimo (06); no cuentan
# quien gana más o menos que el mínimo, el de enero ni el inactivo
d = pd.DataFrame({"estado": [*["informal"] * 4, "formal", "informal", "inactividad"], "mes": [5, 5, 6, 6, 6, 1, 5], "fex": 1.0, "P6430": [4, 4, 4, 6, 4, 4, np.nan],
                  "INGLABO": [SMLV[2026], 3e6, np.nan, np.nan, 1e6, SMLV[2026], np.nan]})
x = m06.fila(d, 2026)
assert np.allclose([x["gana_minimo"], x["ocupados_millones"]], [1 / 4, 2.5e-6])

# 14. Los deciles de 01 (tablas 2, 3 y A2): con pesos, el decil sale de la masa acumulada y no del número de personas
x, w = np.arange(1.0, 12), np.array([1.0] * 9 + [0.5, 0.5])   # las dos últimas personas suman el décimo decil
assert np.allclose(m01.medias_decil(x, w), [*range(1, 10), 10.5])
assert m01.limites_decil(x, w)[[0, 9]].tolist() == [[1, 1], [10, 11]]
d = pd.concat([anio(2024), anio(2024, 3 * R).assign(mes=1)])   # solo cuentan los formales de febrero–septiembre: 5 salarios por decil
d["salario"] = d["salario"].where(d["asal_formal"], 3 * d["salario"])
assert np.allclose(m01.deciles(d)[1][[0, 9]] / SMLV[2024], [R[[0, 4]], R[[-5, -1]]])

# 15. Los indicadores de 01 (figura 2, § 2.4 y tabla A1), con nueve asalariados de tiempo completo o parcial, cuatro independientes,
# un desempleado y un inactivo en mayo, y un asalariado de enero que no cuenta
m0, m = SMLV[2023], SMLV[2024]
d = pd.DataFrame([  # mes, fex, estado, P6430, P6920, salario, horas, meses en la empresa
    (5, 1, "formal", 1, 1, 0.9 * m0, 40, 1), (5, 2, "formal", 1, 1, m0, 40, 5), (5, 3, "formal", 1, 1, m, 40, 12),
    (5, 4, "formal", 1, 1, 2 * m, 40, 12), (5, 10, "formal", 1, 1, m, 39, 1), (5, 2, "informal", 1, 2, m, 40, 12),
    (5, 3, "formal", 4, 1, np.nan, 40, 12), (5, 1, "informal", 5, 2, np.nan, 40, 12), (5, 4, "desempleo", *[np.nan] * 5),
    (5, 10, "inactividad", *[np.nan] * 5), (1, 100, "formal", 1, 1, 0.5 * m0, 40, 12),
    (5, 6, "formal", 5, 3, np.nan, 40, 12),   # un independiente pensionado: no cotiza ni deja de cotizar
    (5, 5, "formal", 1, 1, np.nan, 40, 12), (5, 4, "informal", 1, 2, 2 * m, 20, 12),   # sin salario reportado; tiempo parcial
    (5, 7, "formal", 1, 1, 3 * m, np.nan, np.nan), (5, 1, "informal", 4, 2, np.nan, 40, 12)],   # sin horas ni antigüedad; cuenta propia
    columns=["mes", "fex", "estado", "P6430", "P6920", "salario", "P6800", "P6426"]).assign(anio=2024)
d["asalariado"], d["asal_formal"] = d["P6430"].eq(1), d["P6430"].eq(1) & d["P6920"].eq(1)
ind = m01.indicadores(d)
v = m01.niveles(m01.sumas(d, ind), ind, "").set_index("indicador")["valor"]
espera = {"bajo_min_formal": 0.3, "bajo_ant_formal": 0.1, "entre_formal": 0.2, "en_min_formal": 0.3, "sobre_formal": 0.4,
          "en_min_asalariados": 5 / 12, "en_min_informal": 1, "cotiza_indep": 3 / 5, "horas_formal": 39.5, "contratado_en_el_anio": 11 / 20,
          "ocupados_cotizan": 35 / 43}
assert np.allclose(v[list(espera)], list(espera.values()))
# los seis estados de 08 (tabla 8) con la misma gente; el patrón va en otros ocupados
assert np.allclose(m08.estados(d), np.array([32, 6, 4, 7, 4, 10]) / 63)
# los asalariados informales y los cuenta propia (§ 6.1), de los que solo el primero es formal
assert m02.grupos(d)["informal"].nonzero()[0].tolist() == [5, 13]
x = m08.como_cuenta_propia(d.assign(INGLABO=1e6))
assert [x.index[v].tolist() for v in (x["asalariado"], x["asal_formal"], x["salario"].notna())] == [[6, 15], [6], [6, 15]]
assert m08.como_cuenta_propia(d.assign(INGLABO=0.0))["salario"].isna().all()   # quien reporta cero se reparte como quien no reporta

# 15a. La fracción con educación superior (01, § 4.3): enero no cuenta, y desde 2025 va también por edad y área
d = pd.DataFrame({"mes": [5, 5, 1], "edad": [20, 60, 60], "area": [11, 5, 5], "fex": [1.0, 3.0, 9.0], "educ": ["superior", "secundaria o menos", "superior"]})
x = m01.fracciones(d, 2025).set_index("categoria")
assert x["superior"].to_dict() == {"todas": 0.25, "15–24": 1, "55 o más": 0, "11": 1, "5": 0} and x.loc["todas", "poblacion"] == 4
assert m01.fracciones(d, 2024)["dimension"].tolist() == ["total"]

# 15b. La prueba de balance (09), con ocho viviendas de peso 1, 2, 4… y una de enero: los estratos 0 y 9 y 98 cuartos no cuentan
d = pd.DataFrame({"mes": [*[5] * 8, 1], "fex": [*(2.0 ** np.arange(8)), 500], "educ": ["superior", *["secundaria o menos"] * 7, "superior"],
                  "P4030S1A1": [1, 2, 3, 4, 5, 6, 9, 0, 1], "P5090": [1, 2, 3, 4, 5, 3, 1, 4, 3], "P5000": [1, 20, 98, 2, 2, 2, 2, 99, 9]})
assert np.allclose(m09.indicadores(d), [1 / 255, 3 / 63, 56 / 63, 67 / 255, 36 / 255, 281 / 123])

# 16. La simulación de § 8 (12): sin correlación entre años, 2026 queda como el más extremo una de cada 13 veces, más o menos
# (no es exacto: su contrafactual promedia 12 años y no 11), y con correlación, más
assert np.isclose(m12.falso_extremo(0.0, 50_000), 1 / 13, atol=0.01) and m12.falso_extremo(0.6, 50_000) > 0.1
z = np.random.default_rng(0).standard_normal((2_000, 13))   # la misma cuenta, simulación por simulación
assert np.isclose(m12.falso_extremo(0.0, 2_000), np.mean([
    abs(v[-1] - v[:-1].mean()) > max(abs(v[i] - np.delete(v[:-1], i).mean()) for i in range(12)) for v in z]))

print("prueba_estimador: todo bien")

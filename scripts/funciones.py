"""Funciones que comparten los scripts: rutas de la GEIH y los insumos, la GEIH 2010–2026 a nivel persona, la
reponderación por composición educativa, el IPC y los indicadores del mercado laboral en niveles.

Los scripts de esta carpeta lo importan con `import funciones`.
"""
import hashlib
import os
from pathlib import Path

import dane_data as dd
import numpy as np
import pandas as pd

# las salidas se generan con la versión que fija requirements.lock (un dane-data editable puede ir por delante)
assert dd.__version__ == "0.6.1", f"dane-data {dd.__version__}: las salidas usan la 0.6.1 (commit 202cdb1)"

RAIZ = Path(__file__).resolve().parents[1]   # raíz del repositorio
GEIH = RAIZ / "data" / "GEIH"           # data/ (GEIH original, desde 2021) y empalme/ (series de empalme 2010–2020)
INSUMOS = RAIZ / "data"                 # anexos del IPC y del PIB; versionados por una excepción en .gitignore
SALIDA = RAIZ / "output"
CACHE = RAIZ / "data" / "cache"         # lo que devuelve cargar(); se puede borrar
SMLV = dd.SMLV
# 13 áreas principales + 10 ciudades (las 23 de la GEIH); se excluyen las otras 9 capitales
AREAS_23 = [5, 8, 11, 13, 15, 17, 18, 19, 20, 23, 27, 41, 44, 47, 50, 52, 54, 63, 66, 68, 70, 73, 76]
MESES_2026 = range(1, 10)               # enero–septiembre 2026 disponibles
MESES = range(2, 10)                    # febrero–septiembre: la encuesta pregunta el salario del mes anterior
# años normales: sin pandemia y con t − 1 en el mismo marco muestral (empalme 2011–2019, marco 2018 desde 2023)
NORMALES = [*range(2011, 2020), *range(2023, 2026)]


def b(s) -> np.ndarray:
    """Máscara booleana sin NA (dane-data y pandas 3 traen enteros y booleanos con NA)."""
    return pd.Series(s).fillna(False).to_numpy(dtype=bool)


# ---------- GEIH 2010–2026 a nivel persona, formalidad por protección social ----------

CRUDAS = ["P6500", "P6426"]                                    # salario y meses en la empresa
COPIAS = ["P6800", "P6430", "P6920", "P6426", "P3042"]
EDUC = {"Ninguno": "primaria_o_menos", "Primaria": "primaria_o_menos", "Secundaria": "secundaria", "Media": "secundaria",
        "Superior": "superior"}


ZONAS = ("23_ciudades", "otras_cabeceras", "rural")


def origen(a: int) -> dict:
    """De qué serie sale el año: el empalme (2010–2020) o los microdatos de su marco."""
    empalme = a in dd.geih.ANIOS_EMPALME
    return {"empalme": empalme, "raiz": GEIH / ("empalme" if empalme else "data")}


def cargar(a: int, zona: str = "23_ciudades", extra: tuple = ()) -> pd.DataFrame:
    """`leer`, guardado en data/cache/. El nombre del archivo lleva un hash de lo que puede cambiar el resultado (este
    archivo, el código de dane-data, la versión de pandas y la ruta dentro de data/GEIH, el tamaño y la fecha de los
    CSV del año): si algo cambia, se lee de nuevo y se borra el anterior."""
    dane = Path(dd.__file__).parent
    csv = {f for m in dd.geih.find_months(a, **origen(a)) for archivos in m.archivos.values() for f in archivos}
    llave = hashlib.sha1(pd.__version__.encode())
    for f in [Path(__file__), *sorted(dane.glob("*.py")), *sorted((dane / "geih").glob("*.py"))]:
        llave.update(f.read_bytes())
    llave.update(repr([(str(f.relative_to(GEIH)), f.stat().st_size, f.stat().st_mtime_ns) for f in sorted(csv)]).encode())
    nombre = "_".join([str(a), zona, *extra])
    ruta = CACHE / f"{nombre}-{llave.hexdigest()[:16]}.parquet"
    if ruta.exists():
        return pd.read_parquet(ruta)
    d = leer(a, zona, extra)
    CACHE.mkdir(exist_ok=True)
    tmp = ruta.with_suffix(f".tmp{os.getpid()}")   # se renombra al terminar: nunca se lee un archivo a medias
    d.to_parquet(tmp)
    for viejo in set(CACHE.glob(f"{nombre}-*.parquet")) - {ruta}:
        viejo.unlink(missing_ok=True)
    tmp.replace(ruta)
    return d


def leer(a: int, zona: str = "23_ciudades", extra: tuple = ()) -> pd.DataFrame:
    """Un año de la GEIH (15 años o más) con los nombres de columna que espera `indicadores` y la formalidad por
    protección social. Hasta 2021 el jornalero es P6430 = 8 y desde 2022 es 7.

    zona: las 23 ciudades; las demás cabeceras municipales (incluidas las otras 9 capitales); o la zona rural (centros
    poblados y rural disperso). Fuera de las 23 ciudades no hay AREA: `area` es 100 + departamento, la unidad con la
    que `reponderar` fija la composición educativa.

    extra: columnas crudas adicionales que se copian tal cual (09 las usa para la prueba de balance).
    """
    # 2026 queda en enero–septiembre aunque haya más meses descargados: las salidas del artículo usan esos meses
    x = dd.geih.load(a, meses=MESES_2026 if a == 2026 else None, columnas=[*CRUDAS, *extra], **origen(a))
    en_23 = pd.to_numeric(x["AREA"], errors="coerce").isin(AREAS_23)
    assert set(MESES_2026) <= set(x["mes"]), f"a {a} le faltan meses de enero–septiembre"   # si no, promediaría menos meses
    # de marzo a noviembre de 2020 AREA trae el departamento también fuera de las ciudades: las 23 no se pueden separar
    assert not b(en_23 & x["zona"].eq("Rural (centros poblados y disperso)")).any(), f"en {a} hay zona rural con AREA de ciudad"
    dentro = {"23_ciudades": en_23, "otras_cabeceras": x["zona"].eq("Urbano (cabecera)") & ~en_23,
              "rural": x["zona"].eq("Rural (centros poblados y disperso)")}[zona]
    x = x[b(dentro) & (x["edad"] >= 15)]
    # CIIU rev. 3 en todo el empalme: la rev. 4 empieza en 2015, no clasifica igual el comercio y 2015 se compara con 2014
    rama = "RAMA2D" if origen(a)["empalme"] else "RAMA2D_R4"
    # col() deja vacía una columna que falta (P3042 antes de 2022); sin estas, el año sale mal en silencio: sin asalariados,
    # sin salarios, con todos los ocupados como informales o sin comercio que quitar
    assert {"P6430", "P6920", "P6500", "P6800", rama} <= set(x.columns), f"a {a} le faltan columnas de la GEIH"
    col = lambda v: pd.to_numeric(x[v], errors="coerce").astype(float) if v in x else pd.Series(np.nan, index=x.index)
    # En los montos, 98 y 99 son «no sabe» y «no informa», y 999.999.999 también es «no informa» (como en dane-data):
    # en enero de 2022 hay 1.355 asalariados con salario de 98 o 99 pesos
    monto = lambda v: col(v).mask(lambda s: s.isin([98, 99]) | (s >= 999_999_999))
    ocupado, desocupado = b(x["ocupado"].eq(1)), b(x["desocupado"].eq(1))
    # Un ocupado sin P6920 cuenta como informal: se tolera poco (el máximo, 0,56 %, es Putumayo en abril–mayo de 2017)
    assert col("P6920")[ocupado].isna().mean() < 0.01, f"en {a} ({zona}) falta P6920 a más del 1 % de los ocupados"
    asal = ocupado & b(col("P6430").isin([1, 2, 3, 8 if a <= 2021 else 7]))
    protegido = b(col("P6920").isin([1, 3]))
    salario = monto("P6500")
    sector = col(rama)
    if rama == "RAMA2D":   # comercio 50–52, hoteles y restaurantes 55; se llevan a divisiones de la rev. 4
        sector = pd.Series(np.select([sector.isin([50, 51, 52]), sector == 55, sector.notna()], [47, 55, 0], np.nan), index=x.index)
    d = pd.DataFrame({
        "anio": a, "mes": x["mes"].astype(int),
        "area": (pd.to_numeric(x["AREA"]) if zona == "23_ciudades" else 100 + x["dpto"]).astype(int), "fex": x["fex"].astype(float), "edad": x["edad"].astype(int),
        "mujer": (x["sexo"] == "Mujer").astype(int),
        # educación armonizada de dane-data (P6210 hasta 2021, P3042 desde 2022), en tres niveles
        "educ": x["nivel_educativo"].map(EDUC).astype("string"),
        "estado": np.select([ocupado & protegido, ocupado, desocupado], ["formal", "informal", "desempleo"], "inactividad"),
        "asalariado": asal, "asal_formal": asal & protegido, "salario": salario.where(asal & (salario > 0)),
        "RAMA2D_R4": sector,
        **{v: col(v) for v in (*COPIAS, *extra)}, "INGLABO": monto("INGLABO")})
    return d.reset_index(drop=True)


# ---------- composición educativa ----------

def celda(d: pd.DataFrame) -> pd.Series:
    """Área × sexo × grupo de edad (15–24, 25–34, 35–44, 45–54, 55 o más): las celdas de `reponderar` y de RR-06 en 04."""
    ed = pd.cut(d["edad"], [14, 24, 34, 44, 54, 200], labels=False)
    return d["area"].astype(str) + "|" + d["mujer"].astype(str) + "|" + ed.astype(str)


def reponderar(d: pd.DataFrame, nivel: pd.Series | None = None, anio: int = 2026) -> pd.DataFrame:
    """Lleva enero–septiembre de 2026 a la composición educativa (P3042 exacto) de enero–septiembre de 2025 dentro de
    cada área × sexo × edad.

    En enero de 2026 salta la fracción con educación superior sin causa documentada (§ 4.3 del artículo). Conserva el
    total de cada área × sexo × edad × mes, de modo que solo cambia la composición educativa.

    nivel: otra clasificación en lugar de P3042, alineada con d (04 la usa para reponderar también por estrato).
    anio: el año que se lleva a la composición del anterior (04 repondera así cada año normal; P3042 solo existe desde
    2022, así que antes hay que pasar `nivel`).
    """
    d = d.copy()
    est = celda(d)
    niv = d["P3042"].fillna(-1).astype(int).astype(str) if nivel is None else nivel.astype(str)

    def proporcion(m):
        n = d.loc[m].groupby([est[m], niv[m]])["fex"].sum()
        return n / n.groupby(level=0).transform("sum")

    d["fex"] = d["fex"].astype(float)
    m, ref = (d["anio"] == anio) & d["mes"].isin(MESES_2026), (d["anio"] == anio - 1) & d["mes"].isin(MESES_2026)
    razon = (proporcion(ref) / proporcion(m)).replace([np.inf, -np.inf], np.nan)
    claves = pd.MultiIndex.from_arrays([est[m], niv[m]])
    factor = pd.Series(razon.reindex(claves).to_numpy(), index=d.index[m]).fillna(1.0)
    original = d.loc[m, "fex"]
    nuevo = original * factor
    grupo = [est[m], d.loc[m, "mes"]]
    nuevo *= original.groupby(grupo).transform("sum") / nuevo.groupby(grupo).transform("sum")
    d.loc[m, "fex"] = nuevo
    return d


# ---------- precios ----------

def ipc() -> pd.Series:
    """Índice de precios al consumidor del DANE por (año, mes), del anexo descargado en data/."""
    x = pd.read_excel(INSUMOS / "anex-IPC-Indices-sep2026.xlsx", header=None)
    cab = x.index[x[0].astype(str).str.strip().eq("Mes")][0]
    t = x.iloc[cab + 1:cab + 13].set_index(0)
    # sin esto, una fila de más en un anexo nuevo correría todos los meses sin fallar
    assert t.index[0].strip() == "Enero" and t.index[-1].strip() == "Diciembre", "el anexo del IPC cambió de forma"
    t.columns = x.iloc[cab, 1:].astype(float).astype(int)
    t.index = range(1, 13)
    return t.stack().astype(float).rename_axis(["mes", "anio"]).swaplevel().sort_index()


def ipc_ene_ago(anios) -> dict:
    """IPC medio de enero a agosto de cada año: los meses a los que se refieren los salarios de febrero–septiembre (MESES
    corridos un mes atrás)."""
    p = ipc()
    return {a: p.loc[(a, slice(MESES[0] - 1, MESES[-1] - 1))].mean() for a in anios}


def inflacion_dic() -> dict:
    """Inflación diciembre–diciembre del IPC del DANE."""
    p = ipc()
    return {a: p.loc[(a, 12)] / p.loc[(a - 1, 12)] - 1 for a in range(2004, 2026)}


# ---------- indicadores del mercado laboral en niveles ----------
# Ventana febrero–septiembre (MESES), la de todo el artículo: P6500 es el salario del mes anterior. "En el mínimo" es ±5 %; tiempo completo es 40 horas o más a la semana.

TOL = 0.05
ESTADOS = ["formal", "informal", "desempleo", "inactividad"]
BANDAS = ["bajo_ant", "entre", "en_min", "sobre"]


def indicadores(d: pd.DataFrame, smlmv: dict) -> dict:
    """{nombre: (universo, valor)}, alineados con las filas de d. Valor 0/1, salvo las horas."""
    w, horas = d["salario"], d["P6800"]
    m, m0 = d["anio"].map(smlmv), (d["anio"] - 1).map(smlmv)
    asal = b(d["asalariado"]) & b(w.notna())
    af = b(d["asal_formal"]) & b(w.notna())
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind = {}

    # Incumplimiento y concentración en el mínimo: asalariados de tiempo completo (la ventana la pone `niveles`)
    tc = b(horas.ge(40))
    bandas = {"bajo_ant": b(w < (1 - TOL) * m0), "entre": b(w >= (1 - TOL) * m0) & b(w < (1 - TOL) * m),
              "en_min": b(w >= (1 - TOL) * m) & b(w < (1 + TOL) * m), "sobre": b(w >= (1 + TOL) * m)}
    for g, u in (("asalariados", asal & tc), ("formal", af & tc), ("informal", asal & b(d["estado"].eq("informal")) & tc)):
        ind[f"bajo_min_{g}"] = (u, bandas["bajo_ant"] | bandas["entre"])
        for k in BANDAS:
            ind[f"{k}_{g}"] = (u, bandas[k])

    # Independientes que cotizan a pensión (sin los ya pensionados)
    indep = ocupado & b(d["P6430"].isin([4, 5])) & b(d["P6920"].isin([1, 2]))
    ind["cotiza_indep"] = (indep, b(d["P6920"].eq(1)))

    # Asalariados formales: horas y contrataciones del año
    ind["horas_formal"] = (af & b(horas.notna()), horas.fillna(0).to_numpy(dtype=float))
    ind["contratado_en_el_anio"] = (af & b(d["P6426"].notna()), b(d["P6426"] < d["mes"]))

    # Estados laborales de toda la población en edad de trabajar
    todos = np.ones(len(d), dtype=bool)
    for e in ESTADOS:
        ind[e] = (todos, b(d["estado"].eq(e)))
    return ind


def sumas(d: pd.DataFrame, ind: dict) -> pd.DataFrame:
    """Numerador y denominador ponderados de cada indicador por año × mes."""
    x = d[["anio", "mes"]].copy()
    f = d["fex"].to_numpy(dtype=float)
    for k, (u, v) in ind.items():
        x[f"d_{k}"] = f * u
        x[f"n_{k}"] = f * u * v
    return x.groupby(["anio", "mes"], as_index=False).sum()


def niveles(sm: pd.DataFrame, ind: dict, variante: str) -> pd.DataFrame:
    """Nivel de cada indicador por año, en la ventana febrero–septiembre (MESES)."""
    x = sm[sm["mes"].isin(MESES)].groupby("anio").sum(numeric_only=True)
    t = pd.DataFrame({k: x[f"n_{k}"] / x[f"d_{k}"].where(x[f"d_{k}"] > 0) for k in ind})
    return t.reset_index().melt("anio", var_name="indicador", value_name="valor").assign(variante=variante)


cuantil = dd.weighted_quantile   # cuantil(valores, pesos, q): el menor valor cuya masa acumulada alcanza q


def _decil(x: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """x y w ordenados por x, y el decil ponderado (0–9) de cada observación, por el punto medio de su peso acumulado."""
    o = np.argsort(x)
    x, w = x[o], w[o]
    return x, w, np.minimum((np.cumsum(w) - 0.5 * w) / w.sum() * 10, 9.999).astype(int)


def medias_decil(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Media ponderada de x por decil de x."""
    x, w, d_ = _decil(x, w)
    return np.bincount(d_, weights=w * x, minlength=10) / np.bincount(d_, weights=w, minlength=10)


def limites_decil(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Mínimo y máximo de x en cada decil de x (los mismos deciles de medias_decil), como arreglo 10 × 2."""
    x, _, d_ = _decil(x, w)
    return np.array([[x[d_ == k].min(), x[d_ == k].max()] for k in range(10)])

"""Código que comparten los dos diseños, did/ y tramos/: rutas de la GEIH y los insumos, la GEIH 2007–2026 a nivel
persona, la reponderación por composición educativa, el IPC y los indicadores del mercado laboral en niveles.

Los scripts de did/scripts/ y tramos/scripts/ lo importan añadiendo esta carpeta a sys.path. Ninguno de los dos
diseños importa nada del otro.
"""
from pathlib import Path

import dane_data as dd
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent
GEIH = RAIZ / "data" / "GEIH"           # data/ (GEIH 2007–2026) y empalme/ (series de empalme 2010–2020)
INSUMOS = RAIZ / "data"                 # anexo del IPC; versionado por una excepción en .gitignore
SMLV = dd.SMLV
# 13 áreas principales + 10 ciudades (las 23 de la GEIH); se excluyen las otras 9 capitales
AREAS_23 = [5, 8, 11, 13, 15, 17, 18, 19, 20, 23, 27, 41, 44, 47, 50, 52, 54, 63, 66, 68, 70, 73, 76]
MESES_2026 = range(1, 9)                # enero–agosto 2026 disponibles


def b(s) -> np.ndarray:
    """Máscara booleana sin NA (dane-data y pandas 3 traen enteros y booleanos con NA)."""
    return pd.Series(s).fillna(False).to_numpy(dtype=bool)


# ---------- GEIH 2007–2026 a nivel persona, formalidad por protección social ----------

CRUDAS = ["P6500", "P6510", "P6585S2", "P6590", "P6600", "P6440", "P6450", "P6460", "P6426", "P6170", "P6008",
          "P6100", "P6870", "P3069"]
COPIAS = ["P6800", "P6430", "P6920", "INGLABO", "P6426", "P6510", "P6585S2", "P6590", "P6600", "P6440", "P6450", "P6460",
          "P6170", "P6008", "P6100", "P3042"]
EDUC = {"Ninguno": "primaria_o_menos", "Primaria": "primaria_o_menos", "Secundaria": "secundaria", "Media": "secundaria",
        "Superior": "superior"}


ZONAS = ("23_ciudades", "otras_cabeceras", "rural")


def cargar(a: int, zona: str = "23_ciudades") -> pd.DataFrame:
    """Un año de la GEIH (15 años o más) con los nombres de columna que espera `indicadores` y la formalidad por
    protección social. Hasta 2021 el jornalero es P6430 = 8 y desde 2022 es 7.

    zona: las 23 ciudades; las demás cabeceras municipales (incluidas las otras 9 capitales); o la zona rural (centros
    poblados y rural disperso). Fuera de las 23 ciudades no hay AREA: `area` es 100 + departamento, la unidad con la
    que `reponderar` fija la composición educativa.
    """
    empalme = a in dd.geih.ANIOS_EMPALME
    x = dd.geih.load(a, columnas=CRUDAS, empalme=empalme, raiz=GEIH / ("empalme" if empalme else "data"))
    en_23 = pd.to_numeric(x["AREA"], errors="coerce").isin(AREAS_23)
    dentro = {"23_ciudades": en_23, "otras_cabeceras": x["zona"].eq("Urbano (cabecera)") & ~en_23,
              "rural": x["zona"].eq("Rural (centros poblados y disperso)")}[zona]
    x = x[b(dentro) & (x["edad"] >= 15)]
    col = lambda v: pd.to_numeric(x[v], errors="coerce").astype(float) if v in x else pd.Series(np.nan, index=x.index)
    ocupado, desocupado = b(x["ocupado"].eq(1)), b(x["desocupado"].eq(1))
    asal = ocupado & b(col("P6430").isin([1, 2, 3, 8 if a <= 2021 else 7]))
    protegido = b(col("P6920").isin([1, 3]))
    salario = col("P6500")
    r4, r3 = col("RAMA2D_R4"), col("RAMA2D")
    # CIIU rev. 3 (hasta 2014): comercio 50–52, hoteles y restaurantes 55; se llevan a divisiones de la rev. 4
    sector = r4 if r4.notna().any() else pd.Series(np.select([r3.isin([50, 51, 52]), r3 == 55, r3.notna()], [47, 55, 0], np.nan), index=x.index)
    d = pd.DataFrame({
        "anio": a, "mes": x["mes"].astype(int), "DIRECTORIO": x["DIRECTORIO"], "SECUENCIA_P": x["SECUENCIA_P"],
        "area": (pd.to_numeric(x["AREA"]) if zona == "23_ciudades" else 100 + x["dpto"]).astype(int), "fex": x["fex"].astype(float), "edad": x["edad"].astype(int),
        "mujer": (x["sexo"] == "Mujer").astype(int), "jefe": b(col("P6050").eq(1)).astype(int),
        # educación armonizada de dane-data (P6210 hasta 2021, P3042 desde 2022), en los tres niveles de las celdas
        "educ": x["nivel_educativo"].map(EDUC).astype("string"),
        "estado": np.select([ocupado & protegido, ocupado, desocupado], ["formal", "informal", "desempleo"], "inactividad"),
        "asalariado": asal, "asal_formal": asal & protegido, "salario": salario.where(asal & (salario > 0)),
        "P3069": col("P3069") if "P3069" in x else col("P6870"),      # mismas categorías hasta 100 personas
        "RAMA2D_R4": sector, "celda": "todas", "mitad_medicion": False,   # llaves por las que agrupa `sumas`
        **{v: col(v) for v in COPIAS}})
    return d.reset_index(drop=True)


# ---------- composición educativa ----------

def reponderar(d: pd.DataFrame, solo_2026: bool = True) -> pd.DataFrame:
    """Fija la composición educativa (P3042 exacto) dentro de cada área × sexo × edad.

    En enero de 2026 salta la fracción con educación superior sin causa documentada.
    solo_2026=True lleva 2026 a la composición de enero–agosto de 2025; False lleva todos los años a la media
    de 2022–2025, porque 2025 también queda por debajo de 2024. Conserva el total de cada área × sexo × edad × mes,
    de modo que solo cambia la composición educativa.
    """
    d = d.copy()
    ed = pd.cut(d["edad"], [14, 24, 34, 44, 54, 200], labels=False)
    est = d["area"].astype(int).astype(str) + "|" + d["mujer"].astype(str) + "|" + ed.astype(str)
    niv = d["P3042"].fillna(-1).astype(int).astype(str)

    def proporcion(m):
        n = d.loc[m].groupby([est[m], niv[m]])["fex"].sum()
        return n / n.groupby(level=0).transform("sum")

    d["fex"] = d["fex"].astype(float)
    if solo_2026:
        pares = [(d["anio"] == 2026, (d["anio"] == 2025) & d["mes"].isin(MESES_2026))]
    else:
        pares = [(d["anio"] == a, d["anio"].between(2022, 2025)) for a in sorted(d["anio"].unique())]
    original = d["fex"].copy()
    for m, ref in pares:
        razon = (proporcion(ref) / proporcion(m)).replace([np.inf, -np.inf], np.nan)
        claves = pd.MultiIndex.from_arrays([est[m], niv[m]])
        factor = pd.Series(razon.reindex(claves).to_numpy(), index=d.index[m]).fillna(1.0)
        nuevo = original[m] * factor
        grupo = [est[m], d.loc[m, "mes"]]
        nuevo *= original[m].groupby(grupo).transform("sum") / nuevo.groupby(grupo).transform("sum")
        d.loc[m, "fex"] = nuevo
    return d


# ---------- precios ----------

def ipc() -> pd.Series:
    """Índice de precios al consumidor del DANE por (año, mes), del anexo descargado en insumos/."""
    x = pd.read_excel(INSUMOS / "anex-IPC-Indices-sep2026.xlsx", header=None)
    cab = x.index[x[0].astype(str).str.strip().eq("Mes")][0]
    t = x.iloc[cab + 1:cab + 13].set_index(0)
    t.columns = x.iloc[cab, 1:].astype(float).astype(int)
    t.index = range(1, 13)
    return t.stack().astype(float).rename_axis(["mes", "anio"]).swaplevel().sort_index()


def inflacion_dic() -> dict:
    """Inflación diciembre–diciembre del IPC del DANE."""
    p = ipc()
    return {a: p.loc[(a, 12)] / p.loc[(a - 1, 12)] - 1 for a in range(2004, 2026)}


# ---------- indicadores del mercado laboral en niveles ----------
# Ventana enero–junio (desde julio cambian la jornada y los recargos); los de salario usan febrero–junio, porque
# P6500 es el salario del mes anterior. "En el mínimo" es ±5 %; tiempo completo es 40 horas o más a la semana.

CELDA_MES = ["celda", "anio", "mes", "mitad_medicion"]
MESES = range(1, 7)
TOL = 0.05
ESTADOS = ["formal", "informal", "desempleo", "inactividad"]
BANDAS = ["bajo_ant", "entre", "en_min", "sobre"]


def indicadores(d: pd.DataFrame, smlmv: dict, tol: float = TOL) -> dict:
    """{nombre: (universo, valor)}, alineados con las filas de d. Valor 0/1, salvo las horas."""
    si = lambda col, v=1: b(d[col].eq(v))
    w, horas = d["salario"], d["P6800"]
    m, m0 = d["anio"].map(smlmv), (d["anio"] - 1).map(smlmv)
    asal = b(d["asalariado"]) & b(w.notna())
    af = b(d["asal_formal"]) & b(w.notna())
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind = {}

    # Incumplimiento y concentración en el mínimo: asalariados de tiempo completo, febrero–junio
    tc = b(horas.ge(40)) & b(d["mes"] >= 2)
    bandas = {"bajo_ant": b(w < (1 - tol) * m0), "entre": b(w >= (1 - tol) * m0) & b(w < (1 - tol) * m),
              "en_min": b(w >= (1 - tol) * m) & b(w < (1 + tol) * m), "sobre": b(w >= (1 + tol) * m)}
    for g, u in (("asalariados", asal & tc), ("formal", af & tc), ("informal", asal & b(d["estado"].eq("informal")) & tc)):
        ind[f"bajo_min_{g}"] = (u, bandas["bajo_ant"] | bandas["entre"])
        for k in BANDAS:
            ind[f"{k}_{g}"] = (u, bandas[k])

    # Independientes que cotizan a pensión (sin los ya pensionados), por ingreso en mínimos del año
    indep = ocupado & b(d["P6430"].isin([4, 5])) & b(d["P6920"].isin([1, 2]))
    r = d["INGLABO"] / m
    ind["cotiza_indep"] = (indep, si("P6920"))
    for k, u in (("menos_de_1", b(r > 0) & b(r < 1)), ("de_1_a_2_5", b(r >= 1) & b(r < 2.5)), ("mas_de_2_5", b(r >= 2.5))):
        ind[f"cotiza_indep_{k}"] = (indep & u, si("P6920"))

    # Asalariados formales: horas, contrataciones del año, tamaño de empresa y sector
    ind["horas_formal"] = (af & b(horas.notna()), horas.fillna(0).to_numpy(dtype=float))
    ind["parcial_formal"] = (af & b(horas.notna()), b(horas < 40))
    ind["contratado_en_el_anio"] = (af & b(d["P6426"].notna()) & b(d["mes"] >= 2), b(d["P6426"] < d["mes"]))
    ind["empresa_hasta_10"] = (af & b(d["P3069"].notna()), b(d["P3069"] <= 4))
    ind["empresa_mas_50"] = (af & b(d["P3069"].notna()), b(d["P3069"] >= 8))
    ind["comercio_alojamiento"] = (af & b(d["RAMA2D_R4"].notna()), b(d["RAMA2D_R4"].isin([45, 46, 47, 55, 56])))

    # Todos los asalariados: calidad del empleo
    ind["contrato_escrito"] = (asal, si("P6440") & si("P6450", 2))
    ind["contrato_indefinido"] = (asal, si("P6440") & si("P6460"))
    ind["horas_extra"] = (asal, si("P6510"))
    ind["pago_en_especie"] = (asal, si("P6590") | si("P6600"))
    ind["auxilio_transporte"] = (asal, si("P6585S2"))

    # Jóvenes de 15 a 24 años y estados laborales de toda la población en edad de trabajar
    joven = b(d["edad"] <= 24)
    ind["joven_asiste"] = (joven, si("P6170"))
    ind["joven_nini"] = (joven, ~si("P6170") & ~ocupado)
    todos = np.ones(len(d), dtype=bool)
    for e in ESTADOS:
        ind[e] = (todos, b(d["estado"].eq(e)))
    return ind


def sumas(d: pd.DataFrame, ind: dict) -> pd.DataFrame:
    """Numerador y denominador ponderados de cada indicador por celda × año × mes × mitad."""
    x = d[CELDA_MES].copy()
    f = d["fex"].to_numpy(dtype=float)
    for k, (u, v) in ind.items():
        x[f"d_{k}"] = f * u
        x[f"n_{k}"] = f * u * v
    return x.groupby(CELDA_MES, as_index=False).sum()


def niveles(sm: pd.DataFrame, ind: dict, variante: str, por: list[str]) -> pd.DataFrame:
    x = sm[sm["mes"].isin(MESES)] if por == ["anio"] else sm
    x = x.groupby(por).sum(numeric_only=True)
    t = pd.DataFrame({k: x[f"n_{k}"] / x[f"d_{k}"].where(x[f"d_{k}"] > 0) for k in ind})
    return t.reset_index().melt(por, var_name="indicador", value_name="valor").assign(variante=variante)


def incidencia(d: pd.DataFrame, c02, exps) -> pd.DataFrame:
    """Dónde viven los asalariados formales al alcance del alza, por decil de ingreso laboral per cápita del hogar.

    c02: objeto con `alza(s)` y `SMLMV`. Año base de cada alza, febrero–diciembre. La ganancia es mecánica: el aumento
    que exige el nuevo mínimo, sin respuesta de empleo ni de otros salarios.
    """
    filas = []
    for s in exps:
        x = d[(d["anio"] == s - 1) & (d["mes"] >= 2)]
        a = c02.alza(s)
        r = x["salario"] / c02.SMLMV[s - 1]
        afectado = b(x["asal_formal"]) & b(r <= 1 + a)
        ganancia = np.where(afectado, x["salario"] * ((1 + a) / np.maximum(r, 1.0) - 1), 0.0)
        h = (x.assign(afectado=afectado, ganancia=ganancia).groupby(["mes", "DIRECTORIO", "SECUENCIA_P"])
             .agg(fex=("fex", "first"), n=("P6008", "first"), ing=("INGLABO", "sum"), afectados=("afectado", "sum"),
                  ganancia=("ganancia", "sum")))
        h = h[h["n"] > 0].copy()                        # unos pocos hogares de 2010–2021 no traen el tamaño del hogar
        h["pc"] = h["ing"] / h["n"]
        h["w"] = h["fex"] * h["n"]                      # personas del hogar, incluidos los menores de 15 años
        h = h.sort_values("pc")
        h["decil"] = np.minimum((h["w"].cumsum() - 0.5 * h["w"]) / h["w"].sum() * 10, 9.999).astype(int) + 1
        h = h.assign(wa=h["fex"] * h["afectados"], wg=h["fex"] * h["ganancia"], wpc=h["w"] * h["pc"],
                     wcon=h["w"] * (h["afectados"] > 0))
        g = h.groupby("decil")[["w", "wa", "wg", "wpc", "wcon"]].sum()
        filas.append(pd.DataFrame({"exp": s, "decil": g.index, "ingreso_pc_en_minimos": g["wpc"] / g["w"] / c02.SMLMV[s - 1],
                                   "afectados": g["wa"] / g["wa"].sum(), "ganancia": g["wg"] / g["wg"].sum(),
                                   "personas_en_hogar_con_afectado": g["wcon"] / g["w"]}))
    return pd.concat(filas, ignore_index=True)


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

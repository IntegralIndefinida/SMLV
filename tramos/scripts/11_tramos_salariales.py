"""Funciones del análisis por tramos salariales que usan 13 y los scripts que lo importan (15, 16 y 17).

Enfoque de acumulación (Cengiz et al., 2019) con un mínimo nacional, como Harasztosi y Lindner (2019): para cada
año t se compara la distribución de empleos asalariados por persona en edad de trabajar, por tramo de salario real
en múltiplos del mínimo de t, entre t−1 y t. El contrafactual de 2026 es el cambio medio de los años normales
(2011–2019 y 2023–2025, siempre con t−1 en el mismo marco muestral). Cada año normal se usa también como falso
2026 contra el promedio de los demás: la posición de 2026 entre ellos es la inferencia.

- Salario del año t−1 llevado a precios de t con el IPC de enero–mayo (la encuesta de febrero–junio pregunta el
  salario del mes anterior).
- Empleos faltantes: cambio por debajo del nuevo mínimo; empleos en exceso: cambio entre el mínimo y 1 + W̄
  mínimos. Su suma es el efecto neto sobre los empleos de bajo salario.
- Efecto salarial: cambio del salario medio de los empleos por debajo de 1 + W̄ mínimos.
- Grupos: todos los asalariados con salario, formales e informales (protección social, como 10).

No se corre solo: 13 lo carga con importlib y cambia WBAR y BORDES en tiempo de ejecución.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # comun.py, en la raíz de analisis/micro
from comun import ipc  # noqa: E402  13 y 15 usan m11.ipc

ANIOS = [*range(2010, 2020), *range(2022, 2027)]
NORMALES = [*range(2011, 2020), *range(2023, 2026)]
MESES = range(2, 7)
ANCHO, TOPE = 0.05, 4.0
BORDES = np.append(np.arange(0, TOPE + 1e-9, ANCHO), np.inf)
WBAR = (0.25, 0.5, 1.0)                       # 13 lo reemplaza por su rejilla
GRUPOS = ("todos", "formal", "informal")


def modulo(nombre: str):
    ruta = Path(__file__).resolve().parent / nombre
    spec = importlib.util.spec_from_file_location("m" + ruta.stem, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m10 = modulo("10_series_2007_2026.py")


def tramos(d: pd.DataFrame, factor: float, minimo: float) -> pd.DataFrame:
    """Empleos (y suma de r) por tramo de r = salario × factor / mínimo, por persona en edad de trabajar."""
    d = d[d["mes"].isin(MESES)]
    pet = d["fex"].sum()
    grupos = {"todos": m10.b(d["asalariado"]), "formal": m10.b(d["asal_formal"]),
              "informal": m10.b(d["asalariado"]) & m10.b(d["estado"].eq("informal"))}
    con_salario = d["salario"].notna().to_numpy()
    filas, sin = [], {}
    for g, todos_g in grupos.items():
        m = todos_g & con_salario
        x = d[m]
        # Los asalariados sin salario reportado (de 1 % a 9 % según el año) se reparten en proporción a los que sí
        sin[g] = 1 - x["fex"].sum() / d.loc[todos_g, "fex"].sum()
        escala = 1 / (1 - sin[g])
        r = x["salario"].to_numpy() * factor / minimo
        k = np.digitize(r, BORDES) - 1
        n = np.bincount(k, weights=x["fex"], minlength=len(BORDES) - 1) / pet * escala
        s = np.bincount(k, weights=x["fex"] * r, minlength=len(BORDES) - 1) / pet * escala
        filas.append(pd.DataFrame({"grupo": g, "tramo": BORDES[:-1], "empleos": n, "suma_r": s}))
    out = pd.concat(filas, ignore_index=True)
    out.attrs["sin_salario"] = sin["todos"]
    return out


def estadisticos(e: pd.DataFrame, pre: pd.DataFrame, post: pd.DataFrame, cf_crec: dict, crec: dict) -> list[dict]:
    """e: cambio en exceso sobre el contrafactual por tramo; pre/post: niveles por tramo, del mismo grupo."""
    filas = []
    for w in WBAR:
        abajo, ventana = e["tramo"] < 1, e["tramo"] < 1 + w
        faltan, sobran = e.loc[abajo, "cambio"].sum(), e.loc[~abajo & ventana, "cambio"].sum()
        b_pre = pre.loc[pre["tramo"] < 1, "empleos"].sum()
        filas.append({"wbar": w, "faltantes": faltan, "exceso": sobran, "neto": faltan + sobran, "total": e["cambio"].sum(),
                      "arriba": e.loc[~ventana, "cambio"].sum(), "bajo_minimo_antes": b_pre,
                      "cambio_empleo_pct": (faltan + sobran) / b_pre,
                      "efecto_salarial": crec[w] - cf_crec[w]})
    return filas


def crecimiento(pre: pd.DataFrame, post: pd.DataFrame) -> dict:
    """Crecimiento del salario medio (en múltiplos del mínimo de t) de los empleos por debajo de 1 + W̄."""
    out = {}
    for w in WBAR:
        a, b_ = pre[pre["tramo"] < 1 + w], post[post["tramo"] < 1 + w]
        out[w] = (b_["suma_r"].sum() / b_["empleos"].sum()) / (a["suma_r"].sum() / a["empleos"].sum()) - 1
    return out


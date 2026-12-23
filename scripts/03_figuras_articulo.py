"""Figuras y cifras del artículo (etapa 2 del pipeline de ARS), a partir de la salida de 02 y de 01.

Figura 3: cambio del empleo asalariado por tramo salarial en 2026 frente al contrafactual (especificación principal,
total de asalariados), con el rango de los 12 años normales (cada uno frente al promedio de los otros 11).
Figura 1: alza nominal y real del mínimo, 2011–2026, en CSV y en líneas.
Figura 2: asalariados de tiempo completo que ganan el mínimo, formales e informales, de la salida de 01.

Uso: python scripts/03_figuras_articulo.py
Salidas: output/figuras/articulo_fig1_tramos, articulo_fig_alzas y articulo_fig_en_minimo, en PNG y PDF (y las tres en
inglés, con sufijo _en, para la versión de ../../SSRN/), output/m2_alzas.csv, m2_fig_en_minimo.csv y m2_fig_tramos.csv
(los datos de las figuras 1, 2 y 3, que también lee el Excel de ../../andes/) y m2_redondeo_minimo.csv
"""
import importlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from funciones import MESES, SALIDA, SMLV, b, cargar, inflacion_dic

WBAR = importlib.import_module("02_tramos_final").WBAR

# Etiquetas en español (artículo) y en inglés (versión para SSRN, ../../SSRN/); las figuras en inglés llevan sufijo _en
TEXTOS = {
    "es": {"sufijo": "", "decimal": ",", "pct": " %", "rango": "Rango de los 12 años normales",
           "efecto": "2026 frente al contrafactual", "nuevo": "nuevo mínimo", "ventana": "{} mínimos (ventana del efecto salarial)",
           "x_tramos": "Salario real en múltiplos del salario mínimo de cada año",
           "y_tramos": "Cambio en puntos porcentuales\nde la población de 15+ años", "nominal": "Alza nominal",
           "real": "Alza real", "y_alzas": "Por ciento", "formales": "Formales", "informales": "Informales",
           "y_en_minimo": "Por ciento de los asalariados\nde tiempo completo"},
    "en": {"sufijo": "_en", "decimal": ".", "pct": "%", "rango": "Range of the 12 ordinary years",
           "efecto": "2026 relative to the counterfactual", "nuevo": "new minimum",
           "ventana": "{} times the minimum (wage-effect window)",
           "x_tramos": "Real wage in multiples of each year's minimum wage",
           "y_tramos": "Change in percentage points\nof the population aged 15+", "nominal": "Nominal increase",
           "real": "Real increase", "y_alzas": "Percent", "formales": "Formal", "informales": "Informal",
           "y_en_minimo": "Percent of full-time\nwage earners"},
}


def numero(v: float, formato: str, tx: dict) -> str:
    return f"{v:{formato}}".replace(".", tx["decimal"]).replace("-", "−")


def ejes(tx: dict) -> FuncFormatter:
    return FuncFormatter(lambda v, _: numero(v, "g", tx))

# Series: paleta 0 de la librería wesanderson (Bottle Rocket 1, color_palettes_tuples[0]), el 1.º y el 4.º color
ROJO, PIZARRA = "#A42820", "#3F5151"
GRIS, GRIS_CLARO, TINTA, TINTA2, FONDO = "#8a8984", "#dcdbd6", "#0b0b0b", "#52514e", "#fcfcfb"
plt.rcParams.update({"figure.facecolor": FONDO, "axes.facecolor": FONDO, "savefig.facecolor": FONDO, "font.size": 10,
                     "axes.edgecolor": GRIS, "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe6",
                     "grid.linewidth": 0.6})
FIG = SALIDA / "figuras"


def guardar(fig, nombre: str, tx: dict):
    fig.tight_layout()
    # el PDF (vectorial) es el que usan las versiones en LaTeX (Andes y SSRN); sin la fecha, dos corridas dan el mismo archivo
    for ext, meta in (("png", None), ("pdf", {"CreationDate": None})):
        fig.savefig(FIG / f"{nombre}{tx['sufijo']}.{ext}", dpi=200, metadata=meta)
    plt.close(fig)


def datos_tramos() -> pd.DataFrame:
    """Datos de la figura 3, por tramo de 0,05: cambio de 2026 frente al contrafactual y rango de los 12 años normales."""
    p = pd.read_csv(SALIDA / "m2_tramos_final_perfil.csv")
    p = p[(p["grupo"] == "todos") & p["tramo"].between(0.4, 2.5 - 1e-9)]
    t = p[p["evento"] != "2026_cf"].groupby("tramo")["cambio"].agg(["min", "max"])
    t.insert(0, "cambio", p[p["evento"] == "2026_cf"].set_index("tramo")["cambio"])
    return t


def figura_tramos(tx: dict, t: pd.DataFrame):
    """Figura 3 (el archivo conserva el nombre articulo_fig1_tramos.png, que cita el artículo)."""
    x = t.index.to_numpy() + 0.025                                        # centro del tramo de 0,05
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    r = pd.concat([t, t.iloc[[-1]]]) * 100                                # de borde a borde: el último tramo cierra en 2,5
    ax.fill_between([*t.index, 2.5], r["min"], r["max"], color=GRIS_CLARO, step="post", linewidth=0, label=tx["rango"])
    ax.bar(x, t["cambio"] * 100, width=0.04, color=ROJO, label=tx["efecto"])
    ax.axhline(0, color=GRIS, linewidth=0.8)
    for v, t in ((1.0, tx["nuevo"]), (1 + WBAR, tx["ventana"].format(numero(1 + WBAR, "g", tx)))):
        ax.axvline(v, color=TINTA2, linewidth=0.8, linestyle=(0, (3, 3)))
        ax.text(v + 0.02, ax.get_ylim()[1] * 0.92, t, color=TINTA2, fontsize=8.5, va="top")
    ax.set_xlabel(tx["x_tramos"])
    ax.set_ylabel(tx["y_tramos"])
    ax.legend(frameon=False, loc="lower right", fontsize=8.5)
    ax.xaxis.set_major_formatter(ejes(tx))
    ax.yaxis.set_major_formatter(ejes(tx))
    guardar(fig, "articulo_fig1_tramos", tx)


def datos_alzas() -> pd.DataFrame:
    """Datos de la figura 1: alza nominal y real (descontando la inflación dic–dic del año anterior), 2011–2026."""
    inflacion, anios = inflacion_dic(), range(2011, 2027)
    t = pd.DataFrame({"alza": [SMLV[s] / SMLV[s - 1] - 1 for s in anios]}, index=pd.Index(anios, name="anio"))
    t["alza_real"] = (1 + t["alza"]) / (1 + pd.Series({s: inflacion[s - 1] for s in anios})) - 1
    return t


def datos_en_minimo() -> pd.DataFrame:
    """Datos de la figura 2: asalariados de tiempo completo que ganan el mínimo (±5 %), formales e informales,
    febrero–septiembre, de la serie en niveles de 01; 2026 con la composición educativa de 2025, como el apéndice. 2020
    queda vacío (01 no lo usa) y corta la línea."""
    s = pd.read_csv(SALIDA / "m2_series_niveles.csv")
    s = s[s["indicador"].isin(["en_min_formal", "en_min_informal"])]
    s = s[(s["variante"] == "original") & (s["anio"].between(2011, 2025))
          | (s["variante"] == "composicion_fija") & (s["anio"] == 2026)]
    t = s.pivot(index="anio", columns="indicador", values="valor").reindex(range(2011, 2027))
    assert t.index[t.isna().any(axis=1)].tolist() == [2020], t
    return t


def figura_lineas(tx: dict, t: pd.DataFrame, series: dict, y: str, leyenda: str, nombre: str, ylim: tuple | None = None):
    """Figuras 1 y 2: dos series anuales de 2011 a 2026 (columna de t → rótulo), con el valor de 2026 escrito."""
    t = t * 100
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for (col, rotulo), color, m in zip(series.items(), (ROJO, PIZARRA), "os"):
        ax.plot(t.index, t[col], color=color, linewidth=2, marker=m, ms=5, label=rotulo)
        ax.annotate(numero(t.at[2026, col], ".1f", tx) + tx["pct"], (2026, t.at[2026, col]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=TINTA)
    ax.set_xlim(2010.5, 2027.2)
    if ylim:
        ax.set_ylim(*ylim)
    ax.set_xticks(range(2011, 2027, 3))  # de 2011 a 2026, los dos extremos rotulados
    ax.set_ylabel(y)
    ax.yaxis.set_major_formatter(ejes(tx))
    ax.legend(frameon=False, loc=leyenda, fontsize=8.5)
    guardar(fig, nombre, tx)


def redondeo():
    """Cifra del texto: asalariados que reportan exactamente el mínimo o 1.750.000 (redondeo por debajo), febrero–septiembre."""
    filas = []
    for a, valores in ((2025, (SMLV[2025], 1_400_000)), (2026, (SMLV[2026], 1_750_000))):
        d = cargar(a)
        d = d[d["mes"].isin(MESES) & d["salario"].notna() & b(d["asalariado"])]
        for v in valores:
            filas.append({"anio": a, "salario_reportado": v, "pct_asalariados": d.loc[d["salario"] == v, "fex"].sum() / d["fex"].sum()})
    pd.DataFrame(filas).to_csv(SALIDA / "m2_redondeo_minimo.csv", index=False)


if __name__ == "__main__":
    FIG.mkdir(exist_ok=True)
    alzas, tramos, en_minimo = datos_alzas(), datos_tramos(), datos_en_minimo()
    alzas.to_csv(SALIDA / "m2_alzas.csv")
    tramos.to_csv(SALIDA / "m2_fig_tramos.csv")
    en_minimo.to_csv(SALIDA / "m2_fig_en_minimo.csv")
    for tx in TEXTOS.values():
        figura_tramos(tx, tramos)
        figura_lineas(tx, alzas, {"alza": tx["nominal"], "alza_real": tx["real"]}, tx["y_alzas"], "upper left", "articulo_fig_alzas")
        figura_lineas(tx, en_minimo, {"en_min_formal": tx["formales"], "en_min_informal": tx["informales"]}, tx["y_en_minimo"],
                      "lower left", "articulo_fig_en_minimo", (0, 40))
    redondeo()
    print("figuras listas")

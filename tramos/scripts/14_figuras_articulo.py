"""Figuras y cifras del artículo (etapa 2 del pipeline de ARS), a partir de la salida de 13 y de 10.

Figura 3: cambio del empleo asalariado por tramo salarial en 2026 frente al contrafactual (especificación principal,
total de asalariados), con el rango de los 12 años normales (cada uno frente al promedio de los otros 11).
Figura 1: alza nominal y real del mínimo, 2011–2026, en CSV y en líneas.
Figura 2: asalariados de tiempo completo que ganan el mínimo, formales e informales, de la salida de 10.

Uso: python tramos/scripts/14_figuras_articulo.py
Salidas: output/figuras/articulo_fig1_tramos.png, articulo_fig_alzas.png, articulo_fig_en_minimo.png, output/m2_alzas.csv, m2_redondeo_minimo.csv
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

SALIDA = Path(__file__).resolve().parents[1] / "output"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # comun.py, en la raíz de analisis/micro
from comun import SMLV, inflacion_dic  # noqa: E402

COMA = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))   # decimales en español

AZUL, GRIS, GRIS_CLARO, TINTA, TINTA2, FONDO = "#2a78d6", "#8a8984", "#dcdbd6", "#0b0b0b", "#52514e", "#fcfcfb"
plt.rcParams.update({"figure.facecolor": FONDO, "axes.facecolor": FONDO, "savefig.facecolor": FONDO, "font.size": 10,
                     "axes.edgecolor": GRIS, "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe6",
                     "grid.linewidth": 0.6})
FIG = SALIDA / "figuras"


def figura1():
    p = pd.read_csv(SALIDA / "m2_tramos_final_perfil.csv")
    p = p[(p["grupo"] == "todos") & p["tramo"].between(0.4, 2.5 - 1e-9)]
    nor = p[p["evento"] != "2026_cf"].groupby("tramo")["cambio"].agg(["min", "max"])
    e = p[p["evento"] == "2026_cf"].set_index("tramo")["cambio"]
    x = e.index.to_numpy() + 0.025                                        # centro del tramo de 0,05
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.fill_between(x, nor["min"] * 100, nor["max"] * 100, color=GRIS_CLARO, step="mid", linewidth=0,
                    label="Rango de los 12 años normales")
    ax.bar(x, e * 100, width=0.04, color=AZUL, label="2026 frente al contrafactual")
    ax.axhline(0, color=GRIS, linewidth=0.8)
    for v, t in ((1.0, "nuevo mínimo"), (1.75, "1,75 mínimos (ventana del efecto salarial)")):
        ax.axvline(v, color=TINTA2, linewidth=0.8, linestyle=(0, (3, 3)))
        ax.text(v + 0.02, ax.get_ylim()[1] * 0.92, t, color=TINTA2, fontsize=8.5, va="top")
    ax.set_xlabel("Salario real en múltiplos del salario mínimo de cada año")
    ax.set_ylabel("Cambio en puntos porcentuales\nde la población de 15+ años")
    ax.legend(frameon=False, loc="lower right", fontsize=8.5)
    ax.xaxis.set_major_formatter(COMA)
    ax.yaxis.set_major_formatter(COMA)
    fig.tight_layout()
    fig.savefig(FIG / "articulo_fig1_tramos.png", dpi=200)
    plt.close(fig)


def figura_alzas():
    """Figura 1: alza nominal y real (descontando la inflación dic–dic del año anterior), 2011–2026."""
    inflacion, anios = inflacion_dic(), range(2011, 2027)
    t = pd.DataFrame({"alza": [SMLV[s] / SMLV[s - 1] - 1 for s in anios]}, index=pd.Index(anios, name="anio"))
    t["alza_real"] = (1 + t["alza"]) / (1 + pd.Series({s: inflacion[s - 1] for s in anios})) - 1
    t.to_csv(SALIDA / "m2_alzas.csv")
    b = t * 100
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    series = (("alza", "Alza nominal", AZUL, "o"), ("alza_real", "Alza real", "#eb6834", "s"))
    for col, nombre, color, m in series:
        ax.plot(b.index, b[col], color=color, linewidth=2, marker=m, ms=5, label=nombre)
        ax.annotate(f"{b.at[2026, col]:.1f} %".replace(".", ","), (2026, b.at[2026, col]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=TINTA)
    ax.set_xlim(2010.5, 2027.2)
    ax.set_xticks(range(2011, 2027, 2))
    ax.set_ylabel("Por ciento")
    ax.yaxis.set_major_formatter(COMA)
    ax.legend(frameon=False, loc="upper left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG / "articulo_fig_alzas.png", dpi=200)
    plt.close(fig)


def figura_en_minimo():
    """Figura 2: asalariados de tiempo completo que ganan el mínimo (±5 %), formales e informales, febrero–junio, de
    la serie en niveles de 10; 2026 con la composición educativa de 2025, como el apéndice."""
    s = pd.read_csv(SALIDA / "m2_series_niveles.csv")
    s = s[s["indicador"].isin(["en_min_formal", "en_min_informal"])]
    s = s[(s["variante"] == "original") & (s["anio"].between(2011, 2025))
          | (s["variante"] == "composicion_fija") & (s["anio"] == 2026)]
    t = s.pivot(index="anio", columns="indicador", values="valor") * 100
    assert list(t.index) == list(range(2011, 2027)), t.index
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for col, nombre, color, m in (("en_min_formal", "Formales", AZUL, "o"), ("en_min_informal", "Informales", "#eb6834", "s")):
        ax.plot(t.index, t[col], color=color, linewidth=2, marker=m, ms=5, label=nombre)
        ax.annotate(f"{t.at[2026, col]:.1f} %".replace(".", ","), (2026, t.at[2026, col]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=TINTA)
    ax.set_xlim(2010.5, 2027.2)
    ax.set_ylim(0, 40)
    ax.set_xticks(range(2011, 2027, 2))
    ax.set_ylabel("Por ciento de los asalariados\nde tiempo completo")
    ax.yaxis.set_major_formatter(COMA)
    ax.legend(frameon=False, loc="lower left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG / "articulo_fig_en_minimo.png", dpi=200)
    plt.close(fig)


def redondeo():
    """Cifra del texto: asalariados que reportan exactamente el mínimo o 1.750.000 (redondeo por debajo), febrero–junio."""
    import importlib.util
    from pathlib import Path
    ruta = Path(__file__).resolve().parent / "10_series_2007_2026.py"
    spec = importlib.util.spec_from_file_location("m10", ruta)
    m10 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m10)
    filas = []
    for a, valores in ((2025, (1_423_500, 1_400_000)), (2026, (1_750_905, 1_750_000))):
        d = m10.cargar(a)
        d = d[d["mes"].between(2, 6) & d["salario"].notna() & m10.b(d["asalariado"])]
        for v in valores:
            filas.append({"anio": a, "salario_reportado": v, "pct_asalariados": d.loc[d["salario"] == v, "fex"].sum() / d["fex"].sum()})
    pd.DataFrame(filas).to_csv(SALIDA / "m2_redondeo_minimo.csv", index=False)


if __name__ == "__main__":
    FIG.mkdir(exist_ok=True)
    figura1()
    figura_alzas()
    figura_en_minimo()
    redondeo()
    print("figuras listas")

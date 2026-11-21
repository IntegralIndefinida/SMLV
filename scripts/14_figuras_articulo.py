"""Figuras del artículo (etapa 2 del pipeline de ARS), a partir de las salidas de 12 y 13.

Figura 1: cambio del empleo asalariado por tramo salarial en 2026 frente al contrafactual (especificación principal,
total de asalariados), con el rango de los 12 años normales (cada uno frente al promedio de los otros 11).
Figura 2: δ por exposición con la brecha de 2026 fija, por par de años (falsos 2026) y 2026, para inactividad y
empleo formal, con ±1,96 errores estándar.
Figura de alzas: la tabla 1 del artículo en líneas (alza nominal, real y brecha media por celda, 2011–2026).

Uso: python scripts/14_figuras_articulo.py
Salidas: output/figuras/articulo_fig1_tramos.png, articulo_fig2_falsos2026.png, articulo_fig_alzas.png,
         output/m2_redondeo_minimo.csv
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from did_datos import SALIDA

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
    for v, t in ((1.0, "nuevo mínimo"), (1.5, "1,5 mínimos (límite de la ventana)")):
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


def figura2():
    d = pd.read_csv(SALIDA / "m2_delta_largo.csv")
    d = d[(d["variante"] == "dosis_2026")]
    fig, axs = plt.subplots(1, 2, figsize=(7.6, 3.4), sharey=True)
    for ax, (y, titulo) in zip(axs, (("inactividad", "Inactividad"), ("formal", "Empleo formal"))):
        x = d[d["y"] == y].sort_values("exp")
        pos = np.arange(len(x))
        es26 = (x["exp"] == 2026).to_numpy()
        for i, (c, s, a) in enumerate(zip(x["coef"], x["se"], es26)):
            col = AZUL if a else GRIS
            ax.errorbar(pos[i], c, yerr=1.96 * s, fmt="o", color=col, ms=6, elinewidth=1.4, capsize=0)
        ax.axhline(0, color=GRIS, linewidth=0.8)
        ax.set_xticks(pos, [str(a)[2:] for a in x["exp"]], fontsize=8.5)
        ax.set_title(titulo, color=TINTA, fontsize=10, loc="left")
        ax.set_xlabel("Año del alza (pares t−1 a t)")
    axs[0].set_ylabel("δ por unidad de brecha de 2026")
    axs[0].yaxis.set_major_formatter(COMA)
    axs[1].text(len(pos) - 1, axs[1].get_ylim()[1] * 0.9, "2026", color=AZUL, ha="center", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG / "articulo_fig2_falsos2026.png", dpi=200)
    plt.close(fig)


def figura_alzas():
    """Tabla 1 en líneas: alza nominal, alza real y brecha media por celda, 2011–2026 (2020–2022 no se usan)."""
    b = pd.read_csv(SALIDA / "m2_delta_largo_brecha.csv").set_index("exp").reindex(range(2011, 2027)) * 100
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.axvspan(2019.5, 2022.5, color="#f1f0ec", linewidth=0)
    ax.text(2021, 21, "2020–2022\nno se usan", color=TINTA2, fontsize=8.5, ha="center", va="top")
    series = (("alza", "Alza nominal", AZUL, "o"), ("alza_real", "Alza real", "#eb6834", "s"),
              ("brecha_media", "Brecha media por celda", "#1baf7a", "^"))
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
    figura2()
    figura_alzas()
    redondeo()
    print("figuras listas")

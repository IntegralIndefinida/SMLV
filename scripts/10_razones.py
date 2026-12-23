"""Razón con el mayor año normal de cada efecto de las salidas: |efecto de 2026| / mayor |falso 2026| (§ 5.2).

Reemplaza al valor p de rango en el artículo: el p se satura en 1/13 y no dice por cuánto se sale 2026 del rango de los
años normales; la razón sí. Una razón mayor que 1 equivale a que 2026 sea el más extremo de los trece años (p mínimo) y a
que la banda de efectos compatibles excluya el cero, porque la banda es el efecto ± el mayor |falso 2026|.

Va aparte para dejar en un solo archivo las razones de 02 a 09, comprobadas contra el p de rango de cada script. No estima
nada: lee esas salidas y aplica la fórmula a cada fila. Salida: output/m2_razones.csv, una fila por archivo, fila de origen
y medida.
"""
import numpy as np
import pandas as pd

from funciones import SALIDA

IDS = ["variante", "zona", "grupo", "wbar", "estado", "quien", "desde", "hasta", "indicador", "banda", "medida",
       "muestra"]

# (columna del efecto, cómo sacar el mayor |falso 2026|, columna del p de rango) según las columnas de cada salida
REGLAS = [
    ("efecto_salarial", ("salarial_min_normales", "salarial_max_normales"), "p_salarial"),
    ("empleo_pct", ("empleo_pct_bajo", "empleo_pct_alto", "banda"), "p_empleo"),
    ("ventana_pct", ("ventana_pct_bajo", "ventana_pct_alto", "banda"), "p_ventana"),
    ("diferencia", ("min_normales", "max_normales"), "p_rango"),
    ("efecto", ("banda_baja", "banda_alta", "banda"), "p"),
    ("efecto_pp", ("min_placebos", "max_placebos"), "p"),
    ("efecto_composicion_fija", ("min_placebos", "max_placebos"), "p_composicion_fija"),
    ("efecto_sin_reponderar", ("min_placebos", "max_placebos"), "p_sin_reponderar"),
    ("cambio_2026", ("min_normales", "max_normales"), None),
]


def mayor(x: pd.DataFrame, cols: tuple) -> pd.Series:
    """Mayor |falso 2026|: el mayor valor absoluto de los placebos, o la mitad del ancho de la banda (efecto ± ese valor)."""
    if len(cols) == 3:
        return (x[cols[1]] - x[cols[0]]) / 2
    return np.maximum(x[cols[0]].abs(), x[cols[1]].abs())


def main():
    filas = []
    for f in sorted(SALIDA.glob("m2_*.csv")):
        if f.name == "m2_razones.csv":
            continue
        x = pd.read_csv(f)
        for efecto, cols, p in REGLAS:
            if not {efecto, *(c for c in cols if c != "banda")} <= set(x.columns) or (p and p not in x.columns):
                continue
            m = mayor(x, cols)
            r = x[efecto].abs() / m
            if p:   # autoverificación: razón > 1 si y solo si el p de rango es el mínimo, 1/(años normales + 1)
                pmin = 1 / (x["normales"] + 1) if "normales" in x else 1 / 13
                ok = r.isna() | ((r > 1) == np.isclose(x[p], pmin))
                assert ok.all(), f"{f.name}, {efecto}: la razón no coincide con el p de rango en {(~ok).sum()} filas"
            ids = x[[c for c in IDS if c in x.columns]]
            filas.append(ids.assign(archivo=f.name, medida_razon=efecto, efecto_2026=x[efecto], mayor_normal=m, razon=r))
    out = pd.concat(filas, ignore_index=True)
    out = out[["archivo", "medida_razon", *[c for c in IDS if c in out.columns], "efecto_2026", "mayor_normal", "razon"]]
    repetidas = out.duplicated([c for c in out.columns if c not in ("efecto_2026", "mayor_normal", "razon")])
    assert not repetidas.any(), f"filas que no se distinguen (falta una columna en IDS): {out.loc[repetidas, 'archivo'].unique()}"
    out.to_csv(SALIDA / "m2_razones.csv", index=False)
    print(f"m2_razones.csv: {len(out)} razones de {out['archivo'].nunique()} salidas")


if __name__ == "__main__":
    main()

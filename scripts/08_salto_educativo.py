"""§ 4.3 del artículo: el salto de la fracción con educación superior en la GEIH de 2026.

Fracción ponderada de la población de 15 años o más de las 23 ciudades con educación superior (educación armonizada
de dane-data), enero–agosto de cada año. El cambio de 2026 se compara con los cambios anuales de los años normales
(2011–2019 dentro del empalme y 2023–2025 dentro del marco 2018). Para 2025 y 2026, también por grupo de edad (los
de comun.reponderar) y por área.

Uso: python scripts/08_salto_educativo.py
Salida: output/m2_salto_educativo.csv (dimensión, categoría, año, población, fracción con educación superior)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SALIDA = Path(__file__).resolve().parents[1] / "output"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # comun.py, en la raíz del repositorio
from comun import b, cargar  # noqa: E402

ANIOS = [*range(2010, 2020), *range(2022, 2027)]
NORMALES = [*range(2011, 2020), *range(2023, 2026)]
EDADES = ([14, 24, 34, 44, 54, 200], ["15–24", "25–34", "35–44", "45–54", "55 o más"])


def fracciones(d: pd.DataFrame, a: int) -> pd.DataFrame:
    d = d[d["mes"].between(1, 8)]
    x = pd.DataFrame({"total": "todas", "edad": pd.cut(d["edad"], EDADES[0], labels=EDADES[1]).astype(str),
                      "area": d["area"].astype(str), "fex": d["fex"], "sup": d["fex"] * b(d["educ"].eq("superior"))})
    dims = ["total"] + (["edad", "area"] if a >= 2025 else [])
    t = pd.concat([x.groupby(k)[["fex", "sup"]].sum().rename_axis("categoria").reset_index().assign(dimension=k) for k in dims])
    return t.assign(anio=a, superior=t["sup"] / t["fex"]).rename(columns={"fex": "poblacion"}).drop(columns="sup")


def main():
    out = pd.concat([fracciones(cargar(a), a) for a in ANIOS], ignore_index=True)
    out = out[["dimension", "categoria", "anio", "poblacion", "superior"]]

    # Autoverificación: la media de las áreas, ponderada por población, reproduce el total
    for a in (2025, 2026):
        x = out[out["anio"] == a]
        areas = x[x["dimension"] == "area"]
        assert np.isclose(np.average(areas["superior"], weights=areas["poblacion"]),
                          x.loc[x["dimension"] == "total", "superior"].iloc[0]), f"las áreas no reproducen el total de {a}"
    out.to_csv(SALIDA / "m2_salto_educativo.csv", index=False)

    tot = out[out["dimension"] == "total"].set_index("anio")["superior"]
    cambio = tot.diff()                                   # 2023 frente a 2022, porque 2020 y 2021 no están
    salto, previo = cambio[2026], cambio[NORMALES].abs().max()
    print((tot * 100).round(1).to_string())
    print(f"2025 → 2026: {tot[2025]:.3f} → {tot[2026]:.3f} ({salto * 100:+.1f} pp); mayor cambio de los años normales "
          f"{previo * 100:.1f} pp (en {cambio[NORMALES].abs().idxmax()}); razón {salto / previo:.1f}")
    por = out[out["anio"].isin([2025, 2026]) & (out["dimension"] != "total")]
    dif = por.pivot_table(index=["dimension", "categoria"], columns="anio", values="superior").diff(axis=1)[2026]
    print((dif.loc["edad"] * 100).round(1).to_string())
    print(f"Áreas que suben: {(dif.loc['area'] > 0).sum()} de {len(dif.loc['area'])}")


if __name__ == "__main__":
    main()

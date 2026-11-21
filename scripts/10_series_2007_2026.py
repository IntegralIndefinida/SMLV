"""M2.6: series 2007–2026 de los indicadores de 09, con formalidad por protección social.

Formal = ocupado que cotiza a pensión o ya es pensionado (P6920 = 1 o 3); informal = el resto de los ocupados.
Es la definición de protección social (Gasparini y Tornarolli, 2009) y la única comparable entre marcos: la
oficial del DANE usa preguntas que solo existen desde 2022. Los indicadores, las ventanas y las bandas son los
de 09_otros_efectos.py; aquí solo cambian la definición de formalidad y los años. Solo niveles: el δ por
exposición necesita reconstruir celdas y brecha para los años anteriores.

Datos: GEIH original de 2007–2009 y 2021 (marco 2005), empalme de 2010–2020 y marco 2018 desde 2022; 23 áreas,
15 años o más. Asalariados: P6430 1, 2, 3 y jornaleros (8 hasta 2021, 7 desde 2022).

Uso: python scripts/10_series_2007_2026.py
Salidas: output/m2_series_niveles.csv, m2_series_cambios.csv, m2_series_jerarquia.csv, m2_series_incidencia.csv
"""
import importlib.util
import types
from pathlib import Path

import dane_data as dd
import numpy as np
import pandas as pd

from did_datos import RAIZ, SALIDA, modulo_02, reponderar

ANIOS = range(2007, 2027)
CRUDAS = ["P6500", "P6510", "P6585S2", "P6590", "P6600", "P6440", "P6450", "P6460", "P6426", "P6170", "P6008",
          "P6100", "P6870", "P3069"]
COPIAS = ["P6800", "P6430", "P6920", "INGLABO", "P6426", "P6510", "P6585S2", "P6590", "P6600", "P6440", "P6450", "P6460",
          "P6170", "P6008", "P6100", "P3042"]
SMLV = dd.SMLV
EDUC = {"Ninguno": "primaria_o_menos", "Primaria": "primaria_o_menos", "Secundaria": "secundaria", "Media": "secundaria",
        "Superior": "superior"}
MINIMO = types.SimpleNamespace(SMLMV=SMLV, alza=lambda s: SMLV[s] / SMLV[s - 1] - 1)


def modulo(nombre: str):
    """Un script de esta carpeta como módulo: los nombres empiezan por dígito y no admiten `import`."""
    ruta = Path(__file__).resolve().parent / nombre
    spec = importlib.util.spec_from_file_location("m" + ruta.stem, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m09, m06 = modulo("09_otros_efectos.py"), modulo("06_contaminacion_control.py")
b = m09.b
AREAS_23 = modulo_02().AREAS_23


def cargar(a: int) -> pd.DataFrame:
    """Un año de la GEIH con los nombres de columna que espera 09.indicadores y la formalidad por protección social."""
    empalme = a in dd.geih.ANIOS_EMPALME
    x = dd.geih.load(a, columns=CRUDAS, empalme=empalme, root=RAIZ / "data" / "GEIH" / ("empalme" if empalme else "data"))
    x = x[pd.to_numeric(x["AREA"], errors="coerce").isin(AREAS_23) & (x["edad"] >= 15)]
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
        "area": pd.to_numeric(x["AREA"]).astype(int), "fex": x["fex"].astype(float), "edad": x["edad"].astype(int),
        "mujer": (x["sexo"] == "Mujer").astype(int), "jefe": b(col("P6050").eq(1)).astype(int),
        # educación armonizada de dane-data (P6210 hasta 2021, P3042 desde 2022), en los tres niveles de 02
        "educ": x["nivel_educativo"].map(EDUC).astype("string"),
        "estado": np.select([ocupado & protegido, ocupado, desocupado], ["formal", "informal", "desempleo"], "inactividad"),
        "asalariado": asal, "asal_formal": asal & protegido, "salario": salario.where(asal & (salario > 0)),
        "P3069": col("P3069") if "P3069" in x else col("P6870"),      # mismas categorías hasta 100 personas
        "RAMA2D_R4": sector, "celda": "todas", "mitad_medicion": False,   # llaves por las que agrupa 09.sumas
        **{v: col(v) for v in COPIAS}})
    return d.reset_index(drop=True)


def indicadores(d: pd.DataFrame) -> dict:
    ind = m09.indicadores(d, SMLV)
    ocupado = b(d["estado"].isin(["formal", "informal"]))
    ind["ocupados_cotizan"] = (ocupado & b(d["P6920"].isin([1, 2])), b(d["P6920"].eq(1)))     # para cotejar con 01b
    ind["formales_salud_contributiva"] = (ocupado & b(d["estado"].eq("formal")), b(d["P6100"].isin([1, 2])))
    return ind


def deciles(d: pd.DataFrame) -> np.ndarray:
    """Media del log del salario por decil, asalariados formales, febrero–junio."""
    m = b(d["asal_formal"]) & b(d["salario"].notna()) & b(d["mes"].between(2, 6)) & b(d["fex"] > 0)
    return m06.medias_decil(np.log(d.loc[m, "salario"].to_numpy()), d.loc[m, "fex"].to_numpy())


def main():
    niv, mens, dec, inc, guardados = [], [], {}, [], {}
    for a in ANIOS:
        d = cargar(a)
        ind = indicadores(d)
        sm = m09.sumas(d, ind)
        niv.append(m09.niveles(sm, ind, "original", ["anio"]))
        mens.append(m09.niveles(sm, {"ocupados_cotizan": ind["ocupados_cotizan"]}, "original", ["anio", "mes"]))
        dec[(a, "original")] = deciles(d)
        if 2010 <= a <= 2025:                       # antes de 2010 no está el tamaño del hogar
            inc.append(m09.incidencia(d, MINIMO, exps=[a + 1]))
        if a >= 2025:
            guardados[a] = d
        print(a, len(d), "personas-mes;", round(d["fex"].sum() / d["mes"].nunique() / 1e6, 2), "millones", flush=True)

    # 2026 con la composición educativa de 2025 (en 2026 salta la fracción con educación superior)
    rep = reponderar(pd.concat([guardados[2025], guardados[2026]], ignore_index=True))
    rep = rep[rep["anio"] == 2026].reset_index(drop=True)
    ind = indicadores(rep)
    niv.append(m09.niveles(m09.sumas(rep, ind), ind, "composicion_fija", ["anio"]))
    dec[(2026, "composicion_fija")] = deciles(rep)

    niv, mens, inc = pd.concat(niv, ignore_index=True), pd.concat(mens, ignore_index=True), pd.concat(inc, ignore_index=True)
    jer = pd.DataFrame([{"anio": a, "variante": v, "decil": k + 1, "media_log": x[k], "en_minimos": np.exp(x[k]) / SMLV[a],
                         "crecimiento": np.exp(x[k] - dec[(a - 1, "original")][k]) - 1 if (a - 1, "original") in dec else np.nan,
                         "alza": MINIMO.alza(a)} for (a, v), x in dec.items() for k in range(10)])

    # Autoverificación: bandas y estados suman 1, y la cotización a pensión reproduce la serie de 01b
    t = niv.pivot_table(index=["variante", "anio"], columns="indicador", values="valor")
    for g in ("asalariados", "formal", "informal"):
        assert np.allclose(t[[f"{k}_{g}" for k in m09.BANDAS]].sum(axis=1), 1.0), f"las bandas de {g} no suman 1"
    assert np.allclose(t[m09.ESTADOS].sum(axis=1), 1.0), "los estados no suman 1"
    k = pd.read_csv(RAIZ.parent / "macro" / "data" / "kaitz_mensual.csv")[["anio", "mes", "inf_pension"]]
    c = mens.merge(k, on=["anio", "mes"])
    dif = (1 - c["valor"] - c["inf_pension"]).abs()
    print(f"Informalidad por pensión frente a 01b: {len(c)} meses, diferencia media {dif.mean():.4f}, máxima {dif.max():.4f}")
    assert dif.mean() < 0.005, "la serie no reproduce la informalidad por pensión de 01b"

    # Vara del ruido: cambio de 2026 frente a los cambios anuales entre años comparables (mismo marco y sin
    # pandemia): 2011–2019 dentro del empalme y 2023–2025 dentro del marco 2018
    o = t.loc["original"]
    dif = o.diff().loc[[*range(2011, 2020), *range(2023, 2026)]]
    c26 = t.loc[("composicion_fija", 2026)] - o.loc[2025]
    cam = pd.DataFrame({"nivel_2025": o.loc[2025], "cambio_2026": c26, "cambio_2026_original": o.loc[2026] - o.loc[2025],
                        "minimo": dif.min(), "maximo": dif.max(), "desviacion": dif.std(), "z": (c26 - dif.mean()) / dif.std()})
    cam["fuera_del_rango"] = (cam["cambio_2026"] < cam["minimo"]) | (cam["cambio_2026"] > cam["maximo"])
    cam.to_csv(SALIDA / "m2_series_cambios.csv")

    niv.to_csv(SALIDA / "m2_series_niveles.csv", index=False)
    jer.to_csv(SALIDA / "m2_series_jerarquia.csv", index=False)
    inc.to_csv(SALIDA / "m2_series_incidencia.csv", index=False)

    pd.set_option("display.width", 250, "display.max_rows", 400, "display.max_columns", 30)
    print((t.loc["original"].T * 100).round(1).to_string())
    print((t.loc["composicion_fija"].T * 100).round(1).to_string())
    j = jer.assign(grupo=pd.cut(jer["decil"], [0, 4, 7, 8, 9, 10], labels=["1-4", "5-7", "8", "9", "10"]))
    print((j.pivot_table(index=["variante", "anio"], columns="grupo", values="crecimiento", observed=True) * 100).round(1)
          .join(jer.groupby(["variante", "anio"])["alza"].first().mul(100).round(1)).to_string())
    print(cam.round(4).to_string())
    g = inc.assign(grupo=pd.cut(inc["decil"], [0, 2, 5, 8, 10], labels=["1-2", "3-5", "6-8", "9-10"]))
    print((g.pivot_table(index="exp", columns="grupo", values="afectados", aggfunc="sum", observed=True) * 100).round(1).to_string())


if __name__ == "__main__":
    main()

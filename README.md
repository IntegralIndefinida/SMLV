# ¿Quién absorbió el alza del salario mínimo de 2026 en Colombia? Código y salidas

Este repositorio tiene el código y las salidas del artículo *¿Quién absorbió el alza del salario mínimo de 2026 en Colombia? Salarios, empleo de bajo salario y participación frente a doce años de alzas normales*. Todas las cifras salen de la Gran Encuesta Integrada de Hogares (GEIH) del DANE.

El análisis compara 2026 con doce años de alzas normales (2011–2019 y 2023–2025) de dos maneras: por tramos de salario real en múltiplos del mínimo y por exposición de celdas (área × sexo × edad × educación). Las salidas de `output/` ya están calculadas y versionadas, así que cada cifra se puede revisar sin volver a correr nada.

## Contenido

```
scripts/              código, numerado en el orden de ejecución
  apendice_a/         diseño inicial abandonado (Apéndice A del artículo)
output/               salidas: CSV, logs y figuras (output/figuras/)
docs/                 notas de método y de resultados de cada paso
insumos/              dos archivos externos pequeños (ver «Datos»)
data/                 no versionado: GEIH cruda (data/GEIH/) y bases intermedias (data/processed/)
reproducir.sh         corre todo en orden
requirements.in/.lock entorno fijado
```

## Datos

**GEIH (no incluida, 24 GB).** Los microdatos son públicos y están en el catálogo de microdatos del DANE (<https://microdatos.dane.gov.co>). Se descargan con [dane-data](https://github.com/IntegralIndefinida/DANE-data), que viene en el entorno:

```python
import dane_data as dd
dd.geih.download(root="data/GEIH/data")                   # 2007–2026
dd.geih.download(empalme=True, root="data/GEIH/empalme")  # series de empalme 2010–2020
```

`delete_zips=True` borra los ZIP después de extraerlos y ahorra unos 7 GB. Las salidas usan la GEIH de 2026 de enero a agosto, descargada entre octubre y noviembre de 2026. Las salidas de 2022–2026 usan el marco 2018. Para 2010–2020, `scripts/10_series_2007_2026.py` usa el empalme del DANE.

**Bases intermedias (no incluidas).** `data/processed/` guarda cuatro parquet que generan 01, 02 y 04.

**Insumos (incluidos).**

- `insumos/anex-IPC-Indices-sep2026.xlsx`: anexo de índices del IPC del DANE (septiembre de 2026). Es el deflactor de `11_tramos_salariales.py`.
- `insumos/kaitz_mensual.csv`: índice de Kaitz e informalidad por pensión mensuales, 2007–2026. Lo calcula `01b_kaitz_geih.py`, del componente macro del proyecto, que no está en este repositorio. `10_series_2007_2026.py` lo usa solo para comprobar que su serie de informalidad lo reproduce.

## Entorno

- Python 3.14.8. Las dependencias están fijadas con hashes en `requirements.lock`, y dane-data está fijado al commit `674776c`.

  ```bash
  uv venv --python 3.14.8 && source .venv/bin/activate
  uv pip sync requirements.lock
  ```

- Disco: 24 GB para la GEIH, más la caché de dane-data en `~/.cache/dane_data`.
- Memoria: los scripts de la línea principal corren con 15 GB de RAM. `apendice_a/03_did_apilado.py` no termina con 15 GB.

## Ejecución

```bash
./reproducir.sh              # línea principal: 01, 02, 04 y 09–16
./reproducir.sh --apendice   # además el Apéndice A: 06, apendice_a/05, 07 y 08 (sin 03)
```

Cada script resuelve sus rutas desde su propia ubicación, así que también se puede correr uno solo, por ejemplo `python scripts/13_tramos_final.py`. Los bootstrap (wild cluster restringido, 9.999 réplicas por defecto) usan semillas fijas.

## Correspondencia con el artículo

| Artículo | Salida | Script |
|---|---|---|
| Tabla 1, alzas y brecha media | `output/m2_delta_largo_brecha.csv` | 12 |
| § 4.3, redondeo de los salarios | `output/m2_redondeo_minimo.csv` | 14 |
| Figura 1 | `output/figuras/articulo_fig1_tramos.png`, `output/m2_tramos_final_perfil.csv` | 14, 13 |
| Tabla 2 | `output/m2_tramos_final.csv` | 13 |
| Tabla 3 | `output/m2_series_jerarquia.csv` | 10 |
| Tabla 4 | `output/m2_delta_largo_resumen.csv` | 12 |
| Figura 2 | `output/figuras/articulo_fig2_falsos2026.png`, `output/m2_delta_largo.csv` | 14, 12 |
| Tabla 5 | `output/m2_tramos_final.csv`, `output/m2_rev_sin_comercio.csv` | 13, 15 |
| § 6.4, sin Bogotá | `output/m2_rev_bogota.csv` | 15 |
| § 6.4, reponderación solo por área × sexo × edad | `output/m2_rev2_reponderar_ase.csv` | 16 |
| § 7, Kaitz por área | `output/m2_rev_kaitz_area.csv` | 15 |
| Apéndice A | `docs/resultados.md` | 01, 02, 04, 06 y `apendice_a/` |
| Apéndice B | `output/m2_series_cambios.csv`; δ del texto: `output/m2_otros_did.csv` | 10; 09 |

## Scripts

| Script | Qué hace | Salidas |
|---|---|---|
| `01_geih_personas.py` | Une los módulos de la GEIH 2022–2026 (marco 2018, 23 áreas) y clasifica el estado laboral con la informalidad oficial del DANE | `data/processed/geih_personas_2022_2026.parquet`, `output/m0b_log.txt` |
| `02_celdas_brecha.py` | Celdas, brecha salarial (exposición) y base apilada por experimento. Enero no entra en la medición porque `P6500` es el salario del mes anterior | `data/processed/did_apilado.parquet`, `output/m2_brecha_resumen.md` |
| `04_base_celda_mes.py` | Colapsa a celda × año × mes × mitad y verifica que reproduce la base de 02 | `data/processed/celda_mes.parquet`, `brecha_celdas.parquet` |
| `06_contaminacion_control.py` | Contaminación del grupo de comparación (Apéndice A). 10 reutiliza su `medias_decil` | `output/m2_contaminacion.csv` y otros `m2_*.csv` |
| `09_otros_efectos.py` | Incumplimiento, concentración en el mínimo, cotización de independientes, horas, contrataciones, jóvenes e incidencia por hogar | `output/m2_otros_*.csv` |
| `10_series_2007_2026.py` | Los indicadores de 09 en niveles desde 2007, con formalidad por protección social | `output/m2_series_*.csv` |
| `11_tramos_salariales.py` | Empleo asalariado por tramo de salario real (piloto del análisis por tramos) | `output/m2_tramos_*.csv` |
| `12_delta_2011_2026.py` | El δ por exposición para cada alza de 2011–2019 y 2023–2026 | `output/m2_delta_largo*.csv` |
| `13_tramos_final.py` | Corrida final por tramos, según el plan de análisis fijado antes de correrla | `output/m2_tramos_final*.csv` |
| `14_figuras_articulo.py` | Figuras del artículo y el redondeo del mínimo | `output/figuras/articulo_fig*.png`, `output/m2_redondeo_minimo.csv` |
| `15_revision_robustez.py`, `16_revision_ronda2.py` | Robusteces pedidas en la revisión: Bogotá, sin comercio ni alojamiento, Kaitz por área, reponderación por área × sexo × edad | `output/m2_rev_*.csv`, `output/m2_rev2_*.csv` |
| `did_motor.py` | WLS con efectos fijos sobre datos colapsados, errores CRV1 y wild cluster bootstrap con pesos (pyfixest no lo admite con WLS). Con `python scripts/did_motor.py` se autoverifica contra pyfixest | módulo |
| `did_datos.py` | Rutas, ventanas, colapso y reponderación por composición fija | módulo |
| `apendice_a/03_did_apilado.py` | DiD apilado sobre microdatos. Nunca corrió completo por falta de memoria; lo reemplaza `did_motor.py` | — |
| `apendice_a/05`, `07`, `08` | Tendencias paralelas, figuras de validez y cifras complementarias del diseño inicial | `output/m2_tendencias_*.csv`, `output/figuras/m2_*.png`, `output/m2_complementarias.csv` |

Los nombres de los scripts empiezan por dígito, así que no se pueden importar con `import`. Los que reutilizan funciones de otros los cargan con `importlib`, y las constantes se modifican en tiempo de ejecución. Por ejemplo, 13 cambia `WBAR` y `BORDES` de 11.

## Cuidados con los datos crudos

- Los CSV vienen en `latin-1` y separados por `;`, salvo enero de 2022, que viene con comas. Los nombres de archivos y carpetas cambian entre meses. dane-data maneja las dos cosas.
- Las uniones a nivel de persona usan `DIRECTORIO`, `SECUENCIA_P` y `ORDEN`. La GEIH son cortes transversales repetidos, no un panel.
- En 2026 la fracción con educación superior sube 2,1 pp ponderada, sin causa identificada (está en consulta con el DANE). Esto mueve personas entre celdas, y por eso 2026 se pondera con la composición educativa de 2025 (`did_datos.reponderar`).
- En agosto de 2026 el DANE ajustó los factores de expansión por el sismo del 10 de agosto.
- Bogotá pesa 32 % y las 23 áreas equivalen a unos 7 clústeres efectivos, así que la inferencia usa el wild cluster bootstrap restringido y no la F con G − 1.
- 2020 no sirve: la encuesta fue telefónica de marzo a julio.

## Notas (`docs/`)

- `resultados.md`: resultados del diseño inicial y de los otros efectos (Apéndice A).
- `verificacion_de_supuestos.md`: método, datos y resultados de la validación del DiD (tendencias paralelas y contaminación); el resumen está en `output/m2_validez.md`.
- `reporte_sutva.md`, `preguntas_sutva.md`: verificación de SUTVA y preguntas frecuentes sobre ella.

## Licencias

El código está bajo la licencia MIT (`LICENSE`). Las salidas de `output/` y las notas de `docs/` están bajo CC BY 4.0 (`LICENSE-CC-BY-4.0`). Los microdatos de la GEIH son del DANE: este repositorio no los redistribuye.

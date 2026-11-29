# ¿Quién absorbió el alza del salario mínimo de 2026 en Colombia? Código y salidas

Este repositorio tiene el código y las salidas del artículo *¿Quién absorbió el alza del salario mínimo de 2026 en Colombia? Salarios y empleo de bajo salario frente a doce años de alzas normales*. Todas las cifras salen de la Gran Encuesta Integrada de Hogares (GEIH) del DANE.

Hay dos diseños, cada uno en su carpeta. Los dos comparan 2026 con doce años de alzas normales (2011–2019 y 2023–2025):

- `tramos/`: empleo asalariado por tramo de salario real en múltiplos del mínimo. Es el diseño del artículo.
- `did/`: exposición de celdas (área × sexo × edad × educación), con el diseño inicial (DiD apilado 2023–2026) y su extensión a 2011–2026. Salió del artículo el 2026-11-23 y está en revisión.

Cada carpeta es autónoma: solo importa de `comun.py`, nunca de la otra. Las salidas de `*/output/` ya están calculadas y versionadas, así que cada cifra se puede revisar sin volver a correr nada.

## Contenido

```
comun.py              lo que comparten los dos diseños: carga de la GEIH 2007–2026, reponderación educativa,
                      IPC e indicadores del mercado laboral en niveles
data/                 anexo del IPC del DANE (ver «Datos») y, sin versionar, la GEIH cruda (data/GEIH/)
tramos/
  scripts/            10, 11, 13–17
  output/             salidas: CSV, logs y figuras (output/figuras/)
  docs/               notas de resultados
  insumos/            serie de informalidad por pensión del componente macro
did/
  scripts/            01, 02, 04, 06, 09, 12, 14, did_datos.py, did_motor.py
    apendice_a/       diseño inicial (03, 05, 07, 08)
  output/             salidas
  docs/               notas de método, validación y SUTVA
  data/               no versionado: bases intermedias (data/processed/)
reproducir.sh         corre los scripts en orden
requirements.in/.lock entorno fijado
```

## Datos

**GEIH (no incluida, 24 GB).** Los microdatos son públicos y están en el catálogo de microdatos del DANE (<https://microdatos.dane.gov.co>). Se descargan con [dane-data](https://github.com/IntegralIndefinida/DANE-data), que viene en el entorno:

```python
import dane_data as dd
dd.geih.download(root="data/GEIH/data")                   # 2007–2026
dd.geih.download(empalme=True, root="data/GEIH/empalme")  # series de empalme 2010–2020
```

`delete_zips=True` borra los ZIP después de extraerlos y ahorra unos 7 GB. Las salidas usan la GEIH de 2026 de enero a agosto, descargada entre octubre y noviembre de 2026. Las salidas de 2022–2026 usan el marco 2018. Para 2010–2020, `comun.cargar` usa el empalme del DANE.

**Bases intermedias (no incluidas).** `did/data/processed/` guarda cuatro parquet que generan 01, 02 y 04 de `did/`. `tramos/` no las usa.

**Insumos (incluidos).**

- `data/anex-IPC-Indices-sep2026.xlsx`: anexo de índices del IPC del DANE (septiembre de 2026). Lo leen `comun.ipc` (deflactor de los tramos) y `comun.inflacion_dic` (alza real de la figura 1 y brecha real del DiD).
- `tramos/insumos/kaitz_mensual.csv`: índice de Kaitz e informalidad por pensión mensuales, 2007–2026. Lo calcula `01b_kaitz_geih.py`, del componente macro del proyecto, que no está en este repositorio. `10_series_2007_2026.py` lo usa solo para comprobar que su serie de informalidad lo reproduce.

## Entorno

- Python 3.14.8. Las dependencias están fijadas con hashes en `requirements.lock`, y dane-data está fijado al commit `674776c`.

  ```bash
  uv venv --python 3.14.8 && source .venv/bin/activate
  uv pip sync requirements.lock
  ```

- Disco: 24 GB para la GEIH, más la caché de dane-data en `~/.cache/dane_data`.
- Memoria: los scripts corren con 15 GB de RAM, salvo `did/scripts/apendice_a/03_did_apilado.py`, que no termina con 15 GB.

## Ejecución

```bash
./reproducir.sh tramos            # el artículo: tramos/ 10, 11 y 13–17
./reproducir.sh did               # did/ 01, 02, 04, 09, 12 y 14
./reproducir.sh did --apendice    # además el diseño inicial: 06 y apendice_a/05, 07 y 08 (sin 03)
./reproducir.sh                   # los dos diseños
```

Cada script resuelve sus rutas desde su propia ubicación, así que también se puede correr uno solo, por ejemplo `python tramos/scripts/13_tramos_final.py`. Los bootstrap (wild cluster restringido, 9.999 réplicas por defecto) usan semillas fijas.

## Correspondencia con el artículo

| Artículo | Salida (en `tramos/`) | Script |
|---|---|---|
| Figura 1, alzas nominal y real | `output/figuras/articulo_fig_alzas.png`, `output/m2_alzas.csv` | 14 |
| Figura 2, § 2.4, asalariados que ganan el mínimo | `output/figuras/articulo_fig_en_minimo.png`, `output/m2_series_niveles.csv` | 14, 10 |
| § 6.2, redondeo de los salarios | `output/m2_redondeo_minimo.csv` | 14 |
| Figura 3 | `output/figuras/articulo_fig1_tramos.png`, `output/m2_tramos_final_perfil.csv` | 14, 13 |
| § 5.1, cobertura de la ventana, perfil de derrames y elección de W̄ | `output/m2_tramos_final_cobertura.csv`, `m2_tramos_final_derrames.csv`, `m2_tramos_final_regla.csv`, `m2_tramos_final_regla_placebos.csv` (ver `docs/eleccion_wbar.md`) | 13 |
| Tablas 1 y 7 | `output/m2_tramos_final.csv`; tabla 7 también `output/m2_rev_sin_comercio.csv` y `m2_rev2_reponderar_ase.csv` | 13, 15, 16 |
| Tabla 4, resultados según W̄ | `output/m2_tramos_final_wbar.csv` | 13 |
| Tablas 2 y 3, crecimiento real e intervalos de los deciles | `output/m2_series_jerarquia.csv` | 10 |
| Tabla 6, § 6.5, Bogotá y las otras 22 ciudades | `output/m2_rev_bogota_descriptivos.csv`, `m2_rev_bogota_resumen.csv`, `m2_rev_bogota.csv` | 15 |
| § 6.6, reponderación solo por área × sexo × edad | `output/m2_rev2_reponderar_ase.csv` | 16 |
| § 7, Kaitz por área | `output/m2_rev_kaitz_area.csv` | 15 |
| Tabla 5, § 6.4, otras cabeceras y zona rural | `output/m2_zonas.csv`, `m2_zonas_diferencias.csv`, `m2_zonas_muestra.csv`, `m2_zonas_derrames.csv` | 17 |
| Apéndice | `output/m2_series_cambios.csv` | 10 |

## Scripts

Los nombres de los scripts empiezan por dígito, así que no se pueden importar con `import`. Los que reutilizan funciones de otro script de su carpeta lo cargan con `importlib`, y las constantes se modifican en tiempo de ejecución. Por ejemplo, 13 cambia `WBAR` y `BORDES` de 11. Lo que usan los dos diseños está en `comun.py`, que cada carpeta importa añadiendo la raíz a `sys.path`.

**`tramos/scripts/`**

| Script | Qué hace | Salidas |
|---|---|---|
| `10_series_2007_2026.py` | Los indicadores de `comun.py` en niveles desde 2007, con formalidad por protección social | `output/m2_series_*.csv` |
| `11_tramos_salariales.py` | Empleo asalariado por tramo de salario real (piloto del análisis por tramos) | `output/m2_tramos_*.csv` |
| `13_tramos_final.py` | Corrida final por tramos: empleo asalariado total, efecto salarial con W̄ = 0,75, tabla por W̄, perfil de derrames y la regla del plan como robustez (`docs/eleccion_wbar.md`) | `output/m2_tramos_final*.csv` |
| `14_figuras_articulo.py` | Figuras 1 (alzas), 2 (en el mínimo) y 3 (tramos) y redondeo del mínimo | `output/figuras/articulo_fig*.png`, `output/m2_alzas.csv`, `output/m2_redondeo_minimo.csv` |
| `15_revision_robustez.py`, `16_revision_ronda2.py` | Robusteces pedidas en la revisión: Bogotá, sin comercio ni alojamiento, Kaitz por área, reponderación por área × sexo × edad | `output/m2_rev_*.csv`, `output/m2_rev2_*.csv` |
| `17_tramos_zonas.py` | La especificación principal en las otras cabeceras y en la zona rural (departamento en lugar de área), frente a las 23 ciudades. Notas en `docs/zonas.md` | `output/m2_zonas*.csv` |

**`did/scripts/`**

| Script | Qué hace | Salidas |
|---|---|---|
| `01_geih_personas.py` | Une los módulos de la GEIH 2022–2026 (marco 2018, 23 áreas) y clasifica el estado laboral con la informalidad oficial del DANE | `data/processed/geih_personas_2022_2026.parquet`, `output/m0b_log.txt` |
| `02_celdas_brecha.py` | Celdas, brecha salarial (exposición) y base apilada por experimento. Enero no entra en la medición porque `P6500` es el salario del mes anterior | `data/processed/did_apilado.parquet`, `output/m2_brecha_resumen.md` |
| `04_base_celda_mes.py` | Colapsa a celda × año × mes × mitad y verifica que reproduce la base de 02 | `data/processed/celda_mes.parquet`, `brecha_celdas.parquet` |
| `06_contaminacion_control.py` | Contaminación del grupo de comparación del diseño inicial | `output/m2_contaminacion.csv` y otros `m2_*.csv` |
| `09_otros_efectos.py` | δ por exposición y niveles 2022–2026 de los indicadores de `comun.py`: incumplimiento, concentración en el mínimo, cotización de independientes, horas, contrataciones, jóvenes e incidencia por hogar | `output/m2_otros_*.csv` |
| `12_delta_2011_2026.py` | El δ por exposición para cada alza de 2011–2019 y 2023–2026 | `output/m2_delta_largo*.csv` |
| `14_figura_falsos2026.py` | δ por par de años con 2026 resaltado | `output/figuras/articulo_fig2_falsos2026.png` |
| `did_motor.py` | WLS con efectos fijos sobre datos colapsados, errores CRV1 y wild cluster bootstrap con pesos (pyfixest no lo admite con WLS). Con `python did/scripts/did_motor.py` se autoverifica contra pyfixest | módulo |
| `did_datos.py` | Rutas, ventanas y colapso por celda-mes | módulo |
| `apendice_a/03_did_apilado.py` | DiD apilado sobre microdatos. Nunca corrió completo por falta de memoria; lo reemplaza `did_motor.py` | — |
| `apendice_a/05`, `07`, `08` | Tendencias paralelas, figuras de validez y cifras complementarias del diseño inicial | `output/m2_tendencias_*.csv`, `output/figuras/m2_*.png`, `output/m2_complementarias.csv` |

## Cuidados con los datos crudos

- Los CSV vienen en `latin-1` y separados por `;`, salvo enero de 2022, que viene con comas. Los nombres de archivos y carpetas cambian entre meses. dane-data maneja las dos cosas.
- Las uniones a nivel de persona usan `DIRECTORIO`, `SECUENCIA_P` y `ORDEN`. La GEIH son cortes transversales repetidos, no un panel.
- En 2026 la fracción con educación superior sube 2,1 pp ponderada, sin causa identificada (está en consulta con el DANE). Esto mueve personas entre celdas, y por eso 2026 se pondera con la composición educativa de 2025 (`comun.reponderar`).
- En agosto de 2026 el DANE ajustó los factores de expansión por el sismo del 10 de agosto.
- Bogotá pesa 32 % y las 23 áreas equivalen a unos 7 clústeres efectivos, así que la inferencia del DiD usa el wild cluster bootstrap restringido y no la F con G − 1.
- 2020 no sirve: la encuesta fue telefónica de marzo a julio.

## Notas

- `tramos/docs/resultados.md`: series 2007–2026, tramos piloto y final, y robustez de la revisión.
- `tramos/docs/zonas.md`: el análisis por tramos en las otras cabeceras y en la zona rural.
- `did/docs/resultados.md`: resultados del diseño inicial, de los otros efectos y del δ 2011–2026.
- `did/docs/verificacion_de_supuestos.md`: método, datos y resultados de la validación del DiD (tendencias paralelas y contaminación); el resumen está en `did/output/m2_validez.md`.
- `did/docs/reporte_sutva.md`, `preguntas_sutva.md`: verificación de SUTVA y preguntas frecuentes sobre ella.

## Licencias

El código está bajo la licencia MIT (`LICENSE`). Las salidas de `*/output/` y las notas de `*/docs/` están bajo CC BY 4.0 (`LICENSE-CC-BY-4.0`). Los microdatos de la GEIH son del DANE: este repositorio no los redistribuye.

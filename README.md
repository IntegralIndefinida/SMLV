# Subieron los salarios, no cayó el empleo: el mínimo de 2026 en Colombia. Código y salidas

Este repositorio tiene el código y las salidas del artículo *Subieron los salarios, no cayó el empleo: el mínimo de 2026 en Colombia frente a doce años de alzas normales*. Todas las cifras salen de la Gran Encuesta Integrada de Hogares (GEIH) del DANE.

El análisis compara la distribución de los empleos asalariados por tramo de salario real, en múltiplos del mínimo, en 2026 y en doce años de alzas normales (2011–2019 y 2023–2025), que sirven también de falsos 2026 para la inferencia. Las salidas de `output/` ya están calculadas y versionadas, así que cada cifra se puede revisar sin volver a correr nada. El repositorio tiene solo lo que usa el artículo; el diseño por celdas (DiD con exposición continua), que salió del artículo, está en la historia de git hasta el commit `8321a33`.

## Contenido

```
comun.py              carga de la GEIH 2007–2026, reponderación educativa, IPC e indicadores del mercado laboral en niveles
scripts/              10, 11 y 13–19 (11 es un módulo: lo usa 13)
output/               salidas: CSV, logs de consola de 10 y 13, y figuras (output/figuras/)
data/                 anexo del IPC del DANE (ver «Datos») y, sin versionar, la GEIH cruda (data/GEIH/)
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

`delete_zips=True` borra los ZIP después de extraerlos y ahorra unos 7 GB. Las salidas usan la GEIH de 2026 de enero a agosto, descargada entre octubre y noviembre de 2026. Para 2010–2020, `comun.cargar` usa el empalme del DANE; desde 2022, el marco 2018.

**Insumo incluido.** `data/anex-IPC-Indices-sep2026.xlsx`: anexo de índices del IPC del DANE (septiembre de 2026). Lo leen `comun.ipc` (deflactor de los tramos y de los deciles) y `comun.inflacion_dic` (alza real de la figura 1).

## Entorno

- Python 3.14.8. Las dependencias están fijadas con hashes en `requirements.lock`, y dane-data está fijado al commit `674776c`.

  ```bash
  uv venv --python 3.14.8 && source .venv/bin/activate
  uv pip sync requirements.lock
  ```

- Disco: 24 GB para la GEIH, más la caché de dane-data en `~/.cache/dane_data`.
- Memoria: los scripts corren con 15 GB de RAM.

## Ejecución

```bash
./reproducir.sh       # 10 y 13–19, en ese orden
```

Cada script resuelve sus rutas desde su propia ubicación, así que también se puede correr uno solo, por ejemplo `python scripts/13_tramos_final.py`. 14 lee las salidas de 10 y 13, así que va después de ellos. Con la caché de dane-data llena, la corrida completa tarda unos 6 minutos. Los logs de `output/` son la salida de consola de 10 (`m2_series_log.txt`) y 13 (`m2_tramos_final_log.txt`).

## Correspondencia con el artículo

| Artículo | Salida (en `output/`) | Script |
|---|---|---|
| § 1, ocupados que no cotizan a pensión | `m2_series_niveles.csv` (`ocupados_cotizan`, 2025) | 10 |
| § 1, ocupados del país que ganan el mínimo | `m2_ocupados_en_minimo.csv` | 19 |
| Figura 1, § 2.1, alzas nominal y real | `figuras/articulo_fig_alzas.png`, `m2_alzas.csv` | 14 |
| Figura 2, § 2.4, asalariados que ganan el mínimo | `figuras/articulo_fig_en_minimo.png`, `m2_series_niveles.csv` | 14, 10 |
| § 4.1, registros por año y población de 15 años o más | `m2_series_log.txt` | 10 |
| § 4.2, asalariados sin salario reportado | `m2_tramos_sin_salario.csv` | 13 |
| § 4.3, salto de la educación superior en 2026 | `m2_salto_educativo.csv` | 18 |
| § 5.1, asalariados que cubre cada ventana y elección de W̄ | `m2_tramos_final_cobertura.csv`, `m2_tramos_final_derrames.csv` | 13 |
| § 5.3, cambio por encima de 1,75 mínimos | `m2_tramos_final.csv` (fila `principal`, `todos`: `arriba_pp`, `arriba_min_normales`, `arriba_max_normales`), `m2_tramos_final_cobertura.csv` | 13 |
| Tabla 1 | `m2_tramos_final.csv` (variante `principal`) | 13 |
| Tablas 2 y 3, crecimiento real e intervalos de los deciles | `m2_series_jerarquia.csv` | 10 |
| Figura 3, § 6.2, cambio por tramo y bandas de 0,25 | `figuras/articulo_fig1_tramos.png`, `m2_tramos_final_perfil.csv`, `m2_tramos_final_derrames.csv` | 14, 13 |
| § 6.2, redondeo de los salarios | `m2_redondeo_minimo.csv` | 14 |
| Tabla 4, resultados según W̄ | `m2_tramos_final_wbar.csv` | 13 |
| Tabla 5, § 6.4, otras cabeceras y zona rural | `m2_zonas.csv`, `m2_zonas_diferencias.csv`, `m2_zonas_muestra.csv`, `m2_zonas_derrames.csv` | 17 |
| Tabla 6, § 6.5, Bogotá y las otras 22 ciudades | `m2_rev_bogota_descriptivos.csv`, `m2_rev_bogota_resumen.csv`, `m2_rev_bogota.csv` | 15 |
| Tabla 7, § 6.6, robustez | `m2_tramos_final.csv`, `m2_rev_sin_comercio.csv`, `m2_rev2_reponderar_ase.csv` | 13, 15, 16 |
| § 6.6, crecimiento del percentil 90 formal | `m2_tramos_final_deflactor.csv` | 13 |
| § 7, mínimo frente al salario mediano formal por área | `m2_rev_kaitz_area.csv` | 15 |
| § 6.7, § 7 y apéndice, otros márgenes | `m2_series_cambios.csv`; contratados de 2022–2026 en `m2_series_niveles.csv` | 10 |

## Scripts

Los nombres de los scripts empiezan por dígito, así que no se pueden importar con `import`. Los que reutilizan funciones de otro script lo cargan con `importlib`: 13 usa las de 11 (y cambia `WBAR` en tiempo de ejecución), y 15, 16 y 17 usan las de 13. Lo común está en `comun.py`, que cada script importa añadiendo la raíz a `sys.path`.

| Script | Qué hace | Salidas |
|---|---|---|
| `10_series_2007_2026.py` | Los indicadores de `comun.py` en niveles desde 2007, con formalidad por protección social, y los deciles del salario formal | `m2_series_niveles.csv`, `m2_series_cambios.csv`, `m2_series_jerarquia.csv` |
| `11_tramos_salariales.py` | Módulo: empleos por tramo de salario real, efecto salarial y estadísticos de la ventana. No se corre solo | — |
| `13_tramos_final.py` | Especificación principal: empleo asalariado total, efecto salarial con W̄ = 0,75, tabla por W̄, perfil de derrames, robustez de la tabla 7 y asalariados sin salario | `m2_tramos_final*.csv`, `m2_tramos_sin_salario.csv` |
| `14_figuras_articulo.py` | Figuras 1 (alzas), 2 (en el mínimo) y 3 (tramos) y redondeo del mínimo | `figuras/articulo_fig*.png`, `m2_alzas.csv`, `m2_redondeo_minimo.csv` |
| `15_revision_robustez.py`, `16_revision_ronda2.py` | Bogotá y las otras 22 ciudades, sin comercio ni alojamiento, Kaitz por área y reponderación por área × sexo × edad | `m2_rev_*.csv`, `m2_rev2_*.csv` |
| `17_tramos_zonas.py` | La especificación principal en las otras cabeceras y en la zona rural (departamento en lugar de área), frente a las 23 ciudades | `m2_zonas*.csv` |
| `18_salto_educativo.py` | Fracción de la población de 15 años o más con educación superior, enero–agosto, por año y, en 2025–2026, por edad y área | `m2_salto_educativo.csv` |
| `19_ocupados_en_minimo.py` | Fracción de los ocupados de todo el país que gana el mínimo, 2025 y 2026 | `m2_ocupados_en_minimo.csv` |

## Cuidados con los datos crudos

- Los CSV vienen en `latin-1` y separados por `;`, salvo enero de 2022, que viene con comas. Los nombres de archivos y carpetas cambian entre meses. dane-data maneja las dos cosas.
- La GEIH son cortes transversales repetidos, no un panel.
- En 2026 la fracción con educación superior sube 2,1 pp ponderada, sin causa identificada (está en consulta con el DANE). Por eso 2026 se pondera con la composición educativa de 2025 (`comun.reponderar`).
- En agosto de 2026 el DANE ajustó los factores de expansión por el sismo del 10 de agosto.
- 2020 no sirve: la encuesta fue telefónica de marzo a julio.

## Licencias

El código está bajo la licencia MIT (`LICENSE`). Las salidas de `output/` están bajo CC BY 4.0 (`LICENSE-CC-BY-4.0`). Los microdatos de la GEIH son del DANE: este repositorio no los redistribuye.

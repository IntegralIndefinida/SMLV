# Subieron los salarios, sin una caída distinguible del empleo: el mínimo de 2026 en Colombia. Código y salidas

Este repositorio tiene el código y las salidas del artículo *Subieron los salarios, sin una caída distinguible del empleo: el mínimo de 2026 en Colombia*. Todas las cifras salen de la Gran Encuesta Integrada de Hogares (GEIH) del DANE.

El análisis compara la distribución de los empleos asalariados por tramo de salario real, en múltiplos del mínimo, en 2026 y en doce años de alzas normales (2011–2019 y 2023–2025), que sirven también de falsos 2026 para la inferencia. Las salidas de `output/` ya están calculadas y versionadas, así que cada cifra se puede revisar sin volver a correr nada. El repositorio tiene solo lo que usa el artículo.

## Contenido

```
scripts/              01–12, funciones.py (carga de la GEIH 2010–2026, reponderación educativa e IPC),
                      ejecutar.py (corre todo en orden) y prueba_estimador.py (prueba sin la GEIH)
output/               salidas: CSV, log de consola de 01 y figuras (output/figuras/)
data/                 anexos del IPC y del PIB del DANE (ver «Datos») y, sin versionar, la GEIH cruda (data/GEIH/)
requirements.in/.lock entorno fijado
```

## Datos

**GEIH (no incluida, 24 GB).** Los microdatos son públicos y están en el catálogo de microdatos del DANE (<https://microdatos.dane.gov.co>). Se descargan con [dane-data](https://github.com/IntegralIndefinida/DANE-data), que viene en el entorno:

```python
import dane_data as dd
dd.geih.download(range(2021, 2027), raiz="data/GEIH/data")                   # 2021 (marco 2005) y marco 2018
dd.geih.download(range(2010, 2020), empalme=True, raiz="data/GEIH/empalme")  # empalme 2010–2019
```

`borrar_zips=True` borra los ZIP después de extraerlos y ahorra unos 7 GB. Las salidas usan la GEIH de 2026 de enero a septiembre, descargada entre octubre y noviembre de 2026 (septiembre, el 30 de noviembre). Todas las comparaciones usan los mismos meses en cada año: febrero–septiembre, porque la encuesta pregunta el salario del mes anterior. Solo la reponderación por educación fija la composición con enero–septiembre. Para 2010–2019, `funciones.cargar` usa el empalme del DANE; desde 2022, el marco 2018.

**Insumos incluidos.** `data/anex-IPC-Indices-sep2026.xlsx`: anexo de índices del IPC del DANE (septiembre de 2026). Lo leen `funciones.ipc` (deflactor de los tramos y de los deciles) y `funciones.inflacion_dic` (alza real de la figura 1). `data/anex-ProduccionConstantes-IIItrim2026.xlsx`: anexo del PIB trimestral del DANE (tercer trimestre de 2026, actualizado el 17 de noviembre de 2026; series encadenadas de volumen). Lo lee `04_revision_robustez.pib_ene_sep` (§ 5.3 y contrafactual con el ciclo de la tabla 7).

## Entorno

- Python 3.14.8. Las dependencias están fijadas con hashes en `requirements.lock`, y dane-data está fijado en la versión 0.6.1 (commit `202cdb1`), la que cita el artículo.

  ```bash
  uv venv --python 3.14.8 && source .venv/bin/activate
  uv pip sync requirements.lock
  ```

- Disco: 24 GB para la GEIH, más la caché de dane-data en `~/.cache/dane_data` y la de los scripts en `data/cache/` (los años ya armados; se rehace sola si cambian los datos o el código, y se puede borrar).
- Memoria: unos 6 GB libres; el máximo es el de 04.

## Ejecución

```bash
python scripts/ejecutar.py       # prueba_estimador.py y, si pasa, 01 a 12, en ese orden
python scripts/prueba_estimador.py   # prueba del estimador y de las reglas de carga con datos inventados: segundos, sin la GEIH
```

Cada script resuelve sus rutas desde su propia ubicación, así que también se puede correr uno solo, por ejemplo `python scripts/02_tramos_final.py`. Algunos leen salidas de otros: 03 las de 01 y 02; 04 y 05 las de 02; 07 las de 01, 02 y 04; 08 las de 02 y 07; 10 las de 02 a 09; 11 las de 02 y 04; y 12 las de 01 y 04, además de usar funciones de 11. Si cambia uno, hay que volver a correr los que lo leen. `ejecutar.py` corre cada script en su propio proceso y guarda en `output/` la salida de consola de 01 (`m2_series_log.txt`).

## Correspondencia con el artículo

El resumen, § 1, § 7 y § 9 repiten cifras de § 6, que salen de la fila de su tabla o sección.

| Artículo | Salida (en `output/`) | Script |
|---|---|---|
| § 1, ocupados que no cotizan a pensión | `m2_series_niveles.csv` (`ocupados_cotizan`, 2025) | 01 |
| § 1, ocupados del país que ganan el mínimo | `m2_ocupados_en_minimo.csv` | 06 |
| § 6.1, informales del país que ganan el mínimo, enero–marzo y febrero–septiembre | `m2_informales_en_minimo.csv` | 06 |
| Figura 1, § 2.1, alzas nominal y real | `figuras/articulo_fig_alzas.png`, `m2_alzas.csv` | 03 |
| Figura 2, § 2.4, asalariados que ganan el mínimo | `figuras/articulo_fig_en_minimo.png`, `m2_fig_en_minimo.csv` (de `m2_series_niveles.csv`) | 03, 01 |
| Figuras 1 a 3 de la versión en inglés (SSRN) | `figuras/articulo_fig_alzas_en.pdf`, `figuras/articulo_fig_en_minimo_en.pdf`, `figuras/articulo_fig1_tramos_en.pdf` (y sus `.png`) | 03 |
| § 4.1, registros por año y población de 15 años o más | `m2_series_log.txt` | 01 |
| § 4.2, asalariados sin salario reportado | `m2_tramos_sin_salario.csv` | 02 |
| § 4.3, salto de la educación superior en 2026 | `m2_salto_educativo.csv` | 01 |
| § 4.3, prueba de balance de la muestra de 2026 (estrato, tenencia y cuartos de la vivienda) | `m2_balance.csv` | 09 |
| § 5.1, asalariados que cubre cada ventana y elección de W̄ | `m2_tramos_final_cobertura.csv`, `m2_tramos_final_derrames.csv` | 02 |
| § 5.3, cambio por encima de 1,75 mínimos | `m2_tramos_final.csv` (fila `principal`, `todos`: `arriba_pp`, `arriba_min_normales`, `arriba_max_normales`), `m2_tramos_final_cobertura.csv` | 02 |
| § 5.3, crecimiento del PIB de enero–septiembre, 2026 y años normales | `m2_pib.csv` | 04 |
| Tabla 1 | `m2_tramos_final.csv` (variante `principal`) | 02 |
| Tablas 2 y A2 (la tabla 2 sin reponderar), crecimiento real por grupo de deciles: promedios y rango de los 12 años normales | `m2_series_jerarquia_resumen.csv` (2026 y `2026 sin reponderar`; por año en `m2_series_jerarquia.csv`) | 01 |
| Tabla 3, intervalos de los deciles | `m2_series_jerarquia.csv` | 01 |
| Figura 3, § 6.2, cambio por tramo y bandas de 0,25 | `figuras/articulo_fig1_tramos.png`, `m2_fig_tramos.csv` (de `m2_tramos_final_perfil.csv`), `m2_tramos_final_derrames.csv` | 03, 02 |
| § 6.2, redondeo de los salarios | `m2_redondeo_minimo.csv` | 03 |
| Tabla 4, resultados según W̄ | `m2_tramos_final_wbar.csv` | 02 |
| Tabla 5, § 6.4, otras cabeceras y zona rural | `m2_zonas.csv`, `m2_zonas_diferencias.csv`, `m2_zonas_muestra.csv`, `m2_zonas_derrames.csv` | 05 |
| Tabla 6, § 6.5 y § 7, Bogotá y las otras 22 ciudades (la diferencia y su rango en los años normales en `m2_rev_bogota.csv`) | `m2_rev_bogota_descriptivos.csv`, `m2_rev_bogota_resumen.csv`, `m2_rev_bogota.csv` | 04 |
| Tabla 7, § 6.6, robustez | `m2_tramos_final.csv`, `m2_rev_bogota_resumen.csv` (variante `resto`: sin Bogotá), `m2_rev_sin_comercio.csv`, `m2_rev2_reponderar_ase.csv`, `m2_rev3_reponderar_estrato.csv`, `m2_rev4_robustez.csv` (reponderación simétrica en tres niveles y con la educación detallada desde 2023, también sin Bogotá para § 6.6; sin agosto; salarios faltantes repartidos por celdas; y contrafactual con el ciclo) | 02, 04 |
| Tabla A4 del apéndice, § 6.6, formales e informales en las pruebas de robustez | las mismas salidas de la tabla 7; las razones, en `m2_razones.csv` | 02, 04, 10 |
| Tabla A5 del apéndice, § 6.4, § 6.6 y § 7, resultados por edad, educación, tamaño de la empresa y mordida de la ciudad | `m2_grupos.csv` | 04 |
| § 1, § 6.5, § 6.6, § 7 y § 9, efecto sobre el empleo por nivel educativo y por composición, con y sin la educación fija, en las 23 ciudades y sin Bogotá | `m2_educacion.csv`; formales bajo el nuevo mínimo por nivel en `m2_educacion_expuestos.csv` | 11 |
| § 6.5 y § 9, el aumento de los informales sin Bogotá por tamaño de la empresa y educación | `m2_informales_tamano.csv` | 04 |
| § 1, § 6.5, § 8 y § 9, los informales antes de 2026, 2023–2025 como contrafactual sin Bogotá y correlación entre años seguidos | `m2_falsos_2026*.csv`, `m2_contrafactual_reciente.csv` | 12 |
| § 8, cobertura de la banda con la correlación entre años seguidos | `m2_cobertura.csv` | 12 |
| § 6.6, § 7, § 9 y nota de la tabla A5, las 22 ciudades con tres medidas de la mordida | `m2_mordida_medidas.csv`, `m2_mordida_area.csv` | 12 |
| § 6.7, jornada legal media de la ventana y horas de los formales | `m2_jornada.csv` | 12 |
| § 6.3, cambio del empleo asalariado en 2026 y promedio de los años normales | `m2_tramos_final_perfil.csv` (`cambio_bruto` y `contrafactual`, sumados sobre los tramos) | 02 |
| § 7, efecto por bimestre | `m2_trayectoria.csv` | 11 |
| § 6.8, elasticidad al salario propio con la definición de Cengiz et al. (2019) y su banda, con el IPC y con el percentil 90 | `m2_elasticidad_cengiz.csv` | 11 |
| § 6.6, crecimiento del percentil 90 formal | `m2_tramos_final_deflactor.csv` | 02 |
| § 7 y tabla A3 del apéndice, mínimo frente al salario mediano formal por área | `m2_mordida_area.csv` | 12 |
| § 6.1, ingreso de los cuenta propia (efecto faro) | `m2_faro_cuenta_propia.csv` | 08 |
| § 6.1, acumulación en el tramo del nuevo mínimo (asalariados informales y cuenta propia) | `m2_faro_acumulacion.csv` | 08 |
| Tabla 8, § 6.7, § 6.3 y § 6.5, estados de la población (adónde fueron los empleos) y ocupación total (fila `ocupados`) | `m2_estados.csv`, `m2_estados_diferencia.csv` | 08 |
| Resumen, § 1, § 6.1, § 6.3, § 7 y § 9, efectos en número de empleos y empleos bajo el nuevo mínimo (b₋₁) | `m2_empleos.csv`; los de la reponderación simétrica son `empleo_pct` de `m2_rev4_robustez.csv` × `b1_empleos` de `m2_empleos.csv` | 08, 04 |
| § 5.3, cuenta propia en 2014 y 2018 (años electorales), y § 6.7, ocupación en 2019 | `m2_estados_eventos.csv` | 08 |
| Tabla 9, § 6.8, predicciones previas frente a la banda y mordida del alza | `m2_predicciones.csv`, `m2_predicciones_insumos.csv` | 07 |
| § 6.8, las predicciones para febrero–septiembre frente a la banda sin comercio ni alojamiento | `m2_predicciones.csv`, `m2_predicciones_sin_comercio.csv` | 07 |
| § 5.2 y todo el artículo, razón con el mayor año normal de cada efecto | `m2_razones.csv` (archivo de origen, fila y medida) | 10 |
| § 6.7 y tabla A1 del apéndice, otros márgenes | `m2_series_cambios.csv` | 01 |

## Scripts

Los nombres de los scripts empiezan por dígito, así que no se pueden importar con `import`: 03, 04, 05, 07, 08, 09, 11 y 12 cargan 02 con `importlib.import_module("02_tramos_final")` para usar sus funciones, y 12 carga también 11. Lo común está en `funciones.py`, que los scripts importan con `import funciones` porque está en la misma carpeta.

| Script | Qué hace | Salidas |
|---|---|---|
| `01_series.py` | Los indicadores del mercado laboral en niveles desde 2010, con formalidad por protección social; los deciles del salario formal; y la fracción con educación superior por año y, en 2025–2026, por edad y área | `m2_series_niveles.csv`, `m2_series_cambios.csv`, `m2_series_jerarquia*.csv`, `m2_salto_educativo.csv` |
| `02_tramos_final.py` | Empleos por tramo de salario real y especificación principal: empleo asalariado total, efecto salarial con W̄ = 0,75, tabla por W̄, perfil de derrames, robustez de la tabla 7 y asalariados sin salario | `m2_tramos_final*.csv`, `m2_tramos_sin_salario.csv` |
| `03_figuras_articulo.py` | Figuras 1 (alzas), 2 (en el mínimo) y 3 (tramos) y redondeo del mínimo | `figuras/articulo_fig*` (PNG y PDF), `m2_alzas.csv`, `m2_fig_*.csv` (datos de las figuras 2 y 3), `m2_redondeo_minimo.csv` |
| `04_revision_robustez.py` | Bogotá y las otras 22 ciudades, sin comercio ni alojamiento, reponderación solo por área × sexo × edad, por educación × estrato y simétrica (cada año a la composición del anterior, en tres niveles o con la educación detallada desde 2023), sin agosto, salarios faltantes repartidos por celdas, contrafactual con el crecimiento del PIB y resultados por edad, educación, tamaño de la empresa y mordida de la ciudad | `m2_rev_*.csv`, `m2_rev2_reponderar_ase.csv`, `m2_rev3_reponderar_estrato.csv`, `m2_rev4_robustez.csv`, `m2_pib.csv`, `m2_grupos.csv`, `m2_informales_tamano.csv` |
| `05_tramos_zonas.py` | La especificación principal en las otras cabeceras y en la zona rural (departamento en lugar de área), frente a las 23 ciudades | `m2_zonas*.csv` |
| `06_ocupados_en_minimo.py` | Fracción de los ocupados de todo el país que gana el mínimo, 2025 y 2026, y número de informales que lo ganan | `m2_ocupados_en_minimo.csv`, `m2_informales_en_minimo.csv` |
| `07_predicciones.py` | Elasticidades del empleo al mínimo de la literatura llevadas a la unidad de la banda del empleo formal, elasticidad máxima compatible y mordida del alza (nuevo mínimo sobre la mediana de 2025) | `m2_predicciones*.csv` |
| `08_estados.py` | Seis estados de la población (asalariado formal e informal, cuenta propia, otros ocupados, desempleo e inactividad) y la ocupación total frente a un año normal, en las 23 ciudades, Bogotá y el resto; y el estimador de 02 con el ingreso laboral de los cuenta propia (efecto faro) | `m2_estados*.csv`, `m2_empleos.csv`, `m2_faro_*.csv` |
| `09_balance.py` | Prueba de balance de 2026: características de la vivienda que no entran en la reponderación (estrato, tenencia, cuartos), sin reponderar y con la composición fija, frente a los falsos 2026 | `m2_balance.csv` |
| `funciones.py` | Carga de la GEIH, reponderación educativa, IPC (y su promedio de enero a agosto, el de los salarios de febrero–septiembre) y cuantil ponderado | módulo |
| `10_razones.py` | Razón con el mayor año normal de cada efecto (\|efecto de 2026\| / mayor \|falso 2026\|), que el artículo reporta en lugar del valor p de rango; comprueba que la razón pasa de 1 solo cuando el p es el mínimo | `m2_razones.csv` |
| `11_educacion_trayectoria.py` | El efecto sobre el empleo por nivel educativo y por composición (comprueba que las partes suman el de las tablas 1 y 6), el efecto por bimestre y la elasticidad al salario propio con la definición de Cengiz et al. (2019), con su banda | `m2_educacion*.csv`, `m2_trayectoria.csv`, `m2_elasticidad_cengiz.csv` |
| `12_antecedentes_mordida.py` | El efecto de cada año normal y la correlación entre años seguidos, la cobertura simulada con ella, 2023–2025 como contrafactual sin Bogotá, las 22 ciudades por tres medidas de la mordida (comprueba que reproduce la tabla 6) y la jornada legal frente a las horas observadas | `m2_falsos_2026*.csv`, `m2_contrafactual_reciente.csv`, `m2_mordida_*.csv`, `m2_jornada.csv`, `m2_cobertura.csv` |
| `ejecutar.py` | Corre `prueba_estimador.py` y, si pasa, 01 a 12 en orden; guarda el log de 01 y lista las salidas que quedaron distintas de las de git, también si un script falla | `m2_series_log.txt` |

## Cuidados con los datos crudos

- Los CSV vienen en `latin-1` y separados por `;`, salvo enero de 2022, que viene con comas. Los nombres de archivos y carpetas cambian entre meses. dane-data maneja las dos cosas.
- La GEIH son cortes transversales repetidos, no un panel.
- En los montos, 98 y 99 son «no sabe» y «no informa», y 999.999.999 también es «no informa»: `funciones.cargar` deja vacíos el salario (P6500) y el ingreso laboral (INGLABO) con esos valores, como dane-data. En enero de 2022 hay 1.355 asalariados de las 23 ciudades con salario de 98 o 99 pesos. También deja vacíos 999, 9.999 y 99.999, con los que algunos encuestadores llenaron hasta 2021 (dane-data no los quita): 96 salarios de 9.999 en 2010–2019, 27 de ellos en Valledupar en 2018; los de 100.000.000 (uno o dos en algunos años) son salarios altos, no códigos.
- En 2026 la fracción con educación superior sube 2,1 pp ponderada, sin causa identificada (está en consulta con el DANE). Por eso 2026 se pondera con la composición educativa de 2025 (`funciones.reponderar`).
- En agosto de 2026 el DANE ajustó los factores de expansión por el sismo del 10 de agosto.
- 2020 no entra en ninguna salida: la encuesta fue telefónica de marzo a julio y, de marzo a noviembre, `AREA` trae el departamento también fuera de las ciudades, así que las 23 no se pueden separar (`funciones.cargar` se detiene).

## Licencias

El código está bajo la licencia MIT (`LICENSE`). Las salidas de `output/` están bajo CC BY 4.0 (`LICENSE-CC-BY-4.0`). Los microdatos de la GEIH son del DANE: este repositorio no los redistribuye.

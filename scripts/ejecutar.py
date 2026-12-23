"""Corre la prueba con datos inventados (prueba_estimador.py) y, si pasa, en orden todos los scripts del artículo (01 a
12); guarda la salida de consola de 01 y 02 en output/.

Requiere la GEIH en data/GEIH/ y el entorno de requirements.lock (ver README). Cada script corre en su propio
proceso, así que la memoria se libera entre uno y otro.

Uso: python scripts/ejecutar.py
"""
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI.parent / "output"
# leen salidas de otros: 03 de 01 y 02; 04 y 05 de 02; 07 de 01, 02 y 04; 08 de 02 y 07; 10 de 02 a 09; 11 de 02 y 04; 12 de 01 y 04. 03, 04, 05, 07, 08, 09, 11 y 12 importan 02
ORDEN = ["01_series", "02_tramos_final", "03_figuras_articulo", "04_revision_robustez", "05_tramos_zonas",
         "06_ocupados_en_minimo", "07_predicciones", "08_estados", "09_balance", "10_razones", "11_educacion_trayectoria",
         "12_antecedentes_mordida"]
LOGS = {"01_series": "m2_series_log.txt", "02_tramos_final": "m2_tramos_final_log.txt"}   # § 4.1 cita el de 01


def main():
    assert sorted(ORDEN) == sorted(p.stem for p in AQUI.glob("[0-9][0-9]_*.py")), "ORDEN no cubre todos los scripts numerados"
    # segundos y sin la GEIH: si el estimador o la carga se rompen, para antes de reescribir output/
    subprocess.run([sys.executable, str(AQUI / "prueba_estimador.py")], check=True)
    try:
        for s in ORDEN:
            print(f"== scripts/{s}", flush=True)
            p = subprocess.Popen([sys.executable, str(AQUI / f"{s}.py")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True)
            lineas = []
            for linea in p.stdout:
                print(linea, end="", flush=True)
                lineas.append(linea)
            if p.wait():
                sys.exit(f"{s}.py falló con código {p.returncode}")
            if s in LOGS:
                (SALIDA / LOGS[s]).write_text("".join(lineas))
    finally:   # también si un script falla: output/ queda con salidas nuevas y viejas
        # si una salida cambia sin que cambie el código, cambió la GEIH, una dependencia o dane-data (editable, puede ir por
        # delante del lock con el mismo número de versión)
        print("== salidas distintas de las de git (sin contar los PDF, que llevan la fecha):", flush=True)
        subprocess.run('git status --short -- output ":!*.pdf"', shell=True, cwd=AQUI.parent)


if __name__ == "__main__":
    main()

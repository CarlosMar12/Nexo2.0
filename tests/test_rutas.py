"""Los archivos de NEXO (datos/...) se guardan junto al proyecto, sin importar desde qué carpeta se lance el script."""
import os
import subprocess
import sys
from pathlib import Path

import main
import rutas

PROYECTO = Path(__file__).resolve().parent.parent


def test_datos_esta_en_la_carpeta_del_proyecto_y_es_absoluta(monkeypatch):
    if os.environ.get("NEXO_DATOS"):
        return  # alguien eligió otra carpeta a propósito
    assert rutas.RAIZ == PROYECTO and rutas.DATOS == PROYECTO / "datos" and rutas.DATOS.is_absolute()


def test_las_rutas_por_defecto_no_dependen_del_directorio_actual(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main.crear_registro_llm()._ruta == rutas.DATOS / "uso_llm.csv"
    assert rutas.DATOS.is_absolute() and not str(rutas.DATOS).startswith(str(tmp_path))


def test_nexo_datos_permite_elegir_otra_carpeta(tmp_path):
    env = {**os.environ, "NEXO_DATOS": str(tmp_path / "mis_datos"),
           "PYTHONPATH": os.pathsep.join([str(PROYECTO), os.environ.get("PYTHONPATH", "")])}
    salida = subprocess.run([sys.executable, "-c", "import rutas; print(rutas.DATOS)"], cwd=tmp_path, env=env,
                            capture_output=True, text=True, check=True).stdout.strip()
    assert salida == str((tmp_path / "mis_datos").resolve())


def test_importar_desde_otra_carpeta_da_la_misma_ruta(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "NEXO_DATOS"}
    env["PYTHONPATH"] = os.pathsep.join([str(PROYECTO), os.environ.get("PYTHONPATH", "")])
    salida = subprocess.run([sys.executable, "-c", "import rutas; print(rutas.DATOS)"], cwd=tmp_path, env=env,
                            capture_output=True, text=True, check=True).stdout.strip()
    assert salida == str(PROYECTO / "datos")
    assert not (tmp_path / "datos").exists()

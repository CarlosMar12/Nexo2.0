import shutil
import subprocess
from pathlib import Path

import pytest

PRUEBAS_JS = Path(__file__).with_name("nexo.test.js")


def test_logica_javascript_de_la_interfaz_web():
    """Ejecuta nexo.test.js con node (si no está instalado se omite)."""
    if shutil.which("node") is None:
        pytest.skip("node no está instalado")
    resultado = subprocess.run(["node", str(PRUEBAS_JS)], capture_output=True, text=True, timeout=60)
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
    assert "OK (" in resultado.stdout

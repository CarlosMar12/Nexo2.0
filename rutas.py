"""Rutas de los archivos que genera NEXO, ancladas a la carpeta del proyecto (no a desde dónde lances el script).

Con la variable de entorno NEXO_DATOS se puede elegir otra carpeta (los tests la usan para no ensuciar el proyecto).
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SKILLS = RAIZ / "skills"  # las skills forman parte del proyecto (se editan a mano), no son datos generados
DATOS = Path(os.environ.get("NEXO_DATOS") or RAIZ / "datos").resolve()

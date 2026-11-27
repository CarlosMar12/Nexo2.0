"""Lee las skills desde archivos .md de una carpeta (una skill por archivo)."""
from pathlib import Path

from dominio.excepciones import ErrorPersistencia
from dominio.skills import CatalogoSkills, Skill


class RepositorioSkills:
    """Carga skills con este formato (la cabecera va entre dos líneas «---»):

        ---
        nombre: explicar_facil
        descripcion: Explica un concepto de forma sencilla
        ---
        Instrucciones completas para el modelo...

    Un archivo mal escrito no impide arrancar NEXO: se omite y queda anotado en `avisos`."""

    # Guarda la carpeta (puede no existir: entonces no hay skills).
    def __init__(self, carpeta):
        self._carpeta = Path(carpeta)
        self.avisos = []

    # Devuelve el CatalogoSkills con los .md válidos de la carpeta; los inválidos se anotan en `avisos`.
    def cargar(self) -> CatalogoSkills:
        self.avisos = []
        if not self._carpeta.is_dir():
            return CatalogoSkills()
        skills, nombres = [], set()
        for ruta in sorted(self._carpeta.glob("*.md")):
            try:
                skill = self._leer(ruta)
            except (ValueError, ErrorPersistencia) as e:
                self.avisos.append(f"{ruta.name}: {e}")
                continue
            if skill.nombre in nombres:
                self.avisos.append(f"{ruta.name}: el nombre '{skill.nombre}' ya lo usa otra skill")
                continue
            nombres.add(skill.nombre)
            skills.append(skill)
        return CatalogoSkills(skills)

    # Lee un archivo y lo convierte en Skill (ValueError/ErrorPersistencia si no se puede).
    @staticmethod
    def _leer(ruta) -> Skill:
        try:
            # utf-8-sig: el Bloc de notas de Windows a veces añade una marca BOM al principio
            lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeDecodeError) as e:
            raise ErrorPersistencia(f"no se pudo leer ({type(e).__name__})") from e
        if not lineas or lineas[0].strip() != "---":
            raise ValueError("debe empezar con una línea «---» y la cabecera nombre/descripcion")
        try:
            fin = next(i for i in range(1, len(lineas)) if lineas[i].strip() == "---")
        except StopIteration:
            raise ValueError("falta la segunda línea «---» que cierra la cabecera") from None
        cabecera = {}
        for linea in lineas[1:fin]:
            if ":" in linea:
                clave, _, valor = linea.partition(":")
                cabecera[clave.strip().lower()] = valor.strip()
        return Skill(cabecera.get("nombre"), cabecera.get("descripcion"), "\n".join(lineas[fin + 1:]))

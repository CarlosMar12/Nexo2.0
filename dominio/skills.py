"""Skills: guías de instrucciones que el modelo llm carga solo cuando las necesita.

Una skill es un texto (cómo explicar, cómo redactar un correo, qué tono usar...). El modelo ve solo el
nombre y la descripción de cada una; si la petición encaja, llama a la herramienta `usar_skill` y recibe
las instrucciones completas para seguirlas al responder."""
from dominio.excepciones import ArgumentosInvalidos
from dominio.herramientas import Herramienta


class Skill:
    """Una skill: nombre corto (sin espacios), descripción de cuándo usarla e instrucciones completas."""

    # Valida los tres campos; el nombre solo admite letras, números y guion bajo.
    def __init__(self, nombre, descripcion, instrucciones):
        nombre = str(nombre or "").strip()
        if not nombre or not nombre.replace("_", "").isalnum() or not nombre.isascii():
            raise ValueError(f"Nombre de skill no válido: {nombre!r} (usa letras sin tildes, números y _)")
        if not str(descripcion or "").strip():
            raise ValueError(f"La skill '{nombre}' necesita una descripción")
        if not str(instrucciones or "").strip():
            raise ValueError(f"La skill '{nombre}' no tiene instrucciones")
        self.nombre = nombre.lower()
        self.descripcion = " ".join(str(descripcion).split())
        self.instrucciones = str(instrucciones).strip()

    # Texto para listados: «📘 nombre: descripción».
    def __str__(self):
        return f"📘 {self.nombre}: {self.descripcion}"


class CatalogoSkills:
    """Conjunto de skills disponibles, por nombre. Dos skills con el mismo nombre no pueden convivir."""

    # Guarda las skills; lanza ValueError si hay nombres repetidos.
    def __init__(self, skills=()):
        self._skills = {}
        for skill in skills:
            if skill.nombre in self._skills:
                raise ValueError(f"Hay dos skills con el nombre '{skill.nombre}'")
            self._skills[skill.nombre] = skill

    # Skills ordenadas por nombre.
    def todas(self):
        return [self._skills[n] for n in sorted(self._skills)]

    # La skill con ese nombre (sin distinguir mayúsculas) o None.
    def obtener(self, nombre):
        return self._skills.get(str(nombre or "").strip().lower())

    # Nombres de las skills, ordenados.
    def nombres(self):
        return sorted(self._skills)

    # Nº de skills (para len(catalogo) y para saber si está vacío).
    def __len__(self):
        return len(self._skills)


class UsarSkill(Herramienta):
    """Herramienta con la que el modelo carga las instrucciones de una skill."""

    # Crea la herramienta; el parámetro `nombre` solo admite las skills del catálogo.
    def __init__(self, catalogo):
        super().__init__(
            "usar_skill",
            "Carga las instrucciones de una skill. Úsala ANTES de responder cuando la petición encaje con "
            "la descripción de una skill, y sigue sus instrucciones",
            {"type": "object",
             "properties": {"nombre": {"type": "string", "enum": catalogo.nombres(),
                                       "description": "Nombre de la skill a cargar"}},
             "required": ["nombre"]},
        )
        self._catalogo = catalogo

    # Devuelve las instrucciones de la skill; si no existe, error con las que sí hay.
    def ejecutar(self, **kwargs) -> str:
        nombre = kwargs.get("nombre")
        if not isinstance(nombre, str) or not nombre.strip():
            raise ArgumentosInvalidos("Falta el argumento 'nombre'")
        skill = self._catalogo.obtener(nombre)
        if skill is None:
            raise ArgumentosInvalidos(f"No existe la skill {nombre!r}. Disponibles: {', '.join(self._catalogo.nombres())}")
        return f"Skill «{skill.nombre}» cargada. Sigue estas instrucciones al responder:\n\n{skill.instrucciones}"

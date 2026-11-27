import pytest

from dominio.excepciones import ArgumentosInvalidos
from dominio.herramientas import Herramienta
from dominio.skills import CatalogoSkills, Skill, UsarSkill


def skill(nombre="explicar_facil", descripcion="Explica fácil", instrucciones="Usa una analogía."):
    return Skill(nombre, descripcion, instrucciones)


@pytest.mark.parametrize("nombre", ["", "  ", "con espacio", "tilde_ñ", "guion-medio", None])
def test_nombres_no_validos(nombre):
    with pytest.raises(ValueError):
        skill(nombre=nombre)


def test_descripcion_e_instrucciones_son_obligatorias():
    with pytest.raises(ValueError):
        skill(descripcion=" ")
    with pytest.raises(ValueError):
        skill(instrucciones="")


def test_el_nombre_se_guarda_en_minusculas_y_la_descripcion_en_una_linea():
    s = Skill("Explicar_Facil", "una\n  descripción   larga", "texto")
    assert s.nombre == "explicar_facil" and s.descripcion == "una descripción larga"


def test_catalogo_busca_sin_distinguir_mayusculas_y_ordena():
    c = CatalogoSkills([skill("zeta"), skill("alfa")])
    assert c.nombres() == ["alfa", "zeta"] and c.obtener(" ALFA ").nombre == "alfa" and c.obtener("nada") is None
    assert len(c) == 2 and [s.nombre for s in c.todas()] == ["alfa", "zeta"]


def test_catalogo_no_admite_nombres_repetidos():
    with pytest.raises(ValueError):
        CatalogoSkills([skill("a"), skill("a")])


def test_usar_skill_es_una_herramienta_con_esquema_limitado_a_las_skills_que_hay():
    h = UsarSkill(CatalogoSkills([skill("a"), skill("b")]))
    assert isinstance(h, Herramienta) and h.nombre == "usar_skill"
    assert h.esquema()["function"]["parameters"]["properties"]["nombre"]["enum"] == ["a", "b"]
    assert h.esquema()["function"]["parameters"]["required"] == ["nombre"]


def test_usar_skill_devuelve_las_instrucciones():
    h = UsarSkill(CatalogoSkills([skill()]))
    salida = h.ejecutar(nombre="Explicar_Facil")
    assert "explicar_facil" in salida and "Usa una analogía." in salida


@pytest.mark.parametrize("argumentos", [{}, {"nombre": ""}, {"nombre": 5}])
def test_usar_skill_sin_nombre_valido(argumentos):
    with pytest.raises(ArgumentosInvalidos):
        UsarSkill(CatalogoSkills([skill()])).ejecutar(**argumentos)


def test_usar_skill_desconocida_lista_las_que_hay():
    with pytest.raises(ArgumentosInvalidos, match="explicar_facil"):
        UsarSkill(CatalogoSkills([skill()])).ejecutar(nombre="inventada")

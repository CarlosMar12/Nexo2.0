from dominio.skills import CatalogoSkills, Skill
from servicios.instrucciones import construir_instrucciones


def test_sin_skills_solo_hay_la_base():
    for catalogo in (None, CatalogoSkills()):
        texto = construir_instrucciones(catalogo)
        assert "NEXO" in texto and "TechNova" in texto and "usar_skill" not in texto


def test_con_skills_las_lista_con_nombre_y_descripcion():
    texto = construir_instrucciones(CatalogoSkills([Skill("b_skill", "Hace B", "x"), Skill("a_skill", "Hace A", "x")]))
    assert "usar_skill" in texto
    assert texto.index("- a_skill: Hace A") < texto.index("- b_skill: Hace B")


def test_no_filtra_las_instrucciones_completas_de_las_skills():
    texto = construir_instrucciones(CatalogoSkills([Skill("a", "Hace A", "INSTRUCCION-SECRETA-LARGA")]))
    assert "INSTRUCCION-SECRETA-LARGA" not in texto  # solo se cargan cuando el modelo llama a usar_skill

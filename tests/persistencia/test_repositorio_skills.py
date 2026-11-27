from persistencia.repositorio_skills import RepositorioSkills
from tests.ayudantes import RAIZ

BUENA = "---\nnombre: saludo\ndescripcion: Saluda con cariño\n---\nDi hola con una sonrisa.\nY despídete.\n"


def cargar(carpeta):
    repo = RepositorioSkills(carpeta)
    return repo.cargar(), repo.avisos


def test_carga_una_skill(tmp_path):
    (tmp_path / "saludo.md").write_text(BUENA, encoding="utf-8")
    catalogo, avisos = cargar(tmp_path)
    s = catalogo.obtener("saludo")
    assert avisos == [] and s.descripcion == "Saluda con cariño"
    assert s.instrucciones == "Di hola con una sonrisa.\nY despídete."


def test_acepta_archivos_con_marca_bom_de_windows(tmp_path):
    (tmp_path / "saludo.md").write_text(BUENA, encoding="utf-8-sig")
    catalogo, avisos = cargar(tmp_path)
    assert avisos == [] and catalogo.nombres() == ["saludo"]


def test_carpeta_inexistente_es_un_catalogo_vacio(tmp_path):
    catalogo, avisos = cargar(tmp_path / "no_existe")
    assert len(catalogo) == 0 and avisos == []


def test_ignora_lo_que_no_es_markdown(tmp_path):
    (tmp_path / "notas.txt").write_text(BUENA, encoding="utf-8")
    assert len(cargar(tmp_path)[0]) == 0


def test_un_archivo_roto_se_omite_con_aviso_y_los_buenos_siguen(tmp_path):
    (tmp_path / "a_buena.md").write_text(BUENA, encoding="utf-8")
    (tmp_path / "b_sin_cabecera.md").write_text("solo texto", encoding="utf-8")
    (tmp_path / "c_sin_cierre.md").write_text("---\nnombre: x\ndescripcion: y\ntexto", encoding="utf-8")
    (tmp_path / "d_sin_descripcion.md").write_text("---\nnombre: d\n---\ntexto", encoding="utf-8")
    (tmp_path / "e_nombre_malo.md").write_text("---\nnombre: con espacios\ndescripcion: y\n---\nt", encoding="utf-8")
    (tmp_path / "f_vacia.md").write_text("", encoding="utf-8")
    catalogo, avisos = cargar(tmp_path)
    assert catalogo.nombres() == ["saludo"]
    assert len(avisos) == 5 and all(a.split(":")[0].endswith(".md") for a in avisos)


def test_nombre_repetido_conserva_la_primera_y_avisa(tmp_path):
    (tmp_path / "a.md").write_text(BUENA, encoding="utf-8")
    (tmp_path / "b.md").write_text(BUENA.replace("Saluda con cariño", "Otra"), encoding="utf-8")
    catalogo, avisos = cargar(tmp_path)
    assert catalogo.obtener("saludo").descripcion == "Saluda con cariño" and "b.md" in avisos[0]


def test_las_skills_incluidas_en_el_proyecto_son_validas():
    catalogo, avisos = cargar(RAIZ / "skills")
    assert avisos == []
    assert set(catalogo.nombres()) >= {"atencion_cliente", "estilo_tolkien", "explicar_facil", "redactar_email", "revisar_codigo"}

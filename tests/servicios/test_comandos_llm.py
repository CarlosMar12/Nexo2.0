import pytest

from servicios.comandos_llm import AVISO_SOLO_LLM, PROMPT_PRESENTACION, es_presentate


@pytest.mark.parametrize("texto", ["/presentate", "/Presentate", "/preséntate", "  /PRESENTATE  ", "/PRESÉNTATE"])
def test_reconoce_el_comando_con_o_sin_tilde(texto):
    assert es_presentate(texto)


@pytest.mark.parametrize("texto", ["presentate", "/presentate ahora", "hola /presentate", "/modelo llm", "", "/presentatex"])
def test_no_confunde_otros_textos(texto):
    assert not es_presentate(texto)


def test_el_prompt_pide_estilo_tolkien_y_es_honesto_con_los_limites():
    assert "Tolkien" in PROMPT_PRESENTACION and "mago" in PROMPT_PRESENTACION
    # cuenta las herramientas y skills que sí usa, y es honesto con lo que no hace
    for capacidad in ("calculadora", "conversor", "reloj", "skills"):
        assert capacidad in PROMPT_PRESENTACION
    for limite in ("internet", "equivocarte", "de ejemplo"):
        assert limite in PROMPT_PRESENTACION
    assert "no usas la calculadora" not in PROMPT_PRESENTACION  # ya no es cierto desde el Paso 14
    assert "sin copiar frases" in PROMPT_PRESENTACION  # no se piden pasajes de los libros
    assert len(PROMPT_PRESENTACION) < MAX_MENSAJE_WEB  # cabe en un mensaje normal


def test_el_aviso_explica_como_usar_el_llm():
    assert "llm" in AVISO_SOLO_LLM


MAX_MENSAJE_WEB = 2000

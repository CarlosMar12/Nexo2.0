import pytest

from dominio.excepciones import ErrorAgente, PeticionInvalida
from dominio.mensaje import Mensaje
from dominio.validacion import validar_peticion

U = Mensaje("usuario", "hola")


def test_peticion_valida_no_lanza():
    validar_peticion([U], 150, 0.7)
    validar_peticion([U, Mensaje("asistente", "hola"), Mensaje("usuario", "otra")], 1, 0)
    validar_peticion([U], 10, 2)  # límites inclusivos


def test_peticion_invalida_es_error_agente():
    assert issubclass(PeticionInvalida, ErrorAgente)


def test_lista_vacia():
    with pytest.raises(PeticionInvalida):
        validar_peticion([], 150, 0.7)


def test_mensaje_vacio_o_en_blanco():
    for texto in ("", "   "):
        with pytest.raises(PeticionInvalida):
            validar_peticion([Mensaje("usuario", texto)], 150, 0.7)


def test_primer_mensaje_no_es_usuario():
    with pytest.raises(PeticionInvalida):
        validar_peticion([Mensaje("asistente", "hola")], 150, 0.7)


def test_resumen_automatico_delante_es_valido():
    resumen = Mensaje("asistente", "[Resumen de 6 mensajes anteriores] Temas: envíos")
    validar_peticion([resumen, U], 150, 0.7)


def test_max_tokens_invalido():
    for valor in (0, -5, 1.5, "100", None, True):
        with pytest.raises(PeticionInvalida):
            validar_peticion([U], valor, 0.7)


def test_temperature_fuera_de_rango_o_tipo():
    for valor in (-0.1, 2.1, "0.5", None, True, float("nan")):
        with pytest.raises(PeticionInvalida):
            validar_peticion([U], 150, valor)

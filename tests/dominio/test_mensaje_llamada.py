import pytest

from dominio.mensaje import Conversacion, Mensaje

LLAMADA = {"id": "call_1", "nombre": "calculadora", "argumentos": {"a": 1, "b": 2, "operacion": "+"}}


def test_un_resultado_de_herramienta_guarda_su_llamada():
    m = Mensaje("herramienta", "1 + 2 = 3", llamada=LLAMADA)
    assert m.llamada == LLAMADA


def test_sin_llamada_el_mensaje_se_guarda_como_siempre():
    m = Mensaje("herramienta", "3")
    assert m.llamada is None and "llamada" not in m.to_dict()


def test_la_llamada_no_se_puede_modificar_desde_fuera():
    m = Mensaje("herramienta", "3", llamada=LLAMADA)
    m.llamada["argumentos"]["a"] = 99
    LLAMADA_ORIGINAL = {"a": 1, "b": 2, "operacion": "+"}
    assert m.llamada["argumentos"] == LLAMADA_ORIGINAL


def test_ida_y_vuelta_por_json():
    m = Mensaje("herramienta", "3", llamada=LLAMADA)
    assert Mensaje.from_dict(m.to_dict()).llamada == LLAMADA


def test_una_conversacion_guardada_antes_de_existir_llamada_sigue_cargando():
    datos = {"id": "abc", "mensajes": [{"rol": "usuario", "contenido": "hola"},
                                       {"rol": "herramienta", "contenido": "4"}]}
    assert Conversacion.from_dict(datos).get_mensajes()[1].llamada is None


@pytest.mark.parametrize("rol,llamada", [
    ("usuario", LLAMADA),                                   # solo las herramientas llevan llamada
    ("herramienta", "calculadora"),                         # tiene que ser un diccionario
    ("herramienta", {"nombre": ""}),                        # con nombre
    ("herramienta", {"nombre": "x", "argumentos": [1]}),    # argumentos = diccionario
    ("herramienta", {"nombre": "x", "id": 5}),              # id = texto
])
def test_llamadas_no_validas(rol, llamada):
    with pytest.raises(ValueError):
        Mensaje(rol, "x", llamada=llamada)

import pytest

from dominio.uso import Tarifa, UsoLLM, estimar_tokens


def test_total_de_tokens():
    assert UsoLLM(10, 5).total == 15 and UsoLLM(10, 5).estimado is False


def test_tarifa_por_defecto_cobra_solo_la_salida():
    assert Tarifa().coste(UsoLLM(1000, 250)) == 0.002          # 250 × 0,008 / 1000
    assert Tarifa().coste(UsoLLM(0, 0)) == 0


def test_tarifa_con_precio_de_entrada():
    t = Tarifa(precio_entrada_1k=0.002, precio_salida_1k=0.01)
    assert t.coste(UsoLLM(2000, 500)) == 0.009                 # 0,004 + 0,005


def test_estimar_tokens_como_la_conversacion():
    assert estimar_tokens("") == 0
    assert estimar_tokens("uno dos tres cuatro cinco") == 7   # 5 palabras × 1,3 = 6,5 → 7

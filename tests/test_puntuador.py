"""Tests del criterio de puntuación por reglas (modo demo).

Describen el comportamiento esperado: si tu implementación de
puntuar_por_reglas los pasa, el criterio es razonable.
"""
from pathlib import Path

import pytest

from buscador_empleo.fuentes import DemoFuente
from buscador_empleo.modelos import Perfil
from buscador_empleo.puntuador import puntuar_por_reglas

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def puntos():
    perfil = Perfil.desde_toml(RAIZ / "perfil.toml")
    ofertas = DemoFuente(RAIZ / "datos/ofertas_demo.json").obtener()
    return {o.empresa: puntuar_por_reglas(o, perfil) for o in ofertas}


def test_rango_0_100(puntos):
    assert all(0 <= p.puntuacion <= 100 for p in puntos.values())


def test_junior_n8n_latam_puntua_alto(puntos):
    assert puntos["FlowForge Labs"].puntuacion >= 70


def test_senior_y_lead_puntuan_bajo(puntos):
    assert puntos["ScaleCo"].puntuacion < 30
    assert puntos["Quantia"].puntuacion < 30


def test_ubicacion_no_valida_penaliza(puntos):
    # Junior Python, pero exige vivir en EE. UU.
    assert puntos["DataPeak"].puntuacion < puntos["PromptWorks"].puntuacion


def test_sin_aptitudes_comunes_puntua_bajo(puntos):
    assert puntos["PixelPush"].puntuacion < 40


def test_motivos_y_coincidencias(puntos):
    p = puntos["FlowForge Labs"]
    assert p.motivos, "Debe explicar al menos un motivo"
    assert "n8n" in p.aptitudes_coincidentes


def test_aprendibles_suman_y_dificiles_restan():
    from buscador_empleo.modelos import Oferta

    perfil = Perfil(nombre="X", nivel="junior", aptitudes=("python",), aprendibles=("flask",), dificiles=("kubernetes",))
    base = dict(id="1", titulo="Python dev", empresa="E", url="", ubicacion="", fuente="t")
    solo = puntuar_por_reglas(Oferta(**base, etiquetas=("python",), descripcion=""), perfil)
    con_flask = puntuar_por_reglas(Oferta(**base, etiquetas=("python",), descripcion="We use Flask."), perfil)
    con_k8s = puntuar_por_reglas(Oferta(**base, etiquetas=("python", "kubernetes"), descripcion=""), perfil)
    assert con_flask.puntuacion == solo.puntuacion + 5
    assert con_k8s.puntuacion == solo.puntuacion - 5

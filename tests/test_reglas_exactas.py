"""Cada fila de la tabla de criterios del README, comprobada con su valor exacto.

Nacieron del mutation testing: con tests de umbral ("< 30") se podía invertir una
regla (p. ej. sumar en vez de restar por senior) y todo seguía en verde.
"""
import pytest

from buscador_empleo.fuentes import _oferta_desde_remotive
from buscador_empleo.modelos import Oferta, Perfil
from buscador_empleo.puntuador import puntuar_por_reglas

PERFIL = Perfil(nombre="X", nivel="junior", aptitudes=("python", "n8n", "sql", "api", "git", "linux"),
                aprendibles=("flask", "docker", "bash"), dificiles=("rust", "kubernetes"),
                palabras_excluidas=("senior",), zonas_validas=("latam", "worldwide"))


def oferta(titulo="Dev", etiquetas=(), descripcion="", ubicacion=""):
    return Oferta(id="1", titulo=titulo, empresa="E", url="u", etiquetas=tuple(etiquetas),
                  ubicacion=ubicacion, descripcion=descripcion, fuente="t")


@pytest.mark.parametrize("o, esperado", [
    (oferta(etiquetas=["python"]), 15),                                   # aptitud en etiquetas
    (oferta(descripcion="We use Python daily"), 15),                      # aptitud solo en descripción
    (oferta(etiquetas=["python", "n8n", "sql"]), 45),                     # 15 c/u
    (oferta(etiquetas=["python", "n8n", "sql", "api", "git"]), 70),       # 75 -> tope 70
    (oferta(etiquetas=["python", "flask"]), 20),                          # aprendible +5
    (oferta(etiquetas=["python", "n8n", "rust"]), 25),                    # difícil -5
    (oferta(titulo="Junior dev", etiquetas=["python"]), 35),              # junior +20
    (oferta(titulo="SENIOR dev", etiquetas=["python", "n8n", "sql"]), 25),  # senior -20 (sin distinguir mayúsculas)
    (oferta(etiquetas=["python", "n8n", "sql"], ubicacion="USA only"), 20),  # zona no válida -25
    (oferta(etiquetas=["python", "n8n", "sql"], ubicacion="LATAM"), 45),     # zona válida: sin cambio
    (oferta(etiquetas=["python", "n8n", "sql"], ubicacion=""), 45),          # sin ubicación: sin cambio
    (oferta(titulo="junior", etiquetas=["python", "n8n", "sql", "api", "git", "flask", "docker", "bash"]), 100),  # tope 100
    (oferta(etiquetas=["rust"]), 0),                                      # nunca negativo
])
def test_regla_exacta(o, esperado):
    assert puntuar_por_reglas(o, PERFIL).puntuacion == esperado


def test_motivos_explican_cada_regla():
    o = oferta(titulo="Senior Python dev", etiquetas=["python", "flask", "docker", "rust"], ubicacion="Europe")
    r = puntuar_por_reglas(o, PERFIL)
    assert r.motivos == [
        "Coinciden 1 de tus aptitudes",
        "Podrías aprender rápido: flask, docker",
        "Pide algo difícil para tu nivel: rust",
        "Pide perfil senior: aplica solo si te ves capaz",
        "Exige residir en: Europe",
    ]
    assert r.aptitudes_coincidentes == ["python"]


def test_sin_coincidencias_lo_dice():
    r = puntuar_por_reglas(oferta(titulo="junior"), PERFIL)
    assert r.motivos == ["No pide ninguna de tus aptitudes", "Abierta a perfiles junior o primer empleo"]


def test_etiquetas_cuentan_aunque_no_esten_en_el_texto():
    # "c++"-style: la etiqueta coincide exacta aunque la regex del texto no la encuentre
    perfil = Perfil(nombre="X", nivel="junior", aptitudes=("c++",))
    assert puntuar_por_reglas(oferta(etiquetas=["c++"]), perfil).puntuacion == 15


def test_mapeo_completo_de_remotive():
    j = {"id": 9, "title": "T", "company_name": "C", "url": "https://r/9", "tags": ["Python", "N8N"],
         "candidate_required_location": "LATAM", "description": "<b>x</b>", "job_type": "full_time", "salary": "$1K"}
    assert _oferta_desde_remotive(j) == Oferta(
        id="remotive-9", titulo="T", empresa="C", url="https://r/9", etiquetas=("python", "n8n"),
        ubicacion="LATAM", descripcion="x", fuente="Remotive", tipo="full_time", salario="$1K")


def test_campos_ausentes_quedan_vacios_y_descripcion_se_recorta():
    o = _oferta_desde_remotive({"id": 1, "description": "a" * 5000})
    assert (o.titulo, o.empresa, o.url, o.etiquetas, o.ubicacion, o.tipo, o.salario) == ("", "", "", (), "", "", "")
    assert len(o.descripcion) == 3000

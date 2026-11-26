from pathlib import Path

from buscador_empleo.fuentes import DemoFuente, limpiar_html
from buscador_empleo.modelos import Perfil, Puntuacion

RAIZ = Path(__file__).resolve().parents[1]


def test_limpiar_html_quita_etiquetas_y_entidades():
    assert limpiar_html("<p>Hola&nbsp;<b>mundo</b></p>\n\n") == "Hola mundo"


def test_demo_fuente_normaliza_ofertas():
    ofertas = DemoFuente(RAIZ / "datos/ofertas_demo.json").obtener()
    assert len(ofertas) == 8
    o = ofertas[0]
    assert o.id == "remotive-1" and o.fuente == "Demo"
    assert "<p>" not in o.descripcion
    assert all(t == t.lower() for t in o.etiquetas)


def test_perfil_desde_toml_pasa_a_minusculas(tmp_path):
    ruta = tmp_path / "p.toml"
    ruta.write_text('[perfil]\nnombre="X"\nnivel="junior"\naptitudes=["Python","N8N"]\n', encoding="utf-8")
    p = Perfil.desde_toml(ruta)
    assert p.aptitudes == ("python", "n8n")
    assert p.palabras_excluidas == ()


def test_puntuacion_valida_rango():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Puntuacion(puntuacion=150, motivos=[], aptitudes_coincidentes=[])


def test_perfil_lee_todos_los_campos_en_minusculas(tmp_path):
    ruta = tmp_path / "p.toml"
    ruta.write_text(
        '[perfil]\nnombre="Ana"\nnivel="junior"\naptitudes=["Python"]\naprendibles=["Flask"]\n'
        'dificiles=["Rust"]\npalabras_excluidas=["Senior"]\nzonas_validas=["LATAM"]\nresumen="Hola"\n',
        encoding="utf-8")
    assert Perfil.desde_toml(ruta) == Perfil(
        nombre="Ana", nivel="junior", aptitudes=("python",), aprendibles=("flask",), dificiles=("rust",),
        palabras_excluidas=("senior",), zonas_validas=("latam",), resumen="Hola")

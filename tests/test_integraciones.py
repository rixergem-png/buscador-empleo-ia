"""Integraciones externas probadas sin red ni API: se sustituyen por dobles de prueba."""
import io
import json
from types import SimpleNamespace
from urllib.parse import parse_qs

import pytest

from buscador_empleo import cli, fuentes, notificador
from buscador_empleo.modelos import Oferta, Perfil, Puntuacion

TRABAJO = {"id": 7, "title": "Junior n8n dev", "company_name": "ACME", "url": "https://remotive.com/x",
           "tags": ["n8n"], "candidate_required_location": "LATAM", "description": "<p>Hola</p>"}


class RespuestaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def oferta():
    return Oferta(id="1", titulo="Dev", empresa="E", url="u", etiquetas=("python",), ubicacion="LATAM",
                  descripcion="d", fuente="Demo")


def test_remotive_descarga_y_usa_cache(tmp_path, monkeypatch):
    llamadas = []

    def urlopen_falso(peticion, timeout):
        llamadas.append(peticion.full_url)
        return RespuestaFalsa(json.dumps({"jobs": [TRABAJO]}).encode())

    monkeypatch.setattr(fuentes.urllib.request, "urlopen", urlopen_falso)
    f = fuentes.RemotiveFuente(cache=tmp_path / "c.json")
    primera, segunda = f.obtener(), f.obtener()
    assert len(llamadas) == 1, "la segunda llamada debe salir de la caché"
    assert "category=software-dev" in llamadas[0]
    assert primera == segunda and primera[0].fuente == "Remotive" and primera[0].descripcion == "Hola"


def test_cache_caducada_vuelve_a_descargar(tmp_path, monkeypatch):
    cache = tmp_path / "c.json"
    cache.write_text(json.dumps({"jobs": []}))
    monkeypatch.setattr(fuentes, "CACHE_SEGUNDOS", -1)  # cualquier caché está caducada
    monkeypatch.setattr(fuentes.urllib.request, "urlopen",
                        lambda p, timeout: RespuestaFalsa(json.dumps({"jobs": [TRABAJO]}).encode()))
    assert len(fuentes.RemotiveFuente(cache=cache).obtener()) == 1


def test_consola_sin_resultados(capsys):
    notificador.a_consola([])
    assert "No hay ofertas" in capsys.readouterr().out


def test_telegram_sin_credenciales_no_envia(monkeypatch, oferta):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert notificador.a_telegram([(oferta, Puntuacion(puntuacion=80, motivos=["m"], aptitudes_coincidentes=[]))]) is False


def test_telegram_envia_resumen(monkeypatch, oferta):
    monkeypatch.setenv("TELEGRAM_TOKEN", "TOKEN_FALSO")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123")
    enviado = {}

    def urlopen_falso(url, data, timeout):
        enviado["url"], enviado["datos"] = url, parse_qs(data.decode())
        return RespuestaFalsa(b'{"ok": true}')

    monkeypatch.setattr(notificador.urllib.request, "urlopen", urlopen_falso)
    assert notificador.a_telegram([(oferta, Puntuacion(puntuacion=80, motivos=["m"], aptitudes_coincidentes=[]))])
    assert enviado["url"].endswith("/botTOKEN_FALSO/sendMessage")
    assert enviado["datos"]["chat_id"] == ["123"] and "80/100" in enviado["datos"]["text"][0]


class ClienteFalso:
    """Imita anthropic.Anthropic().beta.messages.parse y guarda los argumentos."""

    def __init__(self, respuesta):
        self.kwargs = None
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))
        self._respuesta = respuesta

    def _parse(self, **kwargs):
        self.kwargs = kwargs
        return self._respuesta


def _puntuador_con(monkeypatch, respuesta):
    import anthropic

    from buscador_empleo.puntuador import PuntuadorClaude

    cliente = ClienteFalso(respuesta)
    monkeypatch.setattr(anthropic, "Anthropic", lambda: cliente)
    return PuntuadorClaude(modelo="modelo-prueba"), cliente


def test_puntuador_claude_pide_salida_estructurada(monkeypatch, oferta):
    esperado = Puntuacion(puntuacion=72, motivos=["encaja"], aptitudes_coincidentes=["python"])
    p, cliente = _puntuador_con(monkeypatch, SimpleNamespace(stop_reason="end_turn", parsed_output=esperado))
    perfil = Perfil(nombre="X", nivel="junior", aptitudes=("python",))
    assert p.puntuar(oferta, perfil) == esperado
    k = cliente.kwargs
    assert k["model"] == "modelo-prueba" and k["output_format"] is Puntuacion
    assert k["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in k["betas"]
    assert "<oferta>" in k["messages"][0]["content"]


def test_puntuador_claude_rechazo_da_cero(monkeypatch, oferta):
    p, _ = _puntuador_con(monkeypatch, SimpleNamespace(stop_reason="refusal", parsed_output=None))
    r = p.puntuar(oferta, Perfil(nombre="X", nivel="junior", aptitudes=()))
    assert r.puntuacion == 0 and r.motivos


def test_cli_con_ia_limita_a_30_ofertas(monkeypatch, capsys, oferta):
    class FuenteGrande:
        def __init__(self, *a, **k):
            pass

        def obtener(self):
            return [oferta] * 50

    vistas = []

    class PuntuadorContador:
        def puntuar(self, o, perfil):
            vistas.append(o)
            return Puntuacion(puntuacion=90, motivos=["ok"], aptitudes_coincidentes=[])

    monkeypatch.setattr(cli, "RemotiveFuente", FuenteGrande)
    monkeypatch.setattr(cli, "PuntuadorClaude", PuntuadorContador)
    monkeypatch.setattr(notificador, "a_telegram", lambda r: True)
    assert cli.main(["--real", "--ia", "--top", "2"]) == 0
    assert len(vistas) == 30, "control de gasto: máximo 30 llamadas a la IA"
    assert "Resumen enviado a Telegram" in capsys.readouterr().out


@pytest.mark.parametrize("args, n_ofertas, esperadas", [
    (["--real"], 50, 50),           # sin IA no hay límite de gasto: se evalúan todas
    (["--real", "--ia"], 31, 30),   # con IA, máximo exacto de 30
    (["--real", "--ia"], 30, 30),
])
def test_limite_de_gasto_solo_con_ia(monkeypatch, oferta, args, n_ofertas, esperadas):
    class Fuente:
        def __init__(self, *a, **k):
            pass

        def obtener(self):
            return [oferta] * n_ofertas

    vistas = []

    class Contador:
        def puntuar(self, o, perfil):
            vistas.append(o)
            return Puntuacion(puntuacion=10, motivos=["x"], aptitudes_coincidentes=[])

    monkeypatch.setattr(cli, "RemotiveFuente", Fuente)
    monkeypatch.setattr(cli, "PuntuadorClaude", Contador)
    monkeypatch.setattr(cli, "PuntuadorDemo", Contador)
    monkeypatch.setattr(notificador, "a_telegram", lambda r: False)
    cli.main(args)
    assert len(vistas) == esperadas

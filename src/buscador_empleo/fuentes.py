"""Fuentes de ofertas.

- RemotiveFuente: API pública de Remotive (https://remotive.com/api-documentation).
  Sus condiciones piden citar a Remotive, enlazar a la oferta original y no
  consultar más de 4 veces al día: por eso hay una caché en disco.
- DemoFuente: ofertas ficticias para probar sin red.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Protocol

from .modelos import Oferta

URL_REMOTIVE = "https://remotive.com/api/remote-jobs"
# 4 consultas al día como máximo -> caché de 6 horas.
CACHE_SEGUNDOS = 6 * 60 * 60


class Fuente(Protocol):
    def obtener(self) -> list[Oferta]: ...


def limpiar_html(texto: str) -> str:
    """Quita etiquetas HTML y espacios repetidos de una descripción."""
    sin_tags = re.sub(r"<[^>]+>", " ", texto or "")
    return re.sub(r"\s+", " ", html.unescape(sin_tags)).strip()


def _oferta_desde_remotive(j: dict) -> Oferta:
    return Oferta(
        id=f"remotive-{j['id']}",
        titulo=j.get("title", ""),
        empresa=j.get("company_name", ""),
        url=j.get("url", ""),
        etiquetas=tuple(t.lower() for t in j.get("tags", [])),
        ubicacion=j.get("candidate_required_location", ""),
        descripcion=limpiar_html(j.get("description", ""))[:3000],
        fuente="Remotive",
        tipo=j.get("job_type", ""),
        salario=j.get("salary", ""),
    )


class RemotiveFuente:
    def __init__(self, categoria: str = "software-dev", cache: Path = Path(".cache/remotive.json")):
        self.categoria = categoria
        self.cache = cache

    def _cache_valida(self) -> bool:
        return self.cache.exists() and time.time() - self.cache.stat().st_mtime < CACHE_SEGUNDOS

    def obtener(self) -> list[Oferta]:
        if self._cache_valida():
            datos = json.loads(self.cache.read_text(encoding="utf-8"))
        else:
            url = f"{URL_REMOTIVE}?category={self.categoria}"
            peticion = urllib.request.Request(url, headers={"User-Agent": "buscador-empleo-ia/0.1"})
            with urllib.request.urlopen(peticion, timeout=30) as resp:
                datos = json.load(resp)
            self.cache.parent.mkdir(parents=True, exist_ok=True)
            self.cache.write_text(json.dumps(datos), encoding="utf-8")
        return [_oferta_desde_remotive(j) for j in datos.get("jobs", [])]


class DemoFuente:
    """Lee ofertas ficticias de un JSON local (mismo formato que Remotive)."""

    def __init__(self, ruta: Path):
        self.ruta = ruta

    def obtener(self) -> list[Oferta]:
        datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        ofertas = [_oferta_desde_remotive(j) for j in datos["jobs"]]
        return [Oferta(**{**o.__dict__, "fuente": "Demo"}) for o in ofertas]

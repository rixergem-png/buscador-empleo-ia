"""Modelos de datos del buscador: la oferta, el perfil del candidato y la puntuación."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, Field


@dataclass(frozen=True)
class Oferta:
    """Una oferta de empleo normalizada, venga de la fuente que venga."""

    id: str
    titulo: str
    empresa: str
    url: str
    etiquetas: tuple[str, ...]
    ubicacion: str
    descripcion: str
    fuente: str
    tipo: str = ""
    salario: str = ""


@dataclass(frozen=True)
class Perfil:
    """Lo que busca el candidato. Se carga desde perfil.toml."""

    nombre: str
    nivel: str
    aptitudes: tuple[str, ...]
    aprendibles: tuple[str, ...] = ()
    dificiles: tuple[str, ...] = ()
    palabras_excluidas: tuple[str, ...] = ()
    zonas_validas: tuple[str, ...] = ()
    resumen: str = ""
    extra: dict = field(default_factory=dict)

    @classmethod
    def desde_toml(cls, ruta: Path) -> "Perfil":
        datos = tomllib.loads(ruta.read_text(encoding="utf-8"))
        p = datos["perfil"]
        return cls(
            nombre=p["nombre"],
            nivel=p["nivel"],
            aptitudes=tuple(a.lower() for a in p["aptitudes"]),
            aprendibles=tuple(a.lower() for a in p.get("aprendibles", [])),
            dificiles=tuple(a.lower() for a in p.get("dificiles", [])),
            palabras_excluidas=tuple(a.lower() for a in p.get("palabras_excluidas", [])),
            zonas_validas=tuple(z.lower() for z in p.get("zonas_validas", [])),
            resumen=p.get("resumen", ""),
        )


class Puntuacion(BaseModel):
    """Resultado de evaluar una oferta. También es el esquema que debe devolver el LLM."""

    puntuacion: int = Field(ge=0, le=100, description="Encaje de 0 (nada) a 100 (perfecto)")
    motivos: list[str] = Field(description="2-4 razones breves en español")
    aptitudes_coincidentes: list[str] = Field(description="Aptitudes del perfil que pide la oferta")

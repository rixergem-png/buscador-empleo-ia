"""Puntuadores: deciden cuánto encaja una oferta con el perfil.

- PuntuadorDemo: reglas simples, sin coste ni red. Es el modo por defecto.
- PuntuadorClaude: pide a Claude una puntuación con salida estructurada (JSON validado).

Los dos cumplen el mismo Protocol, así el resto del programa no sabe cuál usa.
"""

from __future__ import annotations

import os
import re
from typing import Protocol

from .modelos import Oferta, Perfil, Puntuacion

SENALES_JUNIOR = ("junior", "entry level", "entry-level", "trainee", "sin experiencia", "primer empleo", "junior-friendly")


class Puntuador(Protocol):
    def puntuar(self, oferta: Oferta, perfil: Perfil) -> Puntuacion: ...


def puntuar_por_reglas(oferta: Oferta, perfil: Perfil) -> Puntuacion:
    """Puntúa una oferta de 0 a 100 sin IA.

    Datos disponibles:
      - oferta.titulo, oferta.etiquetas (tupla en minúsculas), oferta.descripcion,
        oferta.ubicacion (p. ej. "Worldwide", "LATAM", "USA only")
      - perfil.aptitudes, perfil.palabras_excluidas, perfil.zonas_validas
        (todas en minúsculas), perfil.nivel ("junior")

    Criterio (decidido por Jared):
      - Lo que más pesa son las aptitudes que ya domina: 15 puntos cada una, esté en las
        etiquetas o en la descripción (máximo 70).
      - Tecnologías sencillas que podría aprender rápido (perfil.aprendibles): +5 cada una.
      - Tecnologías claramente difíciles para su nivel (perfil.dificiles): −5 cada una.
      - Señales de puesto junior / primer empleo suman 20.
      - Senior/lead NO se descarta: resta 20, así una oferta con mucho encaje puede seguir saliendo.
      - La ubicación pesa poco: solo resta 25 si exige residir en una zona desde la que no se puede aplicar.
    """
    texto = f"{oferta.titulo} {oferta.descripcion} {' '.join(oferta.etiquetas)}".lower()

    def presentes(lista: tuple[str, ...]) -> list[str]:
        return [a for a in lista if a in oferta.etiquetas or re.search(rf"(?<!\w){re.escape(a)}(?!\w)", texto)]

    domina, aprendibles, dificiles = presentes(perfil.aptitudes), presentes(perfil.aprendibles), presentes(perfil.dificiles)
    puntos = min(15 * len(domina), 70) + 5 * len(aprendibles) - 5 * len(dificiles)
    motivos = [f"Coinciden {len(domina)} de tus aptitudes"] if domina else ["No pide ninguna de tus aptitudes"]
    if aprendibles:
        motivos.append(f"Podrías aprender rápido: {', '.join(aprendibles)}")
    if dificiles:
        motivos.append(f"Pide algo difícil para tu nivel: {', '.join(dificiles)}")

    if any(s in texto for s in SENALES_JUNIOR):
        puntos += 20
        motivos.append("Abierta a perfiles junior o primer empleo")
    if any(p in oferta.titulo.lower() for p in perfil.palabras_excluidas):
        puntos -= 20
        motivos.append("Pide perfil senior: aplica solo si te ves capaz")
    ubicacion = oferta.ubicacion.lower()
    if ubicacion and perfil.zonas_validas and not any(z in ubicacion for z in perfil.zonas_validas):
        puntos -= 25
        motivos.append(f"Exige residir en: {oferta.ubicacion}")

    return Puntuacion(puntuacion=max(0, min(puntos, 100)), motivos=motivos, aptitudes_coincidentes=domina)


class PuntuadorDemo:
    def puntuar(self, oferta: Oferta, perfil: Perfil) -> Puntuacion:
        return puntuar_por_reglas(oferta, perfil)


INSTRUCCIONES = """Eres un reclutador técnico. Evalúa si una oferta de empleo encaja con un candidato.
Ten en cuenta: nivel de experiencia pedido frente al del candidato, aptitudes técnicas,
y si la ubicación exigida permite trabajar en remoto desde Colombia.
Una oferta senior no se descarta: si las aptitudes del candidato encajan de verdad, puede puntuar medio.
Una oferta que exige residir en otro país debe puntuar bajo aunque coincidan las tecnologías.
Responde en español."""


class PuntuadorClaude:
    """Usa la API de Claude. Necesita ANTHROPIC_API_KEY (o un perfil de `ant auth login`)."""

    def __init__(self, modelo: str | None = None):
        import anthropic  # importación diferida: el modo demo no necesita el SDK configurado

        self.cliente = anthropic.Anthropic()
        self.modelo = modelo or os.getenv("MODELO_CLAUDE", "claude-opus-5-5")

    def puntuar(self, oferta: Oferta, perfil: Perfil) -> Puntuacion:
        candidato = (
            f"Nivel: {perfil.nivel}\nAptitudes: {', '.join(perfil.aptitudes)}\n"
            f"Zonas válidas: {', '.join(perfil.zonas_validas)}\nResumen: {perfil.resumen}"
        )
        anuncio = (
            f"Título: {oferta.titulo}\nEmpresa: {oferta.empresa}\nUbicación exigida: {oferta.ubicacion}\n"
            f"Etiquetas: {', '.join(oferta.etiquetas)}\nDescripción: {oferta.descripcion}"
        )
        respuesta = self.cliente.beta.messages.parse(
            model=self.modelo,
            max_tokens=2048,
            system=INSTRUCCIONES,
            messages=[{"role": "user", "content": f"<candidato>\n{candidato}\n</candidato>\n\n<oferta>\n{anuncio}\n</oferta>"}],
            output_format=Puntuacion,
            output_config={"effort": "low"},  # clasificar no necesita razonamiento profundo
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # si el modelo rechaza, la API reintenta con otro modelo
        )
        if respuesta.stop_reason == "refusal" or respuesta.parsed_output is None:
            return Puntuacion(puntuacion=0, motivos=["El modelo no evaluó esta oferta"], aptitudes_coincidentes=[])
        return respuesta.parsed_output

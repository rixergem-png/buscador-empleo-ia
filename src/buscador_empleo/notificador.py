"""Salida de resultados: consola siempre; Telegram si hay token configurado."""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

from .modelos import Oferta, Puntuacion


def formatear(oferta: Oferta, p: Puntuacion) -> str:
    motivos = "\n".join(f"  • {m}" for m in p.motivos)
    return (
        f"[{p.puntuacion:>3}/100] {oferta.titulo} — {oferta.empresa}\n"
        f"  Ubicación: {oferta.ubicacion or 'sin indicar'}\n{motivos}\n"
        f"  Ver en {oferta.fuente}: {oferta.url}"
    )


def a_consola(resultados: list[tuple[Oferta, Puntuacion]]) -> None:
    if not resultados:
        print("No hay ofertas que superen el mínimo.")
        return
    for oferta, p in resultados:
        print(formatear(oferta, p), end="\n\n")


def a_telegram(resultados: list[tuple[Oferta, Puntuacion]]) -> bool:
    """Envía el resumen a Telegram. Devuelve False si no hay credenciales."""
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat) or not resultados:
        return False
    texto = "\n\n".join(formatear(o, p) for o, p in resultados)[:4000]  # límite de Telegram: 4096
    datos = urllib.parse.urlencode({"chat_id": chat, "text": texto, "disable_web_page_preview": "true"}).encode()
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=datos, timeout=30) as r:
        return json.load(r).get("ok", False)

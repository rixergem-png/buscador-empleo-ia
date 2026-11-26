"""Punto de entrada: python -m buscador_empleo [--real] [--ia] [--minimo 60] [--top 10]"""

from __future__ import annotations

import argparse
from pathlib import Path

from . import notificador
from .fuentes import DemoFuente, RemotiveFuente
from .modelos import Perfil
from .puntuador import PuntuadorClaude, PuntuadorDemo

RAIZ = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Busca empleos remotos y los ordena según tu perfil.")
    ap.add_argument("--real", action="store_true", help="usar la API de Remotive (por defecto: ofertas demo)")
    ap.add_argument("--ia", action="store_true", help="puntuar con Claude (por defecto: reglas, sin coste)")
    ap.add_argument("--perfil", type=Path, default=RAIZ / "perfil.toml")
    ap.add_argument("--minimo", type=int, default=50, help="puntuación mínima para mostrar")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args(argv)

    perfil = Perfil.desde_toml(args.perfil)
    fuente = RemotiveFuente(cache=RAIZ / ".cache/remotive.json") if args.real else DemoFuente(RAIZ / "datos/ofertas_demo.json")
    puntuador = PuntuadorClaude() if args.ia else PuntuadorDemo()

    ofertas = fuente.obtener()
    if args.ia and len(ofertas) > 30:
        # Control de gasto: con IA solo se evalúan las 30 primeras.
        ofertas = ofertas[:30]

    puntuadas = [(o, puntuador.puntuar(o, perfil)) for o in ofertas]
    mejores = sorted((r for r in puntuadas if r[1].puntuacion >= args.minimo), key=lambda r: -r[1].puntuacion)[: args.top]

    print(f"{len(ofertas)} ofertas revisadas · {len(mejores)} con puntuación ≥ {args.minimo}\n")
    notificador.a_consola(mejores)
    if notificador.a_telegram(mejores):
        print("Resumen enviado a Telegram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

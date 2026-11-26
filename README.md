# Buscador de empleo con IA

![tests](https://github.com/rixergem-png/buscador-empleo-ia/actions/workflows/ci.yml/badge.svg) ![coverage](https://img.shields.io/badge/coverage-99%25-brightgreen) ![mutation](https://img.shields.io/badge/mutation_score-80%25-yellowgreen)

> **EN:** A CLI that fetches remote job offers and ranks them against your profile — with transparent rules (free, offline) or with Claude (structured JSON output). Sends the best matches to Telegram.

Busco mi primer empleo remoto y revisar ofertas a mano lleva horas. Este programa lo hace por mí: descarga ofertas remotas, las **puntúa de 0 a 100 según mi perfil** y me muestra solo las que merecen la pena, con los motivos.

```
$ python -m buscador_empleo --minimo 50
8 ofertas revisadas · 3 con puntuación ≥ 50

[ 80/100] Junior Automation Engineer (n8n + Python) — FlowForge Labs
  Ubicación: LATAM
  • Coinciden 4 de tus aptitudes
  • Abierta a perfiles junior o primer empleo
```

## Cómo funciona

```mermaid
flowchart LR
    A[Fuente<br/>Remotive API o demo] --> B[Ofertas normalizadas]
    P[perfil.toml] --> C
    B --> C{Puntuador}
    C -->|por defecto| D[Reglas<br/>sin coste]
    C -->|--ia| E[Claude<br/>salida JSON validada]
    D --> F[Ranking]
    E --> F
    F --> G[Consola]
    F --> H[Telegram<br/>opcional]
```

- **Dos puntuadores intercambiables** con la misma interfaz (`Protocol`): reglas transparentes o Claude. El resto del programa no sabe cuál se usa.
- **Salida estructurada con Claude:** `messages.parse(output_format=Puntuacion)` garantiza un JSON válido (puntuación 0-100, motivos, aptitudes que coinciden), validado con Pydantic.
- **Gasto controlado:** modo demo sin red ni API por defecto; con `--ia` se evalúan como máximo 30 ofertas, con esfuerzo `low`.
- **Uso responsable de la API de Remotive:** caché de 6 horas (su límite es de 4 consultas al día) y cada resultado enlaza a la oferta original en Remotive.

### Criterio de puntuación por reglas

| Señal | Puntos |
|---|---|
| Aptitud que ya domino (en etiquetas o descripción) | +15 c/u (máx. 70) |
| Tecnología sencilla que puedo aprender rápido (`aprendibles`) | +5 c/u |
| Tecnología claramente difícil para mi nivel (`dificiles`) | −5 c/u |
| Oferta junior / primer empleo | +20 |
| Título senior / lead | −20 (no se descarta: si el encaje es alto, puede seguir apareciendo) |
| Exige residir en una zona no válida | −25 |

## Calidad medida

| Medida | Valor | Cómo reproducirlo |
|---|---|---|
| Tests | 45, sin red ni API (dobles de prueba para Remotive, Telegram y Claude) | `pytest -q` |
| Cobertura | 99 %, el CI falla por debajo del 90 % | `pytest --cov` |
| Mutation testing | 458/573 mutantes detectados (80 %) | `mutmut run && mutmut results` |

**Qué encontró el mutation testing.** Con los primeros tests (que comprobaban umbrales como "senior < 30") sobrevivía el 42 % de los mutantes, entre ellos algunos graves: **invertir una regla** (sumar 20 por senior en vez de restarlos, o penalizar las zonas *válidas*) no rompía ningún test. Los tests de `tests/test_reglas_exactas.py` fijan ahora cada fila de la tabla de criterios con su valor exacto, y también salieron tres bordes que nadie probaba (`--minimo` inclusivo, el tope exacto de 30 llamadas a la IA y que ese tope solo aplique con `--ia`).

**Lo que sigue sin detectarse (115):** revisados por muestreo, son textos de ayuda de la CLI, el texto del prompt, el *User-Agent* y los *timeouts* de red: cambios que no alteran un comportamiento comprobable sin red.

## Uso

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python -m buscador_empleo                 # demo: ofertas ficticias + reglas
python -m buscador_empleo --real          # ofertas reales de Remotive
python -m buscador_empleo --real --ia     # puntúa con Claude (necesita ANTHROPIC_API_KEY)
pytest -q                                 # tests
```

Edita `perfil.toml` con tus aptitudes y zonas. Para Telegram, copia `.env.example` a `.env` y define `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID`.

## Estructura

```
src/buscador_empleo/
  modelos.py      Oferta, Perfil, Puntuacion (Pydantic)
  fuentes.py      Remotive (con caché) y demo
  puntuador.py    reglas y Claude, misma interfaz
  notificador.py  consola y Telegram
  cli.py          argumentos y orquestación
tests/            pytest (45 tests), cobertura ≥ 90 % y CI en GitHub Actions
```

## Próximos pasos

- Más fuentes de ofertas (otras APIs públicas de empleo remoto).
- Ejecución diaria automática (cron o GitHub Actions programado).
- Guardar las ofertas ya vistas para no repetirlas.

## Créditos

Ofertas reales vía la [API pública de Remotive](https://remotive.com/api-documentation). Las ofertas de `datos/ofertas_demo.json` son ficticias.

---

Hecho por **Jared Meneses** · [LinkedIn](https://www.linkedin.com/in/jared-meneses-91864444b/)

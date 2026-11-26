from buscador_empleo import cli


def test_cli_demo_muestra_resumen(capsys):
    assert cli.main(["--minimo", "0", "--top", "3"]) == 0
    salida = capsys.readouterr().out
    assert "8 ofertas revisadas" in salida


def test_cli_minimo_por_defecto_filtra_y_ordena(capsys):
    assert cli.main([]) == 0
    salida = capsys.readouterr().out
    assert "8 ofertas revisadas · 3 con puntuación ≥ 50" in salida
    puntos = [int(l[1:4]) for l in salida.splitlines() if l.startswith("[")]
    assert puntos == sorted(puntos, reverse=True) and len(puntos) == 3


def test_cli_top_limita_resultados(capsys):
    cli.main(["--minimo", "0", "--top", "2"])
    assert sum(l.startswith("[") for l in capsys.readouterr().out.splitlines()) == 2


def test_cli_minimo_es_inclusivo(capsys):
    # En la demo la 3.ª mejor oferta tiene exactamente 75 puntos.
    cli.main(["--minimo", "75"])
    assert "3 con puntuación ≥ 75" in capsys.readouterr().out

from buscador_empleo import cli


def test_cli_demo_muestra_resumen(capsys):
    assert cli.main(["--minimo", "0", "--top", "3"]) == 0
    salida = capsys.readouterr().out
    assert "8 ofertas revisadas" in salida

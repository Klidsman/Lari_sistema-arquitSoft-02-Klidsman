"""Los logs de producción salen como una línea JSON por evento (Tarea 10)."""

import json
import logging

from config.logging_json import FormatoJson


def test_registro_se_serializa_como_json_de_una_linea():
    registro = logging.LogRecord(
        name="acceso.tasks",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Fallo al enviar a %s",
        args=("ana@lari.local",),
        exc_info=None,
    )

    salida = FormatoJson().format(registro)

    assert "\n" not in salida
    datos = json.loads(salida)
    assert datos["nivel"] == "ERROR"
    assert datos["logger"] == "acceso.tasks"
    assert datos["mensaje"] == "Fallo al enviar a ana@lari.local"
    assert datos["fecha"].endswith("+00:00")


def test_excepcion_se_incluye_en_el_json():
    try:
        raise ValueError("smtp caído")
    except ValueError:
        import sys

        registro = logging.LogRecord(
            name="acceso.tasks",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="Fallo",
            args=(),
            exc_info=sys.exc_info(),
        )

    datos = json.loads(FormatoJson().format(registro))

    assert "ValueError: smtp caído" in datos["excepcion"]

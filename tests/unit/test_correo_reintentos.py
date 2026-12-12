"""Espera exponencial con tope para los reintentos de correo (Tarea 4)."""

from acceso.tasks import ESPERA_MAXIMA_REINTENTO, calcular_espera_reintento


def test_espera_crece_de_forma_exponencial_con_jitter_acotado():
    for reintento in range(3):
        espera = calcular_espera_reintento(reintento)
        base = 60 * 2**reintento
        assert base <= espera <= base + 15


def test_espera_nunca_supera_el_tope():
    for reintento in range(10, 20):
        assert calcular_espera_reintento(reintento) <= ESPERA_MAXIMA_REINTENTO + 15

"""Comando de verificación de correo (Tarea 1 de arquitectura-recomendaciones.md)."""

from io import StringIO

import pytest
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError


@pytest.mark.django_db
def test_envia_correo_de_prueba_al_destinatario(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    salida = StringIO()

    mail.outbox.clear()
    call_command("enviar_correo_prueba", "--destinatario", "ops@lari.local", stdout=salida)

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ops@lari.local"]
    assert mail.outbox[0].subject == "Prueba de correo de Lari"
    assert "entregado" in salida.getvalue()


@pytest.mark.django_db
def test_destinatario_invalido_se_rechaza(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    mail.outbox.clear()

    with pytest.raises(CommandError):
        call_command("enviar_correo_prueba", "--destinatario", "sin-arroba")

    assert mail.outbox == []

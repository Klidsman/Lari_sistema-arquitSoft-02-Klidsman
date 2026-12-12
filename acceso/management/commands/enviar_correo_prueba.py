"""Envía un correo de verificación para comprobar la configuración de correo."""

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Envía un correo de prueba usando la configuración EMAIL_* actual."

    def add_arguments(self, parser):
        parser.add_argument(
            "--destinatario",
            required=True,
            help="Correo que recibirá la prueba.",
        )

    def handle(self, *args, **options):
        destinatario = options["destinatario"].strip()
        if not destinatario or "@" not in destinatario:
            raise CommandError("El destinatario debe ser un correo válido.")

        enviados = send_mail(
            subject="Prueba de correo de Lari",
            message=(
                "Si recibes este correo, la configuración de correo de Lari "
                "funciona correctamente."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[destinatario],
            fail_silently=False,
        )

        backend = settings.EMAIL_BACKEND.rsplit(".", 1)[-1]
        if enviados != 1:
            raise CommandError("El backend de correo no confirmó el envío.")

        self.stdout.write(
            self.style.SUCCESS(
                f"Correo de prueba entregado al backend {backend} "
                f"para {destinatario}."
            )
        )

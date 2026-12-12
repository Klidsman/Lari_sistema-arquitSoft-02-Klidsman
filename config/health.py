"""Endpoint de salud para monitores externos y balanceadores."""

import redis
from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET


def comprobar_base_datos() -> bool:
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except Exception:
        return False


def comprobar_redis() -> bool:
    try:
        cliente = redis.Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        return bool(cliente.ping())
    except Exception:
        return False


@require_GET
def healthz(request):
    componentes = {
        "base_datos": comprobar_base_datos(),
        "redis": comprobar_redis(),
    }
    ok = all(componentes.values())
    return JsonResponse(
        {"estado": "ok" if ok else "error", "componentes": componentes},
        status=200 if ok else 503,
    )

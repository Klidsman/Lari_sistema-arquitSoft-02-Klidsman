"""Configuración de Gunicorn para producción.

Gunicorn no publica puerto: solo lo alcanza Caddy por la red interna de Compose.
Las conexiones SSE de la bandeja del almacén ocupan un hilo cada una, por eso se usa
gthread. Con 2 procesos y 50 hilos caben hasta 100 conexiones simultáneas; para 30
usuarios sobra margen.
"""

import os

bind = os.getenv("GUNICORN_BIND", "0.0.0.0:8000")
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "50"))
timeout = 60
graceful_timeout = 30
accesslog = "-"
errorlog = "-"
capture_output = True

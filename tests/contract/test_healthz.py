"""Contrato de /healthz/: 200 cuando todo responde, 503 si falla un componente."""

import pytest

import config.health as health


@pytest.mark.django_db
def test_healthz_responde_200_con_todo_disponible(client, monkeypatch):
    monkeypatch.setattr(health, "comprobar_redis", lambda: True)

    respuesta = client.get("/healthz/")

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "estado": "ok",
        "componentes": {"base_datos": True, "redis": True},
    }


@pytest.mark.django_db
def test_healthz_responde_503_si_redis_no_responde(client, monkeypatch):
    monkeypatch.setattr(health, "comprobar_redis", lambda: False)

    respuesta = client.get("/healthz/")

    assert respuesta.status_code == 503
    assert respuesta.json()["componentes"]["redis"] is False


@pytest.mark.django_db
def test_healthz_responde_503_si_la_base_no_responde(client, monkeypatch):
    monkeypatch.setattr(health, "comprobar_base_datos", lambda: False)
    monkeypatch.setattr(health, "comprobar_redis", lambda: True)

    respuesta = client.get("/healthz/")

    assert respuesta.status_code == 503
    assert respuesta.json()["componentes"]["base_datos"] is False


@pytest.mark.django_db
def test_healthz_solo_acepta_get(client):
    assert client.post("/healthz/").status_code == 405

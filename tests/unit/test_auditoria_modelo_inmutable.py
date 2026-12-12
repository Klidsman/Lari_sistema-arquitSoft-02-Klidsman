"""La guarda del modelo impide modificar o borrar auditoría desde la aplicación."""

import pytest

from auditoria.models import AuditoriaInmutable, RegistroCambio


@pytest.fixture
def registro(tenant, usuario_admin):
    return RegistroCambio.objects.create(
        tenant=tenant,
        entidad="Tenant",
        entidad_id=tenant.pk,
        campo="nombre",
        valor_anterior="Antes",
        valor_nuevo="Después",
        usuario=usuario_admin,
    )


@pytest.mark.django_db
def test_save_sobre_registro_existente_falla(registro):
    registro.valor_nuevo = "otro"

    with pytest.raises(AuditoriaInmutable):
        registro.save()


@pytest.mark.django_db
def test_delete_falla_sin_tocar_la_base(registro):
    with pytest.raises(AuditoriaInmutable):
        registro.delete()

    assert RegistroCambio.objects.filter(pk=registro.pk).exists()

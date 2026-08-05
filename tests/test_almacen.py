"""Los dos backends tienen que comportarse igual desde el punto de vista de la app."""

from datetime import date

import pytest

from cheques import db
from cheques.almacen import Almacen, AlmacenFirestore, AlmacenSQLite, crear_almacen
from tests.firestore_falso import ClienteFalso

CHEQUE = {
    "numero": "00012345",
    "banco": "Banco Nación",
    "librador": "Cliente SA",
    "importe": 1_500_000,
    "estado": "descontado",
    "fecha_descuento": date(2026, 1, 10),
    "fecha_vencimiento": date(2026, 4, 10),
    "financiera": "Financiera Sur",
    "tna": 68,
}


@pytest.fixture(params=["sqlite", "firestore"])
def almacen(request, tmp_path):
    if request.param == "sqlite":
        creado = AlmacenSQLite(tmp_path / "cartera.db")
    else:
        creado = AlmacenFirestore(ClienteFalso(), prefijo="test")
    creado.inicializar()
    return creado


# --- Comportamiento común a los dos backends ---------------------------------


def test_guardar_y_listar(almacen):
    id_cheque = almacen.guardar_cheque(CHEQUE)
    assert isinstance(id_cheque, str) and id_cheque

    cheques = almacen.listar_cheques()
    assert len(cheques) == 1
    guardado = cheques[0]
    assert guardado["id"] == id_cheque
    assert guardado["numero"] == "00012345"
    assert guardado["importe"] == 1_500_000
    assert guardado["fecha_vencimiento"] == "2026-04-10"


def test_los_campos_no_informados_toman_el_default(almacen):
    almacen.guardar_cheque(CHEQUE)
    guardado = almacen.listar_cheques()[0]
    assert guardado["impuesto_cheque_pct"] == 2.5
    assert guardado["base_dias"] == 365
    assert guardado["metodo"] == "directo"
    assert guardado["dias_gracia"] == 0
    assert guardado["observaciones"] == ""


def test_actualizar(almacen):
    id_cheque = almacen.guardar_cheque(CHEQUE)
    almacen.actualizar_cheque(id_cheque, {"estado": "cobrado", "fecha_cobro": date(2026, 4, 10)})
    guardado = almacen.listar_cheques()[0]
    assert guardado["estado"] == "cobrado"
    assert guardado["fecha_cobro"] == "2026-04-10"


def test_actualizar_ignora_campos_desconocidos(almacen):
    id_cheque = almacen.guardar_cheque(CHEQUE)
    almacen.actualizar_cheque(id_cheque, {"columna_inventada": 1})
    assert almacen.listar_cheques()[0]["numero"] == "00012345"


def test_borrar(almacen):
    id_cheque = almacen.guardar_cheque(CHEQUE)
    almacen.borrar_cheque(id_cheque)
    assert almacen.listar_cheques() == []


def test_deteccion_de_duplicados(almacen):
    almacen.guardar_cheque(CHEQUE)
    assert almacen.existe_numero("00012345", "Banco Nación") is True
    assert almacen.existe_numero("00012345", "Banco Macro") is False
    assert almacen.existe_numero("99999999", "Banco Nación") is False


def test_config_se_guarda_y_se_pisa(almacen):
    almacen.guardar_config({"tna": 70, "financiera": "Sur"})
    almacen.guardar_config({"tna": 85})
    config = almacen.leer_config()
    assert config["tna"] == "85"
    assert config["financiera"] == "Sur"


def test_config_vacia_no_rompe(almacen):
    assert almacen.leer_config() == {}


def test_orden_por_vencimiento(almacen):
    for numero, venc in [("b", date(2026, 5, 1)), ("a", date(2026, 2, 1))]:
        almacen.guardar_cheque({**CHEQUE, "numero": numero, "fecha_vencimiento": venc})
    assert [c["numero"] for c in almacen.listar_cheques()] == ["a", "b"]


def test_cumple_la_interfaz(almacen):
    assert isinstance(almacen, Almacen)


def test_tiene_descripcion(almacen):
    assert almacen.descripcion


# --- Selección del backend ----------------------------------------------------


def test_sin_secrets_usa_sqlite(tmp_path):
    assert isinstance(crear_almacen(None, tmp_path / "x.db"), AlmacenSQLite)


def test_secrets_sin_seccion_firestore_usa_sqlite(tmp_path):
    assert isinstance(crear_almacen({"auth": {}}, tmp_path / "x.db"), AlmacenSQLite)


def test_secrets_que_explotan_al_leerse_caen_a_sqlite(tmp_path):
    class SecretsRotos:
        def __contains__(self, clave):
            raise FileNotFoundError("no hay secrets.toml")

    assert isinstance(crear_almacen(SecretsRotos(), tmp_path / "x.db"), AlmacenSQLite)


def test_sqlite_respeta_la_ruta_por_defecto(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "RUTA_DB", tmp_path / "porDefecto.db")
    assert AlmacenSQLite().ruta == tmp_path / "porDefecto.db"


def test_credenciales_de_firestore_rotas_fallan_ruidosamente(tmp_path):
    """Nunca caer en silencio a SQLite: en la nube eso sería perder datos sin avisar."""
    secrets = {"firestore": {"type": "service_account", "project_id": "x", "private_key": "roto"}}
    with pytest.raises(Exception):
        crear_almacen(secrets, tmp_path / "x.db")


# --- Detalles propios de Firestore -------------------------------------------


def test_firestore_lee_documentos_incompletos_con_defaults():
    cliente = ClienteFalso()
    cliente.collection("test_cheques").document("suelto").set(
        {"numero": "777", "importe": 500_000, "fecha_vencimiento": "2026-09-01"}
    )
    almacen = AlmacenFirestore(cliente, prefijo="test")

    guardado = almacen.listar_cheques()[0]
    assert guardado["banco"] == ""
    assert guardado["base_dias"] == 365
    assert guardado["impuesto_cheque_pct"] == 2.5
    assert isinstance(guardado["importe"], float)


def test_firestore_usa_el_prefijo_de_coleccion():
    cliente = ClienteFalso()
    AlmacenFirestore(cliente, prefijo="acme").guardar_cheque(CHEQUE)
    assert cliente.collection("acme_cheques").documentos
    assert not cliente.collection("cheques_app_cheques").documentos

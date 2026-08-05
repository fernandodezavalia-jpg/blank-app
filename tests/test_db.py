from datetime import date

import pytest

from cheques import db


@pytest.fixture()
def ruta(tmp_path):
    destino = tmp_path / "prueba.db"
    db.inicializar(destino)
    return destino


def test_guardar_y_listar(ruta):
    id_cheque = db.guardar_cheque(
        {
            "numero": "12345678",
            "banco": "Banco Nación",
            "importe": 1_000_000,
            "fecha_descuento": date(2026, 1, 10),
            "fecha_vencimiento": date(2026, 4, 10),
            "financiera": "Financiera Sur",
            "tna": 65,
        },
        ruta,
    )
    assert id_cheque > 0

    cheques = db.listar_cheques(ruta)
    assert len(cheques) == 1
    assert cheques[0]["numero"] == "12345678"
    assert cheques[0]["fecha_vencimiento"] == "2026-04-10"
    # Los valores no informados toman el default del esquema.
    assert cheques[0]["impuesto_cheque_pct"] == 2.5
    assert cheques[0]["base_dias"] == 365


def test_actualizar_estado(ruta):
    id_cheque = db.guardar_cheque(
        {
            "numero": "1", "banco": "BBVA", "importe": 500_000,
            "fecha_vencimiento": date(2026, 4, 10),
        },
        ruta,
    )
    db.actualizar_cheque(id_cheque, {"estado": "cobrado", "fecha_cobro": date(2026, 4, 10)}, ruta)
    cheque = db.listar_cheques(ruta)[0]
    assert cheque["estado"] == "cobrado"
    assert cheque["fecha_cobro"] == "2026-04-10"


def test_actualizar_sin_campos_validos_no_hace_nada(ruta):
    id_cheque = db.guardar_cheque(
        {"numero": "1", "banco": "BBVA", "importe": 1, "fecha_vencimiento": date(2026, 4, 10)},
        ruta,
    )
    db.actualizar_cheque(id_cheque, {"columna_inexistente": 1}, ruta)
    assert db.listar_cheques(ruta)[0]["numero"] == "1"


def test_borrar(ruta):
    id_cheque = db.guardar_cheque(
        {"numero": "9", "banco": "Macro", "importe": 1, "fecha_vencimiento": date(2026, 4, 10)},
        ruta,
    )
    db.borrar_cheque(id_cheque, ruta)
    assert db.listar_cheques(ruta) == []


def test_deteccion_de_duplicados(ruta):
    db.guardar_cheque(
        {"numero": "555", "banco": "Galicia", "importe": 1, "fecha_vencimiento": date(2026, 4, 10)},
        ruta,
    )
    assert db.existe_numero("555", "Galicia", ruta) is True
    assert db.existe_numero("555", "Macro", ruta) is False


def test_config_se_guarda_y_se_pisa(ruta):
    db.guardar_config({"tna": 70, "financiera": "Sur"}, ruta)
    db.guardar_config({"tna": 85}, ruta)
    config = db.leer_config(ruta)
    assert config["tna"] == "85"
    assert config["financiera"] == "Sur"


def test_orden_por_vencimiento(ruta):
    for numero, venc in [("b", date(2026, 5, 1)), ("a", date(2026, 2, 1))]:
        db.guardar_cheque(
            {"numero": numero, "banco": "X", "importe": 1, "fecha_vencimiento": venc}, ruta
        )
    assert [c["numero"] for c in db.listar_cheques(ruta)] == ["a", "b"]

"""Smoke test de la app: que renderice sin excepciones, vacía y con datos."""

from datetime import date, timedelta
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from cheques import db

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture()
def base(tmp_path, monkeypatch):
    destino = tmp_path / "app.db"
    monkeypatch.setenv("CHEQUES_DB", str(destino))
    monkeypatch.setattr(db, "RUTA_DB", destino)
    db.inicializar(destino)
    # El almacén vive en `st.cache_resource`, que sobrevive entre tests: hay que
    # limpiarlo o el segundo test escribiría en la base del primero.
    st.cache_resource.clear()
    st.cache_data.clear()
    return destino


@pytest.fixture()
def app(base):
    return AppTest.from_file(str(RAIZ / "streamlit_app.py"), default_timeout=30)


def test_app_arranca_sin_datos(app):
    app.run()
    assert not app.exception
    assert any("Todavía no cargaste cheques" in i.value for i in app.info)


def test_app_renderiza_con_cheques_cargados(app, base):
    hoy = date.today()
    for i, (dias, importe) in enumerate([(15, 1_000_000), (45, 2_500_000), (-5, 800_000)]):
        db.guardar_cheque(
            {
                "numero": f"1000{i}",
                "banco": "Banco Nación",
                "librador": "Cliente SA",
                "importe": importe,
                "estado": "descontado",
                "fecha_entrega": hoy - timedelta(days=10),
                "fecha_descuento": hoy - timedelta(days=10),
                "fecha_vencimiento": hoy + timedelta(days=dias),
                "financiera": "Financiera Sur",
                "lote": "OP-1",
                "tna": 65,
            },
            base,
        )
    app.run()
    assert not app.exception
    assert any("Descuento de cheques" in t.value for t in app.title)
    # Los tres cheques cargados llegan a las métricas de la agenda.
    assert app.metric[0].value == "3"
    # Y el cheque vencido dispara la alerta.
    assert any("vencidos sin marcar" in e.value for e in app.error)


def test_sin_login_configurado_no_pide_iniciar_sesion(app):
    app.run()
    assert not app.exception
    assert not any("Entrar con Google" in b.label for b in app.button)

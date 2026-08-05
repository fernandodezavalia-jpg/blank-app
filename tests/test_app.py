"""Smoke test de la app: que renderice sin excepciones, vacía y con datos."""

from datetime import date, timedelta

import pytest
from streamlit.testing.v1 import AppTest

from cheques import db

RAIZ = __import__("pathlib").Path(__file__).resolve().parent.parent


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("CHEQUES_DB", str(tmp_path / "app.db"))
    monkeypatch.setattr(db, "RUTA_DB", tmp_path / "app.db")
    db.inicializar(tmp_path / "app.db")
    return AppTest.from_file(str(RAIZ / "streamlit_app.py"), default_timeout=30)


def test_app_arranca_sin_datos(app):
    app.run()
    assert not app.exception


def test_app_renderiza_con_cheques_cargados(app, tmp_path):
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
            tmp_path / "app.db",
        )
    app.run()
    assert not app.exception
    assert any("Descuento de cheques" in t.value for t in app.title)

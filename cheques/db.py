"""Persistencia en SQLite de la cartera de cheques y de la configuración."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

RUTA_DB = Path(os.environ.get("CHEQUES_DB", Path(__file__).resolve().parent.parent / "datos" / "cheques.db"))

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cheques (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    numero                TEXT    NOT NULL,
    banco                 TEXT    NOT NULL DEFAULT '',
    librador              TEXT    NOT NULL DEFAULT '',
    cuit_librador         TEXT    NOT NULL DEFAULT '',
    importe               REAL    NOT NULL,
    tipo                  TEXT    NOT NULL DEFAULT 'diferido',
    estado                TEXT    NOT NULL DEFAULT 'descontado',
    fecha_emision         TEXT,
    fecha_entrega         TEXT,
    fecha_descuento       TEXT,
    fecha_vencimiento     TEXT    NOT NULL,
    fecha_cobro           TEXT,
    financiera            TEXT    NOT NULL DEFAULT '',
    lote                  TEXT    NOT NULL DEFAULT '',
    tna                   REAL    NOT NULL DEFAULT 0,
    metodo                TEXT    NOT NULL DEFAULT 'directo',
    base_dias             INTEGER NOT NULL DEFAULT 365,
    iva_interes_pct       REAL    NOT NULL DEFAULT 21,
    comision_pct          REAL    NOT NULL DEFAULT 0,
    iva_comision_pct      REAL    NOT NULL DEFAULT 21,
    gastos_fijos          REAL    NOT NULL DEFAULT 0,
    sellos_pct            REAL    NOT NULL DEFAULT 0,
    impuesto_cheque_pct   REAL    NOT NULL DEFAULT 2.5,
    base_impuesto_cheque  TEXT    NOT NULL DEFAULT 'nominal',
    dias_gracia           INTEGER NOT NULL DEFAULT 0,
    observaciones         TEXT    NOT NULL DEFAULT '',
    creado_en             TEXT    NOT NULL,
    actualizado_en        TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cheques_vencimiento ON cheques (fecha_vencimiento);
CREATE INDEX IF NOT EXISTS idx_cheques_estado      ON cheques (estado);

CREATE TABLE IF NOT EXISTS config (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
"""

CAMPOS = (
    "numero", "banco", "librador", "cuit_librador", "importe", "tipo", "estado",
    "fecha_emision", "fecha_entrega", "fecha_descuento", "fecha_vencimiento", "fecha_cobro",
    "financiera", "lote", "tna", "metodo", "base_dias", "iva_interes_pct", "comision_pct",
    "iva_comision_pct", "gastos_fijos", "sellos_pct", "impuesto_cheque_pct",
    "base_impuesto_cheque", "dias_gracia", "observaciones",
)


@contextmanager
def conectar(ruta: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    destino = Path(ruta) if ruta else RUTA_DB
    destino.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(destino)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def inicializar(ruta: Path | str | None = None) -> None:
    with conectar(ruta) as conn:
        conn.executescript(ESQUEMA)


def _serializar(valor: Any) -> Any:
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    return valor


def guardar_cheque(datos: dict, ruta: Path | str | None = None) -> int:
    """Inserta un cheque y devuelve su id."""
    ahora = datetime.now().isoformat(timespec="seconds")
    # Los campos que no vienen se omiten para que tome el default del esquema.
    fila = {
        campo: _serializar(datos[campo])
        for campo in CAMPOS
        if datos.get(campo) is not None
    }
    fila["creado_en"] = ahora
    fila["actualizado_en"] = ahora
    columnas = ", ".join(fila)
    marcadores = ", ".join(f":{c}" for c in fila)
    with conectar(ruta) as conn:
        cur = conn.execute(f"INSERT INTO cheques ({columnas}) VALUES ({marcadores})", fila)
        return int(cur.lastrowid)


def actualizar_cheque(id_cheque: int, datos: dict, ruta: Path | str | None = None) -> None:
    """Actualiza los campos indicados de un cheque existente."""
    fila = {c: _serializar(v) for c, v in datos.items() if c in CAMPOS}
    if not fila:
        return
    fila["actualizado_en"] = datetime.now().isoformat(timespec="seconds")
    asignaciones = ", ".join(f"{c} = :{c}" for c in fila)
    fila["id"] = id_cheque
    with conectar(ruta) as conn:
        conn.execute(f"UPDATE cheques SET {asignaciones} WHERE id = :id", fila)


def borrar_cheque(id_cheque: int, ruta: Path | str | None = None) -> None:
    with conectar(ruta) as conn:
        conn.execute("DELETE FROM cheques WHERE id = ?", (id_cheque,))


def listar_cheques(ruta: Path | str | None = None) -> list[dict]:
    with conectar(ruta) as conn:
        filas = conn.execute(
            "SELECT * FROM cheques ORDER BY fecha_vencimiento, numero"
        ).fetchall()
    return [dict(f) for f in filas]


def existe_numero(numero: str, banco: str, ruta: Path | str | None = None) -> bool:
    """Chequea duplicados por número + banco, que es lo que identifica un cheque."""
    with conectar(ruta) as conn:
        fila = conn.execute(
            "SELECT 1 FROM cheques WHERE numero = ? AND banco = ? LIMIT 1", (numero, banco)
        ).fetchone()
    return fila is not None


# --- Configuración ------------------------------------------------------------


def leer_config(ruta: Path | str | None = None) -> dict[str, str]:
    with conectar(ruta) as conn:
        filas = conn.execute("SELECT clave, valor FROM config").fetchall()
    return {f["clave"]: f["valor"] for f in filas}


def guardar_config(valores: dict[str, Any], ruta: Path | str | None = None) -> None:
    with conectar(ruta) as conn:
        conn.executemany(
            "INSERT INTO config (clave, valor) VALUES (?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
            [(clave, str(valor)) for clave, valor in valores.items()],
        )

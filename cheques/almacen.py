"""Capa de almacenamiento intercambiable: SQLite en local, Firestore en la nube.

La app habla siempre contra la interfaz `Almacen`. Qué backend se usa lo decide
`crear_almacen()` según lo que haya configurado en los secrets de Streamlit: si hay
credenciales de Firestore, se usa Firestore; si no, un archivo SQLite local.

Los identificadores de cheque son siempre `str`, porque Firestore usa ids de texto
y SQLite usa enteros: normalizarlos acá evita que la app tenga que saber cuál está
corriendo detrás.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from cheques import db

CAMPOS = db.CAMPOS


def _serializar(valor: Any) -> Any:
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    return valor


@runtime_checkable
class Almacen(Protocol):
    """Lo que la app necesita de cualquier backend de datos."""

    def inicializar(self) -> None: ...

    def listar_cheques(self) -> list[dict]: ...

    def guardar_cheque(self, datos: dict) -> str: ...

    def actualizar_cheque(self, id_cheque: str, datos: dict) -> None: ...

    def borrar_cheque(self, id_cheque: str) -> None: ...

    def existe_numero(self, numero: str, banco: str) -> bool: ...

    def leer_config(self) -> dict[str, str]: ...

    def guardar_config(self, valores: dict[str, Any]) -> None: ...

    @property
    def descripcion(self) -> str:
        """Texto corto para mostrar en la pestaña de configuración."""
        ...


# --- SQLite -------------------------------------------------------------------


class AlmacenSQLite:
    """Guarda todo en un archivo local. Es el modo por defecto y el de desarrollo."""

    def __init__(self, ruta: Path | str | None = None) -> None:
        self.ruta = Path(ruta) if ruta else db.RUTA_DB

    def inicializar(self) -> None:
        db.inicializar(self.ruta)

    def listar_cheques(self) -> list[dict]:
        return [{**fila, "id": str(fila["id"])} for fila in db.listar_cheques(self.ruta)]

    def guardar_cheque(self, datos: dict) -> str:
        return str(db.guardar_cheque(datos, self.ruta))

    def actualizar_cheque(self, id_cheque: str, datos: dict) -> None:
        db.actualizar_cheque(int(id_cheque), datos, self.ruta)

    def borrar_cheque(self, id_cheque: str) -> None:
        db.borrar_cheque(int(id_cheque), self.ruta)

    def existe_numero(self, numero: str, banco: str) -> bool:
        return db.existe_numero(numero, banco, self.ruta)

    def leer_config(self) -> dict[str, str]:
        return db.leer_config(self.ruta)

    def guardar_config(self, valores: dict[str, Any]) -> None:
        db.guardar_config(valores, self.ruta)

    @property
    def descripcion(self) -> str:
        return f"SQLite local — `{self.ruta}`"


# --- Firestore ----------------------------------------------------------------

CAMPOS_NUMERICOS = {
    "importe", "tna", "iva_interes_pct", "comision_pct", "iva_comision_pct",
    "gastos_fijos", "sellos_pct", "impuesto_cheque_pct",
}
CAMPOS_ENTEROS = {"base_dias", "dias_gracia"}

# Los defaults del esquema SQLite, replicados para que un documento incompleto de
# Firestore se lea igual que una fila de SQLite.
DEFAULTS_CAMPO: dict[str, Any] = {
    "numero": "", "banco": "", "librador": "", "cuit_librador": "", "importe": 0.0,
    "tipo": "diferido", "estado": "descontado", "fecha_emision": None,
    "fecha_entrega": None, "fecha_descuento": None, "fecha_vencimiento": None,
    "fecha_cobro": None, "financiera": "", "lote": "", "tna": 0.0, "metodo": "directo",
    "base_dias": 365, "iva_interes_pct": 21.0, "comision_pct": 0.0,
    "iva_comision_pct": 21.0, "gastos_fijos": 0.0, "sellos_pct": 0.0,
    "impuesto_cheque_pct": 2.5, "base_impuesto_cheque": "nominal", "dias_gracia": 0,
    "observaciones": "",
}


class AlmacenFirestore:
    """Guarda la cartera en Firestore, para que persista entre reinicios de la app.

    Todas las cuentas autorizadas comparten la misma cartera: la idea es que puedas
    darle acceso a tu contador y que vea los mismos cheques, no una copia aparte.
    """

    def __init__(self, cliente, prefijo: str = "cheques_app") -> None:
        self.cliente = cliente
        self.prefijo = prefijo

    @property
    def _cheques(self):
        return self.cliente.collection(f"{self.prefijo}_cheques")

    @property
    def _config(self):
        return self.cliente.collection(f"{self.prefijo}_config")

    def inicializar(self) -> None:
        """Firestore crea las colecciones al primer escritura: no hay esquema que crear."""

    def listar_cheques(self) -> list[dict]:
        documentos = self._cheques.stream()
        cheques = [self._normalizar(doc.id, doc.to_dict() or {}) for doc in documentos]
        # Firestore no ordena por un campo que puede faltar, así que se ordena acá.
        cheques.sort(key=lambda c: (c["fecha_vencimiento"] or "9999-12-31", c["numero"]))
        return cheques

    @staticmethod
    def _normalizar(id_doc: str, datos: dict) -> dict:
        fila = {"id": id_doc}
        for campo in CAMPOS:
            valor = datos.get(campo, DEFAULTS_CAMPO.get(campo))
            if valor is None and campo in CAMPOS_NUMERICOS | CAMPOS_ENTEROS:
                valor = DEFAULTS_CAMPO.get(campo)
            if campo in CAMPOS_NUMERICOS and valor is not None:
                valor = float(valor)
            elif campo in CAMPOS_ENTEROS and valor is not None:
                valor = int(valor)
            fila[campo] = valor
        fila["creado_en"] = datos.get("creado_en", "")
        fila["actualizado_en"] = datos.get("actualizado_en", "")
        return fila

    def guardar_cheque(self, datos: dict) -> str:
        ahora = datetime.now().isoformat(timespec="seconds")
        documento = {
            campo: _serializar(datos.get(campo, DEFAULTS_CAMPO.get(campo)))
            for campo in CAMPOS
        }
        documento["creado_en"] = ahora
        documento["actualizado_en"] = ahora
        _, referencia = self._cheques.add(documento)
        return referencia.id

    def actualizar_cheque(self, id_cheque: str, datos: dict) -> None:
        cambios = {c: _serializar(v) for c, v in datos.items() if c in CAMPOS}
        if not cambios:
            return
        cambios["actualizado_en"] = datetime.now().isoformat(timespec="seconds")
        self._cheques.document(str(id_cheque)).update(cambios)

    def borrar_cheque(self, id_cheque: str) -> None:
        self._cheques.document(str(id_cheque)).delete()

    def existe_numero(self, numero: str, banco: str) -> bool:
        consulta = (
            self._cheques.where("numero", "==", numero).where("banco", "==", banco).limit(1)
        )
        return any(True for _ in consulta.stream())

    def leer_config(self) -> dict[str, str]:
        documento = self._config.document("defaults").get()
        if not documento.exists:
            return {}
        return {k: str(v) for k, v in (documento.to_dict() or {}).items()}

    def guardar_config(self, valores: dict[str, Any]) -> None:
        self._config.document("defaults").set(
            {k: str(v) for k, v in valores.items()}, merge=True
        )

    @property
    def descripcion(self) -> str:
        return f"Firestore — colección `{self.prefijo}_cheques`"


# --- Selección del backend ----------------------------------------------------


def crear_almacen(secrets=None, ruta_sqlite: Path | str | None = None) -> Almacen:
    """Devuelve Firestore si hay credenciales configuradas; si no, SQLite local.

    `secrets` es el `st.secrets` de Streamlit (o cualquier dict equivalente en tests).
    """
    credenciales = _seccion(secrets, "firestore")
    if not credenciales:
        return AlmacenSQLite(ruta_sqlite)

    from google.cloud import firestore
    from google.oauth2 import service_account

    prefijo = str(credenciales.get("prefijo_coleccion", "cheques_app"))
    cuenta = {k: v for k, v in dict(credenciales).items() if k != "prefijo_coleccion"}
    cliente = firestore.Client(
        project=cuenta["project_id"],
        credentials=service_account.Credentials.from_service_account_info(cuenta),
    )
    return AlmacenFirestore(cliente, prefijo)


def _seccion(secrets, nombre: str) -> dict | None:
    """Lee una sección de los secrets sin explotar si no está configurada."""
    if secrets is None:
        return None
    try:
        if nombre not in secrets:
            return None
        return dict(secrets[nombre])
    except (KeyError, FileNotFoundError, AttributeError, TypeError):
        return None

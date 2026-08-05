"""Un Firestore mínimo en memoria, para probar el adaptador sin tocar la red.

Implementa nada más lo que usa `AlmacenFirestore`: colecciones, documentos, `add`,
`update`, `delete`, `set(merge=True)`, `where`, `limit` y `stream`.
"""

from __future__ import annotations

import itertools


class DocumentoLeido:
    def __init__(self, id_doc: str, datos: dict | None):
        self.id = id_doc
        self._datos = datos

    @property
    def exists(self) -> bool:
        return self._datos is not None

    def to_dict(self) -> dict | None:
        return dict(self._datos) if self._datos is not None else None


class ReferenciaDocumento:
    def __init__(self, coleccion: "Coleccion", id_doc: str):
        self._coleccion = coleccion
        self.id = id_doc

    def get(self) -> DocumentoLeido:
        return DocumentoLeido(self.id, self._coleccion.documentos.get(self.id))

    def set(self, datos: dict, merge: bool = False) -> None:
        if merge and self.id in self._coleccion.documentos:
            self._coleccion.documentos[self.id].update(datos)
        else:
            self._coleccion.documentos[self.id] = dict(datos)

    def update(self, cambios: dict) -> None:
        if self.id not in self._coleccion.documentos:
            raise KeyError(f"No existe el documento {self.id}")
        self._coleccion.documentos[self.id].update(cambios)

    def delete(self) -> None:
        self._coleccion.documentos.pop(self.id, None)


class Consulta:
    def __init__(self, coleccion: "Coleccion", filtros=None, tope: int | None = None):
        self._coleccion = coleccion
        self._filtros = list(filtros or [])
        self._tope = tope

    def where(self, campo: str, operador: str, valor) -> "Consulta":
        if operador != "==":
            raise NotImplementedError(f"Operador no soportado en el falso: {operador}")
        return Consulta(self._coleccion, self._filtros + [(campo, valor)], self._tope)

    def limit(self, cantidad: int) -> "Consulta":
        return Consulta(self._coleccion, self._filtros, cantidad)

    def stream(self):
        encontrados = 0
        for id_doc, datos in list(self._coleccion.documentos.items()):
            if all(datos.get(campo) == valor for campo, valor in self._filtros):
                yield DocumentoLeido(id_doc, datos)
                encontrados += 1
                if self._tope is not None and encontrados >= self._tope:
                    return


class Coleccion(Consulta):
    def __init__(self, nombre: str, contador):
        super().__init__(self)
        self.nombre = nombre
        self.documentos: dict[str, dict] = {}
        self._contador = contador
        self._coleccion = self

    def document(self, id_doc: str) -> ReferenciaDocumento:
        return ReferenciaDocumento(self, id_doc)

    def add(self, datos: dict):
        id_doc = f"doc{next(self._contador)}"
        self.documentos[id_doc] = dict(datos)
        return None, ReferenciaDocumento(self, id_doc)


class ClienteFalso:
    def __init__(self):
        self._colecciones: dict[str, Coleccion] = {}
        self._contador = itertools.count(1)

    def collection(self, nombre: str) -> Coleccion:
        if nombre not in self._colecciones:
            self._colecciones[nombre] = Coleccion(nombre, self._contador)
        return self._colecciones[nombre]

"""Parsers de planillas: convierten cada tipo de planilla en DataFrames limpios.

Cada parser recibe la ruta a un snapshot .xlsx (exportado de Google Sheets)
y devuelve un dict de DataFrames. Para incorporar un tipo de planilla nuevo,
agregá una función `parse_<tipo>` y registrala en PARSERS.
"""
from pathlib import Path

import pandas as pd

CAJA_COLS = ["fecha", "tipo", "descripcion", "ingreso", "egreso", "saldo", "categoria"]


def _clean_dates(df: pd.DataFrame, col: str) -> pd.DataFrame:
    df[col] = pd.to_datetime(df[col], errors="coerce")
    return df.dropna(subset=[col]).reset_index(drop=True)


def parse_caja_diaria(path: Path) -> dict:
    """Plantilla 'Gestion De Caja Diaria' (tabs CAJA, CHEQUES *, FINANCIERAS, HISTORIAL)."""
    xls = pd.ExcelFile(path, engine="openpyxl")

    caja = pd.read_excel(xls, "CAJA", skiprows=1, usecols="A:G")
    caja.columns = CAJA_COLS
    caja = _clean_dates(caja, "fecha")
    for col in ("ingreso", "egreso"):
        caja[col] = pd.to_numeric(caja[col], errors="coerce").fillna(0.0)
    caja["neto"] = caja["ingreso"] - caja["egreso"]
    caja["categoria"] = caja["categoria"].fillna("Sin Categoria").astype(str).str.strip()
    caja["tipo"] = caja["tipo"].fillna("").astype(str).str.strip()
    caja["descripcion"] = caja["descripcion"].fillna("").astype(str).str.strip()

    historial = pd.read_excel(xls, "HISTORIAL", skiprows=1, usecols="A:E")
    historial.columns = ["fecha", "saldo_caja", "cheques_terceros", "financieras", "posicion_neta"]
    historial = _clean_dates(historial, "fecha").sort_values("fecha")

    cheques_propios = pd.read_excel(xls, "CHEQUES PROPIOS", skiprows=1, usecols="A:J")
    cheques_propios.columns = [
        "fecha_emision", "n_cheque", "talon", "banco", "importe",
        "detalle", "pagado", "saldo", "categoria", "condicion",
    ]
    cheques_propios = _clean_dates(cheques_propios, "fecha_emision")

    cheques_terceros = pd.read_excel(xls, "CHEQUES TERCEROS", skiprows=1, usecols="A:I")
    cheques_terceros.columns = [
        "fecha_recepcion", "fecha_vencimiento", "n_cheque", "cliente",
        "banco", "importe", "detalle", "estado", "observacion",
    ]
    cheques_terceros = _clean_dates(cheques_terceros, "fecha_recepcion")

    financieras = pd.read_excel(xls, "FINANCIERAS", skiprows=1, usecols="A:G")
    financieras.columns = [
        "fecha", "financiera", "banco", "importe", "vencimiento", "estado", "observaciones",
    ]
    financieras = _clean_dates(financieras, "fecha")

    return {
        "caja": caja,
        "historial": historial,
        "cheques_propios": cheques_propios,
        "cheques_terceros": cheques_terceros,
        "financieras": financieras,
    }


PARSERS = {
    "caja_diaria": parse_caja_diaria,
}


def parse_source(cfg: dict, path: Path) -> dict:
    parser = PARSERS[cfg["tipo"]]
    return parser(path)

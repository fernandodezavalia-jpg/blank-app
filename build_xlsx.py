# -*- coding: utf-8 -*-
"""Genera el Excel de expositores de EWMA-DEWU 2026 con las columnas de analisis pedidas."""
import json, sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))

from exhibitors_base import EXHIBITORS
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
RESEARCH = json.load(open(os.path.join(HERE, 'data', 'ewma2026_research.json'), encoding='utf-8'))

# --- Mapeo: nombre en el dataset de investigacion -> nombre en el directorio oficial ---
MAP = {
    "Smith+Nephew": "Smith+Nephew",
    "Molnlycke Health Care": "Molnlycke Health Care",
    "Coloplast": "Coloplast & Kerecis",
    "Kerecis": "Coloplast & Kerecis",
    "Convatec Group": "Convatec",
    "Solventum": "Solventum",
    "Essity": "Essity",
    "PAUL HARTMANN AG": "PAUL HARTMANN AG",
    "Lohmann & Rauscher": "Lohmann & Rauscher GmbH & Co. KG",
    "Histocell": "Histocell Regenerative Medicine",
    "B. Braun": "B. Braun Group",
    "Hollister Incorporated": "Hollister Incorporated",
    "Huntleigh (Arjo)": "Huntleigh",
    "Arjo AB": "Huntleigh",
    "imito AG": "imito AG",
    "meco group": "meco group (MediCops, MecoStore, MecoCampus)",
    "Medical Plasmas S.L.": "Medical Plasmas S.L.",
    "SerenaGroup Clinical Research": "SerenaGroup, Inc",
    "Absorbest AB": "Absorbest AB",
    "Actolind GmbH": "Actolind GmbH",
    "Adtec Healthcare Limited": "Adtec Healthcare Limited",
    "MARIS Healthcare": "MARIS Healthcare GmbH",
    "Coryt GmbH & Co. KG": "Coryt GmbH & Co. KG",
    "Datt Mediproducts Pvt. Ltd.": "Datt Mediproducts Pvt. Ltd.",
    "BAP Medical": "BAP Medical",
    "MiMedx Group": "MIMEDX Group, Inc.",
    "URGO Medical (URGO Group)": "Laboratoires Urgo (Urgo Medical)",
    "Aroa Biosurgery": "Aroa Biosurgery",
}
# Empresas investigadas que NO figuran en el directorio oficial de EWMA 2026.
NOT_EXHIBITING = ["Advanced Medical Solutions Group plc (AMS)", "Medline",
                  "Organogenesis Holdings", "Integra LifeSciences", "ABIGO Medical AB (Sorbact)"]

BASE_NAMES = {e[1] for e in EXHIBITORS}
research_by_target = {}
for c in RESEARCH['companies']:
    # Coincidencia explicita, o identidad cuando el nombre ya coincide con el directorio oficial
    tgt = MAP.get(c['name']) or (c['name'] if c['name'] in BASE_NAMES else None)
    if tgt:
        research_by_target.setdefault(tgt, []).append(c)
    elif c['name'] not in NOT_EXHIBITING:
        print(f"AVISO: '{c['name']}' no se pudo mapear al directorio oficial", file=sys.stderr)

# --- Inferencia de propiedad a partir de la forma legal / descripcion oficial ---
PUBLIC_KNOWN = {}   # se llena solo con lo verificado en la investigacion

def infer_ownership(name, tipo, desc):
    d = (desc or "").lower()
    n = name.lower()
    if tipo in ("Sociedad/Asociacion",):
        return "Sin fines de lucro / asociacion"
    if tipo == "Proyecto I+D":
        return "Consorcio de investigacion"
    if "sin fines de lucro" in d or "e.v." in n or "fundacion" in d or "benefica" in d:
        return "Sin fines de lucro"
    if "propiedad de sus empleados" in d:
        return "Privada (propiedad de los empleados) [inferido de la descripcion oficial]"
    if "empresa familiar" in d or "familiar" in d:
        return "Privada, familiar [inferido de la descripcion oficial]"
    if "propiedad privada" in d:
        return "Privada [inferido de la descripcion oficial]"
    for suf in ("gmbh", " bv", "b.v.", " aps", "s.l.", "pvt", " sia", " gbr", " ltd", " llc", " inc"):
        if suf in n:
            return "Privada probable (forma legal) - PENDIENTE VERIFICAR"
    for suf in (" ag", " plc", "s.p.a", " a/s", " ab", " co., ltd"):
        if suf in n:
            return "PENDIENTE VERIFICAR (forma legal admite cotizacion)"
    return "PENDIENTE VERIFICAR"

PENDIENTE = "PENDIENTE"

HEADERS = [
    ("Empresa", 34), ("Stand", 10), ("Sitio web", 34), ("Pais (sede)", 24),
    ("Tipo de organizacion", 20), ("Publica o privada", 30), ("Bolsa / Ticker", 24),
    ("Valuacion (market cap)", 34), ("Facturacion", 40), ("CEO", 30),
    ("Responsable de innovacion externa / partnerships", 30),
    ("Productos que vende", 52), ("Precio por producto", 26),
    ("Mercados / paises en que opera", 30),
    ("Fue adquirida? (comprador e importe)", 38),
    ("Adquirio empresas? (cuales e importe)", 44),
    ("Descripcion oficial (directorio EWMA 2026)", 62),
    ("Fuentes", 44), ("Estado de investigacion", 22),
]

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
CELL_FONT = Font(name=FONT, size=9)
PEND_FILL = PatternFill("solid", fgColor="FFF2CC")
DONE_FILL = PatternFill("solid", fgColor="E2EFDA")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TOP_WRAP = Alignment(vertical="top", wrap_text=True)


def build_row(stand, name, url, country, tipo, desc):
    recs = research_by_target.get(name, [])
    if recs:
        # Une varios registros (p. ej. Coloplast + Kerecis en el mismo stand)
        def j(field, sep=" || "):
            vals = [f"{r['name']}: {r[field]}" if len(recs) > 1 and r.get(field) else (r.get(field) or "")
                    for r in recs]
            return sep.join(v for v in vals if v).strip()
        estado = "Investigado"
        ownership = j('ownership') or infer_ownership(name, tipo, desc)
        listing = j('listing')
        mcap = j('market_cap')
        revenue = j('revenue') or PENDIENTE
        ceo = j('ceo') or PENDIENTE
        innov = j('innovation_contact') or "No publicado"
        products = j('products') or PENDIENTE
        pricing = j('pricing') or "No publico"
        countries = j('countries') or PENDIENTE
        ma = j('ma_history')
        acquired = ma if ("ACQUIRED" in ma or "Acquired" in ma or "BEING ACQUIRED" in ma) else ("No consta" if ma else PENDIENTE)
        acquirer = ma if ("ACQUIRER" in ma or "Acquirer" in ma or "acquirer" in ma) else ("No consta" if ma else PENDIENTE)
        srcs = []
        for r in recs:
            srcs.extend(r.get('sources') or [])
        sources = "\n".join(dict.fromkeys(srcs))
    else:
        estado = "Base (pendiente)"
        ownership = infer_ownership(name, tipo, desc)
        listing = PENDIENTE
        mcap = PENDIENTE if "PENDIENTE" in ownership else "No aplica (no cotiza)"
        revenue = PENDIENTE
        ceo = PENDIENTE
        innov = PENDIENTE
        products = desc or PENDIENTE
        pricing = "No publico (precio por licitacion / contrato)"
        countries = PENDIENTE
        acquired = PENDIENTE
        acquirer = PENDIENTE
        sources = "https://ewma.org/ewma2026/sponsor-exhibitor/exhibitors/"
    return [name, stand, url, country or PENDIENTE, tipo, ownership, listing, mcap, revenue,
            ceo, innov, products, pricing, countries, acquired, acquirer, desc, sources, estado]


def style_sheet(ws, nrows, ncols, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HDR_FILL
        cell.font = HDR_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[1].height = 42
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}{nrows}"
    for r in range(2, nrows + 1):
        for c in range(1, ncols + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = CELL_FONT
            cell.alignment = TOP_WRAP
            cell.border = BORDER


wb = Workbook()

# ---------------- Hoja 1: expositores ----------------
ws = wb.active
ws.title = "Expositores EWMA 2026"
ws.append([h[0] for h in HEADERS])
rows = [build_row(*e) for e in EXHIBITORS]
rows.sort(key=lambda r: r[0].lower())
for r in rows:
    ws.append(r)
style_sheet(ws, len(rows) + 1, len(HEADERS), [h[1] for h in HEADERS])
# Semaforo por estado de investigacion
for i, r in enumerate(rows, start=2):
    fill = DONE_FILL if r[-1] == "Investigado" else PEND_FILL
    ws.cell(row=i, column=len(HEADERS)).fill = fill
    ws.cell(row=i, column=1).font = Font(name=FONT, size=9, bold=True)

# ---------------- Hoja 2: referencia del sector (no expositoras) ----------------
ws2 = wb.create_sheet("Referencia sector")
ws2.append([h[0] for h in HEADERS])
ref_rows = []
for c in RESEARCH['companies']:
    if c['name'] in NOT_EXHIBITING:
        ma = c.get('ma_history') or ""
        ref_rows.append([
            c['name'], "No expositora", "", c.get('hq_country') or PENDIENTE, "Empresa",
            c.get('ownership') or PENDIENTE, c.get('listing') or PENDIENTE,
            c.get('market_cap') or PENDIENTE, c.get('revenue') or PENDIENTE,
            c.get('ceo') or PENDIENTE, c.get('innovation_contact') or "No publicado",
            c.get('products') or PENDIENTE, c.get('pricing') or "No publico",
            c.get('countries') or PENDIENTE,
            ma if "ACQUIRED" in ma or "BEING ACQUIRED" in ma else "No consta",
            ma if "ACQUIRER" in ma else "No consta",
            "No figura en el directorio oficial de expositores de EWMA 2026. Incluida como referencia competitiva del sector.",
            "\n".join(c.get('sources') or []), "Investigado",
        ])
ref_rows.sort(key=lambda r: r[0].lower())
for r in ref_rows:
    ws2.append(r)
style_sheet(ws2, len(ref_rows) + 1, len(HEADERS), [h[1] for h in HEADERS])

# ---------------- Hoja 3: resumen ----------------
ws3 = wb.create_sheet("Resumen")
n = len(rows) + 1
ws3["A1"] = "EWMA-DEWU 2026 - Resumen del directorio de expositores"
ws3["A1"].font = Font(name=FONT, bold=True, size=14)
ws3["A3"] = "Total de expositores"
ws3["B3"] = f"=COUNTA('Expositores EWMA 2026'!A2:A{n})"
ws3["A4"] = "Con investigacion profunda completada"
ws3["B4"] = f"=COUNTIF('Expositores EWMA 2026'!S2:S{n},\"Investigado\")"
ws3["A5"] = "Pendientes de investigacion profunda"
ws3["B5"] = f"=COUNTIF('Expositores EWMA 2026'!S2:S{n},\"Base (pendiente)\")"

ws3["A7"] = "Por tipo de organizacion"
ws3["A7"].font = Font(name=FONT, bold=True, size=11)
tipos = sorted({e[4] for e in EXHIBITORS})
for i, t in enumerate(tipos, start=8):
    ws3.cell(row=i, column=1, value=t)
    ws3.cell(row=i, column=2, value=f"=COUNTIF('Expositores EWMA 2026'!E2:E{n},A{i})")

start = 8 + len(tipos) + 1
ws3.cell(row=start, column=1, value="Por pais de sede").font = Font(name=FONT, bold=True, size=11)
paises = sorted({(e[3] or "No declarado") for e in EXHIBITORS})
for i, p in enumerate(paises, start=start + 1):
    ws3.cell(row=i, column=1, value=p)
    ws3.cell(row=i, column=2, value=f"=COUNTIF('Expositores EWMA 2026'!D2:D{n},A{i})")

ws3.column_dimensions["A"].width = 44
ws3.column_dimensions["B"].width = 14
for row in ws3.iter_rows(min_row=1, max_row=ws3.max_row, max_col=2):
    for cell in row:
        if cell.font.size not in (14, 11):
            cell.font = Font(name=FONT, size=10)

# ---------------- Hoja 4: metodologia ----------------
ws4 = wb.create_sheet("Metodologia y fuentes")
notas = [
    ("EWMA-DEWU 2026 - Metodologia", ""),
    ("", ""),
    ("Evento", "36 Conferencia de la European Wound Management Association, junto con DEWU Deutscher Wundkongress"),
    ("Lugar y fecha", "Bremen, Alemania - 6 al 8 de mayo de 2026"),
    ("Fuente del listado", "Directorio oficial de expositores: https://ewma.org/ewma2026/sponsor-exhibitor/exhibitors/"),
    ("Fecha de extraccion", "11 de agosto de 2026"),
    ("Total de expositores", "170 organizaciones (el directorio oficial se actualiza periodicamente)"),
    ("", ""),
    ("COMO LEER EL ESTADO DE INVESTIGACION", ""),
    ("Investigado (verde)", "Datos de propiedad, valuacion, CEO, M&A y mercados verificados contra fuentes publicas citadas en la columna Fuentes."),
    ("Base (pendiente, amarillo)", "Fila creada a partir del directorio oficial. Nombre, stand, web, pais, tipo y descripcion son datos de la fuente oficial. Las columnas financieras estan marcadas PENDIENTE."),
    ("[inferido de la descripcion oficial]", "La propiedad se dedujo del texto del propio directorio (por ejemplo 'empresa familiar', 'propiedad de sus empleados')."),
    ("Privada probable (forma legal)", "Inferencia a partir de la forma juridica (GmbH, BV, ApS, S.L., Ltd, LLC). NO esta verificada: confirmar antes de usarla en una decision."),
    ("", ""),
    ("LIMITACIONES CONOCIDAS", ""),
    ("Precio por producto", "En dispositivos medicos B2B el precio no es publico: se negocia por licitacion hospitalaria, contrato de central de compras o acuerdo con el pagador. Solo se publica el reembolso (por ejemplo el ASP de Medicare en EEUU para sustitutos cutaneos). Para obtener precios reales hay que pedir cotizacion o consultar bases de licitaciones publicas (TED en la UE)."),
    ("Responsable de innovacion externa", "Rara vez es publico. Solo las multinacionales grandes publican contactos de open innovation, business development o venture. Para el resto el camino es LinkedIn Sales Navigator o contacto directo."),
    ("Valuacion de empresas privadas", "No existe valuacion publica salvo que haya habido una transaccion. Donde la hubo se indica el importe y el anio de la operacion, que no equivale al valor actual."),
    ("Market caps", "Son valores puntuales de 2026 tomados de la fuente citada y se mueven a diario. Verificar antes de usarlos."),
    ("Conversion de moneda", "Aproximada e indicativa: SEK ~9,5/USD y EUR ~0,92/USD a agosto de 2026."),
    ("", ""),
    ("HOJA 'REFERENCIA SECTOR'", "Empresas relevantes del mercado de heridas cronicas que fueron investigadas pero que NO figuran en el directorio oficial de expositores de EWMA 2026."),
]
for a, b in notas:
    ws4.append([a, b])
ws4.column_dimensions["A"].width = 40
ws4.column_dimensions["B"].width = 120
ws4["A1"].font = Font(name=FONT, bold=True, size=14)
for row in ws4.iter_rows(min_row=2, max_row=ws4.max_row, max_col=2):
    for cell in row:
        cell.font = Font(name=FONT, size=10, bold=(cell.column == 1 and cell.value not in ("", None)))
        cell.alignment = Alignment(vertical="top", wrap_text=True)

out = os.path.join(HERE, "EWMA_2026_Expositores.xlsx")
wb.save(out)
print("OK ->", out)
print("expositores:", len(rows), "| investigados:", sum(1 for r in rows if r[-1] == "Investigado"),
      "| referencia sector:", len(ref_rows))

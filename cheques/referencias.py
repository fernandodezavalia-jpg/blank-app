"""Listas de referencia para los desplegables de la app."""

from __future__ import annotations

BANCOS = [
    "Banco Nación",
    "Banco Provincia",
    "Banco Ciudad",
    "Banco Galicia",
    "Banco Santander",
    "BBVA",
    "Banco Macro",
    "Banco Credicoop",
    "HSBC",
    "ICBC",
    "Banco Patagonia",
    "Banco Supervielle",
    "Banco Comafi",
    "Banco Hipotecario",
    "Banco del Sol",
    "Banco Industrial (BIND)",
    "Banco Córdoba",
    "Banco Santa Fe",
    "Banco Entre Ríos",
    "Banco San Juan",
    "Banco Chubut",
    "Banco Tierra del Fuego",
    "Brubank",
    "Otro",
]

ETIQUETAS_ESTADO = {
    "en_cartera": "En cartera (sin descontar)",
    "descontado": "Descontado",
    "cobrado": "Cobrado / acreditado",
    "rechazado": "Rechazado",
}

ETIQUETAS_TIPO = {
    "diferido": "Cheque de pago diferido",
    "comun": "Cheque común",
    "echeq": "ECHEQ",
}

ETIQUETAS_METODO = {
    "directo": "Directo — interés sobre el valor nominal (lo usual)",
    "racional": "Racional — interés sobre el neto entregado",
}

ETIQUETAS_BASE_IMPUESTO = {
    "nominal": "Sobre el valor nominal del cheque",
    "neto": "Sobre el neto liquidado",
}

ETIQUETAS_SEMAFORO = {
    "vencido": "🔴 Vencido",
    "por_vencer": "🟡 Por vencer",
    "en_plazo": "🟢 En plazo",
}

# Paleta de la app: azul como hue principal (serie única en los gráficos).
AZUL = "#2a78d6"

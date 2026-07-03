"""Capa analítica: KPIs, series y alertas a partir de las fuentes parseadas.

Punto de entrada: `build_model()` carga todas las fuentes activas y devuelve
un objeto con los datos consolidados; el resto son funciones puras sobre él.
"""
from dataclasses import dataclass, field

import pandas as pd

from .config import load_sources, snapshot_path
from .parsers import parse_source

# Clientes conocidos para atribuir ingresos según la descripción del movimiento.
CLIENTES = ["Argentilemon", "Citrusvil", "Budeguer"]

# Categorías cuyo egreso es transferencia interna, no un gasto real del negocio.
CATEGORIAS_NO_GASTO = {"Deposito Bancario"}


@dataclass
class Modelo:
    fuentes: dict = field(default_factory=dict)   # nombre -> config
    datos: dict = field(default_factory=dict)     # nombre -> dict de DataFrames
    caja: pd.DataFrame = None                     # movimientos consolidados
    historial: pd.DataFrame = None                # posiciones diarias consolidadas


def build_model() -> Modelo:
    m = Modelo(fuentes=load_sources())
    cajas, historiales = [], []
    for nombre, cfg in m.fuentes.items():
        parsed = parse_source(cfg, snapshot_path(cfg))
        m.datos[nombre] = parsed
        if "caja" in parsed:
            df = parsed["caja"].copy()
            df["caja"] = nombre
            cajas.append(df)
        if "historial" in parsed:
            df = parsed["historial"].copy()
            df["caja"] = nombre
            historiales.append(df)
    m.caja = pd.concat(cajas, ignore_index=True).sort_values("fecha") if cajas else pd.DataFrame()
    m.historial = pd.concat(historiales, ignore_index=True).sort_values("fecha") if historiales else pd.DataFrame()
    return m


# ---------------------------------------------------------------- KPIs

def saldos_actuales(m: Modelo) -> pd.DataFrame:
    """Última posición neta conocida por caja."""
    if m.historial.empty:
        return pd.DataFrame()
    idx = m.historial.groupby("caja")["fecha"].idxmax()
    out = m.historial.loc[idx, ["caja", "fecha", "saldo_caja", "cheques_terceros", "financieras", "posicion_neta"]]
    return out.reset_index(drop=True)


def gastos_reales(m: Modelo) -> pd.DataFrame:
    """Egresos que son gasto del negocio (excluye transferencias internas a bancos)."""
    df = m.caja
    return df[(df["egreso"] > 0) & (~df["categoria"].isin(CATEGORIAS_NO_GASTO))]


def resumen_categorias(m: Modelo, desde=None) -> pd.DataFrame:
    """Egreso real por categoría, con % del total."""
    df = gastos_reales(m)
    if desde is not None:
        df = df[df["fecha"] >= pd.Timestamp(desde)]
    g = df.groupby("categoria")["egreso"].agg(total="sum", movimientos="count").reset_index()
    g["pct"] = g["total"] / g["total"].sum() * 100
    return g.sort_values("total", ascending=False).reset_index(drop=True)


def ingresos_por_cliente(m: Modelo) -> pd.DataFrame:
    """Ingresos de 'Cobro Cliente' atribuidos por cliente según la descripción."""
    df = m.caja[(m.caja["ingreso"] > 0) & (m.caja["categoria"] == "Cobro Cliente")].copy()

    def cliente(desc: str) -> str:
        for c in CLIENTES:
            if c.lower() in desc.lower():
                return c
        return "Otros"

    df["cliente"] = df["descripcion"].map(cliente)
    g = df.groupby("cliente")["ingreso"].agg(total="sum", cobros="count").reset_index()
    g["pct"] = g["total"] / g["total"].sum() * 100
    return g.sort_values("total", ascending=False).reset_index(drop=True)


def flujo_semanal(m: Modelo) -> pd.DataFrame:
    """Ingresos, egresos y neto por semana (todas las cajas)."""
    df = m.caja.copy()
    df["semana"] = df["fecha"].dt.to_period("W-SUN").dt.start_time
    g = df.groupby("semana")[["ingreso", "egreso", "neto"]].sum().reset_index()
    return g.sort_values("semana")


def retiros_socios(m: Modelo) -> pd.DataFrame:
    df = m.caja[m.caja["categoria"] == "Retiro De Socios"].copy()
    df["mes"] = df["fecha"].dt.to_period("M").astype(str)
    return df


def posicion_neta_serie(m: Modelo) -> pd.DataFrame:
    """Posición neta total por día (suma de cajas, forward-fill por caja)."""
    if m.historial.empty:
        return pd.DataFrame()
    p = m.historial.pivot_table(index="fecha", columns="caja", values="posicion_neta", aggfunc="last")
    p = p.ffill().fillna(0.0)
    p["total"] = p.sum(axis=1)
    return p.reset_index()


# ---------------------------------------------------------------- Alertas

def alertas(m: Modelo, hoy=None) -> list[dict]:
    """Lista de alertas accionables: [{nivel, titulo, detalle}]."""
    hoy = pd.Timestamp(hoy) if hoy else pd.Timestamp.now().normalize()
    out = []

    for nombre, parsed in m.datos.items():
        etiqueta = m.fuentes[nombre].get("nombre", nombre)

        ct = parsed.get("cheques_terceros")
        if ct is not None and not ct.empty:
            venc = ct[(ct["estado"].isin(["En Cartera", "Vencido"])) & (ct["fecha_vencimiento"] < hoy)]
            if not venc.empty:
                out.append({
                    "nivel": "alto",
                    "titulo": f"Cheques de terceros vencidos sin cobrar ({etiqueta})",
                    "detalle": f"{len(venc)} cheque(s) por ${venc['importe'].sum():,.0f}",
                })

        fin = parsed.get("financieras")
        if fin is not None and not fin.empty:
            vig = fin[fin["estado"].astype(str).str.lower().isin(["vigente", "pendiente"])]
            if not vig.empty:
                out.append({
                    "nivel": "medio",
                    "titulo": f"Operaciones financieras vigentes ({etiqueta})",
                    "detalle": f"{len(vig)} operación(es) por ${vig['importe'].sum():,.0f}",
                })

        h = parsed.get("historial")
        if h is not None and not h.empty:
            dias = (hoy - h["fecha"].max()).days
            if dias > 3:
                out.append({
                    "nivel": "medio",
                    "titulo": f"Datos desactualizados ({etiqueta})",
                    "detalle": f"Último registro hace {dias} días ({h['fecha'].max().date()}).",
                })

    # Ritmo de egresos vs saldo disponible (runway simple).
    saldos = saldos_actuales(m)
    if not saldos.empty:
        gastos = gastos_reales(m)
        ult30 = gastos[gastos["fecha"] >= gastos["fecha"].max() - pd.Timedelta(days=30)]
        if not ult30.empty:
            dias_obs = max((ult30["fecha"].max() - ult30["fecha"].min()).days, 1)
            gasto_diario = ult30["egreso"].sum() / dias_obs
            total = saldos["posicion_neta"].sum()
            if gasto_diario > 0:
                runway = total / gasto_diario
                if runway < 15:
                    out.append({
                        "nivel": "alto",
                        "titulo": "Cobertura de caja ajustada",
                        "detalle": (
                            f"La posición neta total (${total:,.0f}) cubre ~{runway:.0f} días al ritmo "
                            f"de gasto reciente (${gasto_diario:,.0f}/día). Requiere cobranzas en curso."
                        ),
                    })
    return out

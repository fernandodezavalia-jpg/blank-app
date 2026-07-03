"""Copensador Estratégico — dashboard sobre las planillas del negocio."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from copensador import analytics
from copensador.config import load_sources, snapshot_path
from copensador.parsers import parse_source

st.set_page_config(page_title="Copensador Estratégico", page_icon="🧭", layout="wide")

# Paleta validada (dataviz reference, modo claro).
C = {
    "blue": "#2a78d6", "aqua": "#1baf7a", "yellow": "#eda100", "green": "#008300",
    "violet": "#4a3aa7", "red": "#e34948", "ink": "#0b0b0b", "ink2": "#52514e",
    "muted": "#898781", "grid": "#e1e0d9", "axis": "#c3c2b7", "surface": "#fcfcfb",
}
SLOTS = [C["blue"], C["aqua"], C["yellow"], C["green"], C["violet"], C["red"]]


def base_layout(fig: go.Figure, height: int = 340) -> go.Figure:
    fig.update_layout(
        height=height, plot_bgcolor=C["surface"], paper_bgcolor=C["surface"],
        font=dict(family='system-ui, -apple-system, "Segoe UI", sans-serif', color=C["ink2"], size=13),
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hovermode="x unified",
    )
    fig.update_xaxes(gridcolor=C["grid"], linecolor=C["axis"], zeroline=False, tickfont=dict(color=C["muted"]))
    fig.update_yaxes(gridcolor=C["grid"], linecolor=C["axis"], zeroline=False, tickfont=dict(color=C["muted"]))
    return fig


@st.cache_data(ttl=600, show_spinner="Leyendo planillas...")
def cargar_modelo():
    """Modo vivo (service account en secrets) o snapshot commiteado en data/."""
    fuentes = load_sources()
    try:
        creds = st.secrets.get("gcp_service_account")
    except FileNotFoundError:
        creds = None
    modo = "vivo" if creds else "snapshot"

    m = analytics.Modelo(fuentes=fuentes)
    cajas, historiales = [], []
    for nombre, cfg in fuentes.items():
        if creds:
            from copensador.live import fetch_snapshot
            path = fetch_snapshot(cfg["file_id"], dict(creds))
        else:
            path = snapshot_path(cfg)
        parsed = parse_source(cfg, path)
        m.datos[nombre] = parsed
        df = parsed["caja"].copy(); df["caja"] = nombre; cajas.append(df)
        dh = parsed["historial"].copy(); dh["caja"] = nombre; historiales.append(dh)
    m.caja = pd.concat(cajas, ignore_index=True).sort_values("fecha")
    m.historial = pd.concat(historiales, ignore_index=True).sort_values("fecha")
    return m, modo


def fmt(v: float) -> str:
    if abs(v) >= 1e9:
        return f"${v/1e9:,.2f} MM"
    if abs(v) >= 1e6:
        return f"${v/1e6:,.1f} M"
    return f"${v:,.0f}"


m, modo = cargar_modelo()

st.title("🧭 Copensador Estratégico")
st.caption(
    f"Fuente de datos: **{'Google Sheets en vivo' if modo == 'vivo' else 'snapshot del repositorio'}** · "
    f"movimientos: {m.caja.fecha.min():%d/%m/%Y} → {m.caja.fecha.max():%d/%m/%Y} · "
    f"posición al {m.historial.fecha.max():%d/%m/%Y}"
)

# ------------------------------------------------------------------ KPIs
saldos = analytics.saldos_actuales(m)
ult30 = m.caja[m.caja["fecha"] >= m.caja["fecha"].max() - pd.Timedelta(days=30)]
alerts = analytics.alertas(m)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Posición neta total", fmt(saldos["posicion_neta"].sum()))
k2.metric("Ingresos (últ. 30 días de datos)", fmt(ult30["ingreso"].sum()))
k3.metric("Egresos (últ. 30 días de datos)", fmt(ult30["egreso"].sum()))
k4.metric("Alertas activas", f"{len(alerts)}")

for a in alerts:
    icon = "🔴" if a["nivel"] == "alto" else "🟡"
    detalle = a["detalle"].replace("$", "\\$")  # evita que Streamlit lo tome como LaTeX
    st.warning(f"{icon} **{a['titulo']}** — {detalle}")

tab_res, tab_flujo, tab_cat, tab_cli, tab_datos = st.tabs(
    ["📊 Posición", "💸 Flujo semanal", "🧾 Costos", "👥 Clientes", "📄 Datos"]
)

with tab_res:
    serie = analytics.posicion_neta_serie(m)
    fig = go.Figure()
    cajas_cols = [c for c in serie.columns if c not in ("fecha", "total")]
    fig.add_trace(go.Scatter(
        x=serie["fecha"], y=serie["total"], name="Total", mode="lines",
        line=dict(color=C["blue"], width=2.5),
    ))
    for i, cj in enumerate(cajas_cols):
        fig.add_trace(go.Scatter(
            x=serie["fecha"], y=serie[cj], name=m.fuentes[cj].get("nombre", cj),
            mode="lines", line=dict(color=SLOTS[(i + 1) % len(SLOTS)], width=2, dash="dot"),
        ))
    st.subheader("Posición neta diaria")
    st.plotly_chart(base_layout(fig), use_container_width=True)

with tab_flujo:
    fs = analytics.flujo_semanal(m)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=fs["semana"], y=fs["ingreso"], name="Ingresos",
                         marker=dict(color=C["blue"], line=dict(width=0))))
    fig.add_trace(go.Bar(x=fs["semana"], y=fs["egreso"], name="Egresos",
                         marker=dict(color=C["red"], line=dict(width=0))))
    fig.add_trace(go.Scatter(x=fs["semana"], y=fs["neto"], name="Neto",
                             mode="lines+markers", line=dict(color=C["ink"], width=2),
                             marker=dict(size=8)))
    fig.update_layout(barmode="group", bargap=0.25)
    st.subheader("Ingresos, egresos y neto por semana")
    st.plotly_chart(base_layout(fig), use_container_width=True)

with tab_cat:
    cat = analytics.resumen_categorias(m)
    fig = go.Figure(go.Bar(
        x=cat["total"], y=cat["categoria"], orientation="h",
        marker=dict(color=C["blue"], line=dict(width=0)),
        text=[f"{p:.1f}%" for p in cat["pct"]], textposition="outside",
        textfont=dict(color=C["ink2"]),
    ))
    fig.update_yaxes(autorange="reversed")
    st.subheader("Egresos reales por categoría (excluye depósitos internos)")
    st.plotly_chart(base_layout(fig, height=420), use_container_width=True)
    st.dataframe(cat.assign(total=cat["total"].map(fmt), pct=cat["pct"].round(1)), hide_index=True)

with tab_cli:
    cli = analytics.ingresos_por_cliente(m)
    fig = go.Figure(go.Bar(
        x=cli["total"], y=cli["cliente"], orientation="h",
        marker=dict(color=[SLOTS[i % len(SLOTS)] for i in range(len(cli))], line=dict(width=0)),
        text=[f"{p:.1f}%" for p in cli["pct"]], textposition="outside",
        textfont=dict(color=C["ink2"]),
    ))
    fig.update_yaxes(autorange="reversed")
    st.subheader("Ingresos por cliente (Cobro Cliente)")
    st.plotly_chart(base_layout(fig), use_container_width=True)
    conc = cli.iloc[0]
    if conc["pct"] > 50:
        st.info(
            f"⚖️ **Concentración**: {conc['cliente']} representa el {conc['pct']:.0f}% "
            "de los ingresos. Una demora en sus pagos impacta directo en la caja."
        )

with tab_datos:
    st.subheader("Movimientos consolidados")
    df = m.caja.copy()
    df["caja"] = df["caja"].map(lambda k: m.fuentes[k].get("nombre", k))
    st.dataframe(df.sort_values("fecha", ascending=False), hide_index=True, height=500)

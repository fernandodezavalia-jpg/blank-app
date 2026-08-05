"""Agenda y calculadora de costo financiero por descuento de cheques."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from cheques import almacen as almacen_mod
from cheques import auth, calculos
from cheques.calculos import ParametrosDescuento, calcular_descuento, resumir
from cheques.referencias import (
    AZUL,
    BANCOS,
    ETIQUETAS_BASE_IMPUESTO,
    ETIQUETAS_ESTADO,
    ETIQUETAS_METODO,
    ETIQUETAS_SEMAFORO,
    ETIQUETAS_TIPO,
)

st.set_page_config(page_title="Descuento de cheques", page_icon="🧾", layout="wide")

# El login corre antes que cualquier otra cosa: si no está configurado (modo local)
# devuelve None y la app sigue de largo.
usuario = auth.exigir_acceso()

DEFAULTS = {
    "financiera": "",
    "tna": 60.0,
    "metodo": "directo",
    "base_dias": 365,
    "iva_interes_pct": calculos.IVA_GENERAL,
    "comision_pct": 0.0,
    "iva_comision_pct": calculos.IVA_GENERAL,
    "gastos_fijos": 0.0,
    "sellos_pct": 0.0,
    "impuesto_cheque_pct": calculos.IMPUESTO_CHEQUE_FINANCIERA,
    "base_impuesto_cheque": "nominal",
    "dias_gracia": 0,
    "dias_alerta": 7,
}


# --- Formato ------------------------------------------------------------------


def pesos(valor: float) -> str:
    """Importe en formato argentino: $ 1.234.567,89."""
    entero = f"{valor:,.2f}"
    return "$ " + entero.replace(",", "@").replace(".", ",").replace("@", ".")


def pesos_md(valor: float) -> str:
    """Igual que `pesos`, pero escapando el `$` para que markdown no lo lea como LaTeX."""
    return pesos(valor).replace("$", r"\$")


def porcentaje(valor: float, decimales: int = 2) -> str:
    return f"{valor:,.{decimales}f} %".replace(",", "@").replace(".", ",").replace("@", ".")


def tabla(datos: pd.DataFrame, columnas_pesos=(), columnas_pct=(), **kwargs) -> None:
    """Muestra un DataFrame con los números en formato argentino.

    Se usa un Styler en vez de `column_config` porque este último formatea con
    separadores anglosajones. El dtype se mantiene, así que ordenar por columna
    sigue funcionando sobre el valor y no sobre el texto.
    """
    formatos = {c: pesos for c in columnas_pesos if c in datos.columns}
    formatos.update({c: porcentaje for c in columnas_pct if c in datos.columns})
    st.dataframe(
        datos.style.format(formatos, na_rep="—"),
        hide_index=True,
        width="stretch",
        **kwargs,
    )


# --- Estado de la app ---------------------------------------------------------


@st.cache_resource
def obtener_almacen():
    """Firestore si está configurado en los secrets, SQLite local si no."""
    almacen = almacen_mod.crear_almacen(_secrets())
    almacen.inicializar()
    return almacen


def _secrets():
    try:
        return st.secrets
    except FileNotFoundError:
        return None


db = obtener_almacen()


def cargar_defaults() -> dict:
    guardados = db.leer_config()
    valores = dict(DEFAULTS)
    for clave, crudo in guardados.items():
        if clave not in valores:
            continue
        referencia = DEFAULTS[clave]
        try:
            if isinstance(referencia, bool):
                valores[clave] = crudo.lower() == "true"
            elif isinstance(referencia, int):
                valores[clave] = int(float(crudo))
            elif isinstance(referencia, float):
                valores[clave] = float(crudo)
            else:
                valores[clave] = crudo
        except (TypeError, ValueError):
            pass
    return valores


def parametros_desde(valores) -> ParametrosDescuento:
    return ParametrosDescuento(
        tna=float(valores["tna"]),
        metodo=str(valores["metodo"]),
        base_dias=int(valores["base_dias"]),
        iva_interes_pct=float(valores["iva_interes_pct"]),
        comision_pct=float(valores["comision_pct"]),
        iva_comision_pct=float(valores["iva_comision_pct"]),
        gastos_fijos=float(valores["gastos_fijos"]),
        sellos_pct=float(valores["sellos_pct"]),
        impuesto_cheque_pct=float(valores["impuesto_cheque_pct"]),
        base_impuesto_cheque=str(valores["base_impuesto_cheque"]),
        dias_gracia=int(valores["dias_gracia"]),
    )


def a_fecha(valor) -> date | None:
    if not valor:
        return None
    if isinstance(valor, date):
        return valor
    try:
        return datetime.fromisoformat(str(valor)).date()
    except ValueError:
        return None


@st.cache_data(ttl=2)
def cartera(_version: int) -> pd.DataFrame:
    """Cartera completa con el costo financiero ya calculado por cheque."""
    filas = db.listar_cheques()
    if not filas:
        return pd.DataFrame()

    registros = []
    for fila in filas:
        venc = a_fecha(fila["fecha_vencimiento"])
        desc = a_fecha(fila["fecha_descuento"]) or a_fecha(fila["fecha_entrega"]) or venc
        registro = dict(fila)
        registro["fecha_vencimiento"] = venc
        registro["fecha_descuento"] = desc
        registro["fecha_entrega"] = a_fecha(fila["fecha_entrega"])
        registro["fecha_emision"] = a_fecha(fila["fecha_emision"])
        registro["fecha_cobro"] = a_fecha(fila["fecha_cobro"])

        if fila["estado"] in ("descontado", "cobrado") and venc and desc:
            try:
                resultado = calcular_descuento(
                    float(fila["importe"]), desc, venc, parametros_desde(fila)
                )
                registro.update(resultado.como_dict())
                registro["error_calculo"] = ""
            except ValueError as exc:
                registro["error_calculo"] = str(exc)
        else:
            registro["error_calculo"] = ""
        registros.append(registro)

    df = pd.DataFrame(registros)
    hoy = date.today()
    df["dias_para_vencer"] = df["fecha_vencimiento"].apply(
        lambda f: calculos.dias_entre(hoy, f) if f else None
    )
    df["semaforo"] = df["fecha_vencimiento"].apply(
        lambda f: calculos.estado_vencimiento(f, hoy) if f else "en_plazo"
    )
    return df


def refrescar() -> None:
    st.session_state["version"] = st.session_state.get("version", 0) + 1
    cartera.clear()


if "version" not in st.session_state:
    st.session_state["version"] = 0

defaults = cargar_defaults()
df = cartera(st.session_state["version"])

auth.barra_de_sesion(usuario)

st.title("🧾 Descuento de cheques")
st.caption(
    "Agenda de vencimientos y costo financiero real de cada operación con financieras."
)

tab_agenda, tab_carga, tab_cartera, tab_costo, tab_comparador, tab_config = st.tabs(
    ["📅 Agenda", "➕ Cargar cheque", "📋 Cartera", "📊 Costo financiero",
     "⚖️ Comparador", "⚙️ Configuración"]
)


# =============================================================================
# Agenda
# =============================================================================

with tab_agenda:
    hoy = date.today()
    if df.empty:
        st.info("Todavía no cargaste cheques. Empezá por la pestaña **Cargar cheque**.")
    else:
        pendientes = df[df["estado"].isin(["en_cartera", "descontado"])].copy()

        vencidos = pendientes[pendientes["dias_para_vencer"] < 0]
        semana = pendientes[
            (pendientes["dias_para_vencer"] >= 0)
            & (pendientes["dias_para_vencer"] <= int(defaults["dias_alerta"]))
        ]
        mes = pendientes[
            (pendientes["dias_para_vencer"] >= 0) & (pendientes["dias_para_vencer"] <= 30)
        ]

        # El importe acompaña como caption, no como `delta`: no es una variación.
        c1, c2, c3, c4 = st.columns(4)
        for col, titulo, grupo in [
            (c1, "Cheques pendientes", pendientes),
            (c2, f"Vencen en {int(defaults['dias_alerta'])} días", semana),
            (c3, "Vencen en 30 días", mes),
            (c4, "Vencidos sin cobrar", vencidos),
        ]:
            col.metric(titulo, len(grupo))
            col.caption(pesos_md(grupo["importe"].sum()))

        if not vencidos.empty:
            st.error(
                f"**{len(vencidos)} cheque(s) vencidos sin marcar como cobrados** "
                f"por {pesos_md(vencidos['importe'].sum())}. Revisalos abajo."
            )

        st.subheader("Próximos vencimientos")
        horizonte = st.slider("Horizonte (días)", 7, 180, 60, step=7, key="horizonte_agenda")
        proximos = pendientes[
            (pendientes["dias_para_vencer"] >= -30)
            & (pendientes["dias_para_vencer"] <= horizonte)
        ].sort_values("fecha_vencimiento")

        if proximos.empty:
            st.write("Sin vencimientos en el horizonte elegido.")
        else:
            vista = pd.DataFrame(
                {
                    "Estado": proximos["semaforo"].map(ETIQUETAS_SEMAFORO),
                    "Vencimiento": proximos["fecha_vencimiento"],
                    "Faltan (días)": proximos["dias_para_vencer"],
                    "Cheque": proximos["numero"],
                    "Banco": proximos["banco"],
                    "Librador": proximos["librador"],
                    "Importe": proximos["importe"],
                    "Financiera": proximos["financiera"],
                }
            )
            tabla(
                vista,
                columnas_pesos=["Importe"],
                column_config={"Vencimiento": st.column_config.DateColumn(format="DD/MM/YYYY")},
            )

            st.subheader("Importe que vence por semana")
            semanal = (
                proximos.assign(
                    semana=pd.to_datetime(proximos["fecha_vencimiento"])
                    .dt.to_period("W")
                    .apply(lambda p: p.start_time.date())
                )
                .groupby("semana", as_index=False)["importe"]
                .sum()
            )
            grafico = (
                alt.Chart(semanal)
                .mark_bar(color=AZUL, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=18)
                .encode(
                    x=alt.X(
                        "semana:T", title="Semana del",
                        axis=alt.Axis(format="%d/%m", labelAngle=0, tickCount=8),
                    ),
                    y=alt.Y("importe:Q", title="Importe que vence ($)"),
                    tooltip=[
                        alt.Tooltip("semana:T", title="Semana del", format="%d/%m/%Y"),
                        alt.Tooltip("importe:Q", title="Importe", format=",.2f"),
                    ],
                )
                .properties(height=220)
            )
            st.altair_chart(grafico, width="stretch")

        st.subheader("Calendario del mes")
        col_mes, col_anio = st.columns(2)
        mes_sel = col_mes.selectbox(
            "Mes", range(1, 13), index=hoy.month - 1,
            format_func=lambda m: calendar.month_name[m].capitalize(), key="mes_cal",
        )
        anio_sel = col_anio.number_input(
            "Año", min_value=2000, max_value=2100, value=hoy.year, step=1, key="anio_cal"
        )

        del_mes = pendientes[
            pendientes["fecha_vencimiento"].apply(
                lambda f: bool(f) and f.month == mes_sel and f.year == int(anio_sel)
            )
        ]
        if del_mes.empty:
            por_dia = {}
        else:
            por_dia = (
                del_mes.groupby(del_mes["fecha_vencimiento"].apply(lambda f: f.day))
                .agg(importe=("importe", "sum"), cantidad=("numero", "count"))
                .to_dict("index")
            )

        cabeceras = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
        cols_cab = st.columns(7)
        for col, nombre in zip(cols_cab, cabeceras):
            col.markdown(f"**{nombre}**")
        for semana_cal in calendar.Calendar(firstweekday=0).monthdayscalendar(
            int(anio_sel), mes_sel
        ):
            cols = st.columns(7)
            for col, dia in zip(cols, semana_cal):
                if dia == 0:
                    col.write("")
                    continue
                datos = por_dia.get(dia)
                if datos:
                    col.markdown(
                        f"**{dia}** · :blue[{pesos_md(datos['importe'])}]  \n"
                        f"{int(datos['cantidad'])} cheque(s)"
                    )
                else:
                    col.markdown(f"{dia}")

        if not del_mes.empty:
            st.caption(
                f"Total del mes: {pesos_md(del_mes['importe'].sum())} "
                f"en {len(del_mes)} cheque(s)."
            )


# =============================================================================
# Cargar cheque
# =============================================================================

with tab_carga:
    st.subheader("Datos del cheque")
    st.caption(
        "Cargá el cheque y a la derecha vas viendo la liquidación en vivo. "
        "Se guarda recién cuando apretás **Guardar**."
    )

    izq, der = st.columns([3, 2], gap="large")

    with izq:
        c1, c2, c3 = st.columns(3)
        numero = c1.text_input("Número de cheque", key="f_numero")
        banco = c2.selectbox("Banco", BANCOS, key="f_banco")
        tipo = c3.selectbox(
            "Tipo", list(ETIQUETAS_TIPO), format_func=ETIQUETAS_TIPO.get, key="f_tipo"
        )

        c1, c2, c3 = st.columns(3)
        importe = c1.number_input(
            "Importe (valor nominal)", min_value=0.0, step=1000.0, format="%.2f", key="f_importe"
        )
        librador = c2.text_input("Librador (quien lo firma)", key="f_librador")
        cuit = c3.text_input("CUIT del librador", key="f_cuit")

        c1, c2, c3, c4 = st.columns(4)
        f_emision = c1.date_input("Emisión", value=None, format="DD/MM/YYYY", key="f_emision")
        f_entrega = c2.date_input(
            "Entrega", value=date.today(), format="DD/MM/YYYY",
            help="Cuándo recibiste el cheque.", key="f_entrega",
        )
        f_descuento = c3.date_input(
            "Descuento", value=date.today(), format="DD/MM/YYYY",
            help="Fecha en que lo descontás en la financiera.", key="f_descuento",
        )
        f_vencimiento = c4.date_input(
            "Vencimiento", value=date.today() + timedelta(days=30),
            format="DD/MM/YYYY", help="Fecha de pago del cheque.", key="f_vencimiento",
        )

        c1, c2, c3 = st.columns(3)
        estado = c1.selectbox(
            "Estado", list(ETIQUETAS_ESTADO), format_func=ETIQUETAS_ESTADO.get,
            index=list(ETIQUETAS_ESTADO).index("descontado"), key="f_estado",
        )
        financiera = c2.text_input(
            "Financiera", value=str(defaults["financiera"]), key="f_financiera"
        )
        lote = c3.text_input(
            "Lote / operación", help="Agrupá acá los cheques descontados juntos.", key="f_lote"
        )

        st.markdown("##### Condiciones de la operación")
        c1, c2, c3, c4 = st.columns(4)
        tna = c1.number_input(
            "TNA de descuento (%)", min_value=0.0, max_value=500.0,
            value=float(defaults["tna"]), step=1.0, key="f_tna",
        )
        metodo = c2.selectbox(
            "Método", list(ETIQUETAS_METODO), format_func=ETIQUETAS_METODO.get,
            index=list(ETIQUETAS_METODO).index(str(defaults["metodo"])), key="f_metodo",
        )
        base_dias = c3.selectbox(
            "Base de días", [365, 360],
            index=0 if int(defaults["base_dias"]) == 365 else 1, key="f_base_dias",
        )
        dias_gracia = c4.number_input(
            "Días de gracia", min_value=0, max_value=60,
            value=int(defaults["dias_gracia"]), step=1,
            help="Días que la financiera suma al plazo (clearing).", key="f_gracia",
        )

        st.markdown("##### Gastos e impuestos")
        c1, c2, c3, c4 = st.columns(4)
        impuesto_cheque_pct = c1.number_input(
            "Impuesto al cheque (%)", min_value=0.0, max_value=10.0,
            value=float(defaults["impuesto_cheque_pct"]), step=0.1,
            help="2,5 % al negociarlo en financiera; 1,2 % (0,6 + 0,6) si es débito y "
                 "crédito en cuenta bancaria.", key="f_imp_cheque",
        )
        base_impuesto = c2.selectbox(
            "Base del impuesto", list(ETIQUETAS_BASE_IMPUESTO),
            format_func=ETIQUETAS_BASE_IMPUESTO.get,
            index=list(ETIQUETAS_BASE_IMPUESTO).index(str(defaults["base_impuesto_cheque"])),
            key="f_base_imp",
        )
        comision_pct = c3.number_input(
            "Comisión (%)", min_value=0.0, max_value=50.0,
            value=float(defaults["comision_pct"]), step=0.1, key="f_comision",
        )
        gastos_fijos = c4.number_input(
            "Gastos fijos ($)", min_value=0.0,
            value=float(defaults["gastos_fijos"]), step=100.0, format="%.2f", key="f_gastos",
        )

        c1, c2, c3 = st.columns(3)
        iva_interes_pct = c1.number_input(
            "IVA sobre interés (%)", min_value=0.0, max_value=50.0,
            value=float(defaults["iva_interes_pct"]), step=0.5, key="f_iva_int",
        )
        iva_comision_pct = c2.number_input(
            "IVA sobre comisión (%)", min_value=0.0, max_value=50.0,
            value=float(defaults["iva_comision_pct"]), step=0.5, key="f_iva_com",
        )
        sellos_pct = c3.number_input(
            "Impuesto de sellos (%)", min_value=0.0, max_value=10.0,
            value=float(defaults["sellos_pct"]), step=0.1, key="f_sellos",
        )

        observaciones = st.text_area("Observaciones", key="f_obs")

    parametros = ParametrosDescuento(
        tna=tna,
        metodo=metodo,
        base_dias=int(base_dias),
        iva_interes_pct=iva_interes_pct,
        comision_pct=comision_pct,
        iva_comision_pct=iva_comision_pct,
        gastos_fijos=gastos_fijos,
        sellos_pct=sellos_pct,
        impuesto_cheque_pct=impuesto_cheque_pct,
        base_impuesto_cheque=base_impuesto,
        dias_gracia=int(dias_gracia),
    )

    with der:
        st.markdown("##### Liquidación estimada")
        resultado = None
        if importe > 0:
            try:
                resultado = calcular_descuento(importe, f_descuento, f_vencimiento, parametros)
            except ValueError as exc:
                st.warning(str(exc))
        else:
            st.info("Cargá el importe para ver la liquidación.")

        if resultado:
            st.metric("Neto que recibís", pesos(resultado.neto_acreditado))
            m1, m2 = st.columns(2)
            m1.metric("Costo total", pesos(resultado.costo_total))
            m1.caption(f"{porcentaje(resultado.costo_pct_nominal)} del nominal")
            m2.metric("Plazo", f"{resultado.dias_efectivos} días")

            m1, m2, m3 = st.columns(3)
            m1.metric("TNA efectiva", porcentaje(resultado.tna_efectiva))
            m2.metric("TEM", porcentaje(resultado.tem_efectiva))
            m3.metric("TEA", porcentaje(resultado.tea_efectiva))

            detalle = pd.DataFrame(
                [
                    {"Concepto": nombre, "Importe": monto,
                     "% s/ nominal": monto / resultado.valor_nominal * 100}
                    for nombre, monto in resultado.detalle_costos
                    if monto
                ]
            )
            tabla(detalle, columnas_pesos=["Importe"], columnas_pct=["% s/ nominal"])
            st.caption(
                f"Valor nominal {pesos_md(resultado.valor_nominal)} − costos "
                f"{pesos_md(resultado.costo_total)} = **{pesos_md(resultado.neto_acreditado)}**"
            )

    st.divider()
    guardar_col, aviso_col = st.columns([1, 4])
    if guardar_col.button("💾 Guardar cheque", type="primary", width="stretch"):
        if not numero.strip():
            aviso_col.error("Falta el número de cheque.")
        elif importe <= 0:
            aviso_col.error("El importe debe ser mayor a cero.")
        elif estado in ("descontado", "cobrado") and resultado is None:
            aviso_col.error("Revisá las fechas: no se pudo liquidar la operación.")
        else:
            if db.existe_numero(numero.strip(), banco):
                aviso_col.warning(
                    f"Ojo: ya había un cheque {numero.strip()} del {banco} cargado. "
                    "Se guardó igual."
                )
            db.guardar_cheque(
                {
                    "numero": numero.strip(),
                    "banco": banco,
                    "librador": librador.strip(),
                    "cuit_librador": cuit.strip(),
                    "importe": importe,
                    "tipo": tipo,
                    "estado": estado,
                    "fecha_emision": f_emision,
                    "fecha_entrega": f_entrega,
                    "fecha_descuento": f_descuento,
                    "fecha_vencimiento": f_vencimiento,
                    "fecha_cobro": None,
                    "financiera": financiera.strip(),
                    "lote": lote.strip(),
                    "tna": tna,
                    "metodo": metodo,
                    "base_dias": int(base_dias),
                    "iva_interes_pct": iva_interes_pct,
                    "comision_pct": comision_pct,
                    "iva_comision_pct": iva_comision_pct,
                    "gastos_fijos": gastos_fijos,
                    "sellos_pct": sellos_pct,
                    "impuesto_cheque_pct": impuesto_cheque_pct,
                    "base_impuesto_cheque": base_impuesto,
                    "dias_gracia": int(dias_gracia),
                    "observaciones": observaciones.strip(),
                }
            )
            refrescar()
            st.success(f"Cheque {numero.strip()} guardado.")
            st.rerun()


# =============================================================================
# Cartera
# =============================================================================

with tab_cartera:
    if df.empty:
        st.info("No hay cheques cargados.")
    else:
        f1, f2, f3 = st.columns(3)
        estados_sel = f1.multiselect(
            "Estado", list(ETIQUETAS_ESTADO), default=["en_cartera", "descontado"],
            format_func=ETIQUETAS_ESTADO.get,
        )
        financieras = sorted(x for x in df["financiera"].unique() if x)
        fin_sel = f2.multiselect("Financiera", financieras, default=financieras)
        bancos_disp = sorted(x for x in df["banco"].unique() if x)
        banco_sel = f3.multiselect("Banco", bancos_disp, default=bancos_disp)

        filtrado = df[
            df["estado"].isin(estados_sel or list(ETIQUETAS_ESTADO))
            & (df["financiera"].isin(fin_sel) | (df["financiera"] == ""))
            & df["banco"].isin(banco_sel or bancos_disp)
        ]

        if filtrado.empty:
            st.write("Ningún cheque coincide con los filtros.")
        else:
            columnas = [
                "numero", "banco", "librador", "importe", "fecha_descuento",
                "fecha_vencimiento", "dias_para_vencer", "tna", "financiera", "lote",
                "estado",
            ]
            opcionales = ["costo_total", "neto_acreditado", "tna_efectiva", "tea_efectiva"]
            columnas += [c for c in opcionales if c in filtrado.columns]

            vista = filtrado[columnas].assign(
                estado=filtrado["estado"].map(ETIQUETAS_ESTADO).fillna(filtrado["estado"])
            ).rename(
                columns={
                    "numero": "Cheque", "banco": "Banco", "librador": "Librador",
                    "importe": "Importe", "fecha_descuento": "Descuento",
                    "fecha_vencimiento": "Vencimiento", "dias_para_vencer": "Faltan",
                    "tna": "TNA %", "financiera": "Financiera", "lote": "Lote",
                    "estado": "Estado", "costo_total": "Costo", "neto_acreditado": "Neto",
                    "tna_efectiva": "TNA efec. %", "tea_efectiva": "TEA %",
                }
            )
            tabla(
                vista,
                columnas_pesos=["Importe", "Costo", "Neto"],
                columnas_pct=["TNA %", "TNA efec. %", "TEA %"],
                column_config={
                    "Descuento": st.column_config.DateColumn(format="DD/MM/YYYY"),
                    "Vencimiento": st.column_config.DateColumn(format="DD/MM/YYYY"),
                },
            )

            st.download_button(
                "⬇️ Exportar a CSV",
                filtrado.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"cheques_{date.today().isoformat()}.csv",
                mime="text/csv",
            )

        st.divider()
        st.subheader("Actualizar un cheque")
        # Los ids son texto: SQLite usa enteros y Firestore claves alfanuméricas.
        ids = [str(i) for i in df["id"].tolist()]
        etiquetas = {
            str(r["id"]): f"{r['numero']} · {r['banco']} · {pesos(r['importe'])} "
                          f"· vence {r['fecha_vencimiento'].strftime('%d/%m/%Y')}"
            for _, r in df.iterrows()
        }
        elegido = st.selectbox(
            "Cheque", ids, format_func=lambda i: etiquetas[i], key="sel_cheque"
        )
        fila = df[df["id"].astype(str) == elegido].iloc[0]

        c1, c2, c3 = st.columns([2, 2, 1])
        nuevo_estado = c1.selectbox(
            "Nuevo estado", list(ETIQUETAS_ESTADO), format_func=ETIQUETAS_ESTADO.get,
            index=list(ETIQUETAS_ESTADO).index(fila["estado"]), key="upd_estado",
        )
        fecha_cobro = c2.date_input(
            "Fecha de cobro", value=fila["fecha_cobro"], format="DD/MM/YYYY", key="upd_cobro"
        )
        c3.write("")
        if c3.button("Actualizar", width="stretch"):
            db.actualizar_cheque(
                elegido, {"estado": nuevo_estado, "fecha_cobro": fecha_cobro}
            )
            refrescar()
            st.success("Cheque actualizado.")
            st.rerun()

        with st.expander("🗑️ Borrar este cheque"):
            st.write(f"Vas a borrar: {etiquetas[elegido]}")
            if st.checkbox("Confirmo que quiero borrarlo", key="conf_borrar"):
                if st.button("Borrar definitivamente"):
                    db.borrar_cheque(elegido)
                    refrescar()
                    st.success("Cheque borrado.")
                    st.rerun()


# =============================================================================
# Costo financiero
# =============================================================================

with tab_costo:
    descontados = (
        df[df["estado"].isin(["descontado", "cobrado"])] if not df.empty else pd.DataFrame()
    )
    if descontados.empty or "costo_total" not in descontados.columns:
        st.info("Cargá cheques descontados para ver el costo financiero acumulado.")
    else:
        validos = descontados.dropna(subset=["costo_total"])

        c1, c2 = st.columns(2)
        desde = c1.date_input(
            "Desde", value=date.today() - timedelta(days=365), format="DD/MM/YYYY", key="cf_desde"
        )
        hasta = c2.date_input("Hasta", value=date.today(), format="DD/MM/YYYY", key="cf_hasta")
        validos = validos[
            validos["fecha_descuento"].apply(lambda f: bool(f) and desde <= f <= hasta)
        ]

        if validos.empty:
            st.write("No hay operaciones en ese rango.")
        else:
            campos = list(calculos.ResultadoDescuento.__dataclass_fields__)
            resultados = [
                calculos.ResultadoDescuento(**{campo: r[campo] for campo in campos})
                for _, r in validos.iterrows()
            ]
            total = resumir(resultados, base_dias=int(validos["base_dias"].iloc[0]))

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Cheques descontados", total.cantidad)
            m2.metric("Valor nominal", pesos(total.valor_nominal))
            m3.metric("Neto recibido", pesos(total.neto_acreditado))
            m4.metric("Costo financiero", pesos(total.costo_total))
            m4.caption(f"{porcentaje(total.costo_pct_nominal)} del nominal")

            m1, m2, m3 = st.columns(3)
            m1.metric("TNA efectiva ponderada", porcentaje(total.tna_efectiva))
            m2.metric("TEM ponderada", porcentaje(total.tem_efectiva))
            m3.metric("Plazo promedio", f"{total.plazo_promedio:.0f} días")

            st.subheader("En qué se te va el costo")
            componentes = pd.DataFrame(
                [
                    {"Concepto": "Interés", "Importe": total.interes},
                    {"Concepto": "IVA sobre interés", "Importe": total.iva_interes},
                    {"Concepto": "Impuesto al cheque", "Importe": total.impuesto_cheque},
                    {"Concepto": "Comisión", "Importe": total.comision},
                    {"Concepto": "IVA sobre comisión", "Importe": total.iva_comision},
                    {"Concepto": "Sellos", "Importe": total.sellos},
                    {"Concepto": "Gastos administrativos", "Importe": total.gastos_fijos},
                ]
            )
            componentes = componentes[componentes["Importe"] > 0]
            grafico_comp = (
                alt.Chart(componentes)
                .mark_bar(color=AZUL, cornerRadiusTopRight=4, cornerRadiusBottomRight=4, size=18)
                .encode(
                    x=alt.X("Importe:Q", title="Costo acumulado ($)"),
                    y=alt.Y(
                        "Concepto:N", sort="-x", title=None,
                        axis=alt.Axis(labelLimit=220),
                    ),
                    tooltip=[
                        alt.Tooltip("Concepto:N"),
                        alt.Tooltip("Importe:Q", format=",.2f"),
                    ],
                )
                .properties(height=max(160, 34 * len(componentes)))
            )
            st.altair_chart(grafico_comp, width="stretch")

            st.subheader("Costo por mes de operación")
            mensual = (
                validos.assign(
                    mes=pd.to_datetime(validos["fecha_descuento"])
                    .dt.to_period("M")
                    .apply(lambda p: p.start_time.date())
                )
                .groupby("mes", as_index=False)
                .agg(costo=("costo_total", "sum"), nominal=("valor_nominal", "sum"))
            )
            grafico_mes = (
                alt.Chart(mensual)
                .mark_bar(color=AZUL, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=22)
                .encode(
                    x=alt.X(
                        "mes:T", title="Mes",
                        axis=alt.Axis(format="%m/%Y", labelAngle=0, tickCount="month"),
                    ),
                    y=alt.Y("costo:Q", title="Costo financiero ($)"),
                    tooltip=[
                        alt.Tooltip("mes:T", title="Mes", format="%m/%Y"),
                        alt.Tooltip("costo:Q", title="Costo", format=",.2f"),
                        alt.Tooltip("nominal:Q", title="Nominal descontado", format=",.2f"),
                    ],
                )
                .properties(height=220)
            )
            st.altair_chart(grafico_mes, width="stretch")

            st.subheader("Por financiera")
            por_fin = (
                validos.groupby("financiera")
                .agg(
                    cheques=("numero", "count"),
                    nominal=("valor_nominal", "sum"),
                    costo=("costo_total", "sum"),
                    neto=("neto_acreditado", "sum"),
                    tna_prom=("tna_efectiva", "mean"),
                    plazo_prom=("dias_efectivos", "mean"),
                )
                .reset_index()
                .rename(
                    columns={
                        "financiera": "Financiera", "cheques": "Cheques",
                        "nominal": "Nominal", "costo": "Costo", "neto": "Neto",
                        "tna_prom": "TNA efec. prom. %", "plazo_prom": "Plazo prom. (días)",
                    }
                )
                .sort_values("Costo", ascending=False)
            )
            por_fin["Plazo prom. (días)"] = por_fin["Plazo prom. (días)"].round(0).astype(int)
            tabla(
                por_fin,
                columnas_pesos=["Nominal", "Costo", "Neto"],
                columnas_pct=["TNA efec. prom. %"],
            )

            con_lote = validos[validos["lote"].str.strip() != ""]
            if not con_lote.empty:
                st.subheader("Por lote / operación")
                por_lote = (
                    con_lote.groupby("lote")
                    .agg(
                        cheques=("numero", "count"),
                        nominal=("valor_nominal", "sum"),
                        costo=("costo_total", "sum"),
                        neto=("neto_acreditado", "sum"),
                    )
                    .reset_index()
                )
                por_lote["costo %"] = por_lote["costo"] / por_lote["nominal"] * 100
                tabla(
                    por_lote.rename(
                        columns={
                            "lote": "Lote", "cheques": "Cheques", "nominal": "Nominal",
                            "costo": "Costo", "neto": "Neto", "costo %": "Costo % s/ nominal",
                        }
                    ),
                    columnas_pesos=["Nominal", "Costo", "Neto"],
                    columnas_pct=["Costo % s/ nominal"],
                )


# =============================================================================
# Comparador
# =============================================================================

with tab_comparador:
    st.subheader("Comparar ofertas de financieras")
    st.caption(
        "Mismo cheque, distintas condiciones: cuál te deja más plata en la mano. "
        "Ordena por TNA efectiva, que es el costo real de la operación."
    )

    c1, c2, c3 = st.columns(3)
    imp_sim = c1.number_input(
        "Importe del cheque", min_value=0.0, value=1_000_000.0, step=100_000.0,
        format="%.2f", key="sim_importe",
    )
    desc_sim = c2.date_input(
        "Fecha de descuento", value=date.today(), format="DD/MM/YYYY", key="sim_desc"
    )
    venc_sim = c3.date_input(
        "Vencimiento", value=date.today() + timedelta(days=60), format="DD/MM/YYYY",
        key="sim_venc",
    )

    base = pd.DataFrame(
        [
            {"Financiera": "Opción A", "TNA %": float(defaults["tna"]),
             "Comisión %": 0.0, "Gastos $": 0.0,
             "Impuesto cheque %": float(defaults["impuesto_cheque_pct"]),
             "Días gracia": 0},
            {"Financiera": "Opción B", "TNA %": float(defaults["tna"]) + 6,
             "Comisión %": 0.0, "Gastos $": 0.0, "Impuesto cheque %": 2.5, "Días gracia": 0},
        ]
    )
    ofertas = st.data_editor(
        base, num_rows="dynamic", hide_index=True, width="stretch", key="sim_ofertas"
    )

    filas_sim = []
    for _, oferta in ofertas.iterrows():
        if not str(oferta["Financiera"] or "").strip() or imp_sim <= 0:
            continue
        try:
            r = calcular_descuento(
                imp_sim, desc_sim, venc_sim,
                ParametrosDescuento(
                    tna=float(oferta["TNA %"] or 0),
                    metodo=str(defaults["metodo"]),
                    base_dias=int(defaults["base_dias"]),
                    iva_interes_pct=float(defaults["iva_interes_pct"]),
                    comision_pct=float(oferta["Comisión %"] or 0),
                    iva_comision_pct=float(defaults["iva_comision_pct"]),
                    gastos_fijos=float(oferta["Gastos $"] or 0),
                    sellos_pct=float(defaults["sellos_pct"]),
                    impuesto_cheque_pct=float(oferta["Impuesto cheque %"] or 0),
                    base_impuesto_cheque=str(defaults["base_impuesto_cheque"]),
                    dias_gracia=int(oferta["Días gracia"] or 0),
                ),
            )
        except ValueError as exc:
            st.warning(f"{oferta['Financiera']}: {exc}")
            continue
        filas_sim.append(
            {
                "Financiera": oferta["Financiera"],
                "Días": r.dias_efectivos,
                "Costo total": r.costo_total,
                "Neto que recibís": r.neto_acreditado,
                "Costo % s/ nominal": r.costo_pct_nominal,
                "TNA efectiva %": r.tna_efectiva,
                "TEM %": r.tem_efectiva,
                "TEA %": r.tea_efectiva,
            }
        )

    if filas_sim:
        comparativa = pd.DataFrame(filas_sim).sort_values("TNA efectiva %")
        mejor = comparativa.iloc[0]
        peor = comparativa.iloc[-1]
        st.success(
            f"**{mejor['Financiera']}** es la más conveniente: te deja "
            f"{pesos_md(mejor['Neto que recibís'])} "
            f"({porcentaje(mejor['TNA efectiva %'])} de TNA efectiva)."
            + (
                f" Son {pesos_md(mejor['Neto que recibís'] - peor['Neto que recibís'])} "
                f"más que con {peor['Financiera']}."
                if len(comparativa) > 1
                else ""
            )
        )
        tabla(
            comparativa,
            columnas_pesos=["Costo total", "Neto que recibís"],
            columnas_pct=["Costo % s/ nominal", "TNA efectiva %", "TEM %", "TEA %"],
        )

    st.divider()
    st.subheader("Sacar la tasa de una liquidación que ya te hicieron")
    st.caption("Si solo tenés el papel: valor nominal, lo que te acreditaron y el plazo.")
    c1, c2, c3 = st.columns(3)
    vn_liq = c1.number_input(
        "Valor nominal", min_value=0.0, value=1_000_000.0, step=100_000.0,
        format="%.2f", key="liq_vn",
    )
    neto_liq = c2.number_input(
        "Neto acreditado", min_value=0.0, value=900_000.0, step=10_000.0,
        format="%.2f", key="liq_neto",
    )
    dias_liq = c3.number_input("Días de plazo", min_value=1, value=60, step=1, key="liq_dias")
    if vn_liq > 0 and neto_liq > 0:
        try:
            implicita = calculos.tasa_implicita(vn_liq, neto_liq, int(dias_liq))
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Costo", pesos(implicita["costo_total"]))
            m1.caption(f"{porcentaje(implicita['costo_pct_nominal'])} del nominal")
            m2.metric("TNA efectiva", porcentaje(implicita["tna_efectiva"]))
            m3.metric("TEM", porcentaje(implicita["tem_efectiva"]))
            m4.metric("TEA", porcentaje(implicita["tea_efectiva"]))
        except ValueError as exc:
            st.warning(str(exc))


# =============================================================================
# Configuración
# =============================================================================

with tab_config:
    st.subheader("Valores por defecto")
    st.caption("Lo que se precarga cada vez que cargás un cheque nuevo.")

    c1, c2, c3 = st.columns(3)
    d_financiera = c1.text_input("Financiera habitual", value=str(defaults["financiera"]))
    d_tna = c2.number_input(
        "TNA (%)", min_value=0.0, max_value=500.0, value=float(defaults["tna"]), step=1.0
    )
    d_metodo = c3.selectbox(
        "Método", list(ETIQUETAS_METODO), format_func=ETIQUETAS_METODO.get,
        index=list(ETIQUETAS_METODO).index(str(defaults["metodo"])),
    )

    c1, c2, c3, c4 = st.columns(4)
    d_base_dias = c1.selectbox(
        "Base de días", [365, 360], index=0 if int(defaults["base_dias"]) == 365 else 1
    )
    d_imp = c2.number_input(
        "Impuesto al cheque (%)", min_value=0.0, max_value=10.0,
        value=float(defaults["impuesto_cheque_pct"]), step=0.1,
    )
    d_base_imp = c3.selectbox(
        "Base del impuesto", list(ETIQUETAS_BASE_IMPUESTO),
        format_func=ETIQUETAS_BASE_IMPUESTO.get,
        index=list(ETIQUETAS_BASE_IMPUESTO).index(str(defaults["base_impuesto_cheque"])),
    )
    d_gracia = c4.number_input(
        "Días de gracia", min_value=0, max_value=60, value=int(defaults["dias_gracia"]), step=1
    )

    c1, c2, c3, c4 = st.columns(4)
    d_iva_int = c1.number_input(
        "IVA interés (%)", min_value=0.0, max_value=50.0,
        value=float(defaults["iva_interes_pct"]), step=0.5,
    )
    d_comision = c2.number_input(
        "Comisión (%)", min_value=0.0, max_value=50.0,
        value=float(defaults["comision_pct"]), step=0.1,
    )
    d_iva_com = c3.number_input(
        "IVA comisión (%)", min_value=0.0, max_value=50.0,
        value=float(defaults["iva_comision_pct"]), step=0.5,
    )
    d_sellos = c4.number_input(
        "Sellos (%)", min_value=0.0, max_value=10.0,
        value=float(defaults["sellos_pct"]), step=0.1,
    )

    c1, c2 = st.columns(2)
    d_gastos = c1.number_input(
        "Gastos fijos ($)", min_value=0.0, value=float(defaults["gastos_fijos"]), step=100.0
    )
    d_alerta = c2.number_input(
        "Avisar vencimientos con (días) de anticipación", min_value=1, max_value=90,
        value=int(defaults["dias_alerta"]), step=1,
    )

    if st.button("Guardar configuración", type="primary"):
        db.guardar_config(
            {
                "financiera": d_financiera,
                "tna": d_tna,
                "metodo": d_metodo,
                "base_dias": d_base_dias,
                "iva_interes_pct": d_iva_int,
                "comision_pct": d_comision,
                "iva_comision_pct": d_iva_com,
                "gastos_fijos": d_gastos,
                "sellos_pct": d_sellos,
                "impuesto_cheque_pct": d_imp,
                "base_impuesto_cheque": d_base_imp,
                "dias_gracia": d_gracia,
                "dias_alerta": d_alerta,
            }
        )
        st.success("Configuración guardada.")
        st.rerun()

    st.divider()
    with st.expander("📖 Cómo se calcula el costo"):
        st.markdown(
            f"""
**Plazo**: días corridos entre la fecha de descuento y el vencimiento, más los días
de gracia que cobre la financiera.

**Interés (método directo)** — el que usan las financieras:

`interés = valor nominal × TNA / 100 × días / base`

**Interés (método racional)** — sobre el capital realmente entregado:

`interés = valor nominal − valor nominal / (1 + TNA / 100 × días / base)`

**Impuesto al cheque**: {calculos.IMPUESTO_CHEQUE_FINANCIERA} % cuando el cheque se
negocia fuera de la cuenta corriente (financiera o cobro por ventanilla).
Si en cambio se deposita y se debita de la cuenta, el impuesto a los débitos y
créditos es {calculos.IDC_BANCARIO} % ({calculos.IDC_BANCARIO / 2} % de débito +
{calculos.IDC_BANCARIO / 2} % de crédito).

**IVA**: {calculos.IVA_GENERAL} % sobre los intereses y sobre las comisiones.

**Neto que recibís** = valor nominal − interés − IVA − impuesto al cheque − sellos
− comisión − gastos.

**Costo financiero total**: se mide sobre la plata que efectivamente entra, no
sobre el nominal.

- `TNA efectiva = costo / neto × base / días × 100`
- `TEA = ((nominal / neto) ^ (base / días) − 1) × 100`
- `TEM = ((nominal / neto) ^ (30 / días) − 1) × 100`

Las alícuotas son las de plaza y quedan editables porque cambian según
jurisdicción, tipo de operación y lo que negocies con cada financiera.
Verificá siempre contra la liquidación que te entreguen.
"""
        )

    st.divider()
    st.caption(f"Almacenamiento: {db.descripcion}")
    if not auth.login_configurado():
        st.caption(
            "Login desactivado: la app está corriendo en modo local. "
            "En la nube se activa solo al configurar los secrets."
        )

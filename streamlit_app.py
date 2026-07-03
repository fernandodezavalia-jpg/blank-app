import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).parent / "negocio.db"

st.set_page_config(page_title="Mi Negocio", page_icon="🏪", layout="wide")


# ---------- Base de datos ----------
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                precio REAL NOT NULL DEFAULT 0,
                costo REAL NOT NULL DEFAULT 0,
                stock INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                telefono TEXT,
                email TEXT,
                notas TEXT
            );
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                producto_id INTEGER NOT NULL REFERENCES productos(id),
                cliente_id INTEGER REFERENCES clientes(id),
                cantidad INTEGER NOT NULL,
                total REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS gastos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                descripcion TEXT NOT NULL,
                categoria TEXT,
                monto REAL NOT NULL
            );
            """
        )


def query_df(sql, params=()):
    with get_conn() as conn:
        return pd.read_sql_query(sql, conn, params=params)


init_db()


# ---------- Páginas ----------
def pagina_resumen():
    st.title("🏪 Panel de mi negocio")

    ventas = query_df("SELECT fecha, total FROM ventas")
    gastos = query_df("SELECT fecha, monto FROM gastos")

    total_ventas = ventas["total"].sum() if not ventas.empty else 0.0
    total_gastos = gastos["monto"].sum() if not gastos.empty else 0.0

    hoy = date.today().isoformat()
    ventas_hoy = ventas.loc[ventas["fecha"] == hoy, "total"].sum() if not ventas.empty else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Ventas totales", f"${total_ventas:,.2f}")
    c2.metric("Gastos totales", f"${total_gastos:,.2f}")
    c3.metric("Ganancia", f"${total_ventas - total_gastos:,.2f}")
    c4.metric("Ventas de hoy", f"${ventas_hoy:,.2f}")

    st.divider()

    col_izq, col_der = st.columns(2)

    with col_izq:
        st.subheader("Ventas por día")
        if ventas.empty:
            st.info("Todavía no registraste ventas. Cargalas en la sección **Ventas**.")
        else:
            por_dia = ventas.groupby("fecha")["total"].sum()
            st.bar_chart(por_dia)

    with col_der:
        st.subheader("Productos con poco stock")
        bajos = query_df("SELECT nombre, stock FROM productos WHERE stock <= 5 ORDER BY stock")
        if bajos.empty:
            st.success("Ningún producto con stock bajo (5 o menos).")
        else:
            st.dataframe(bajos, use_container_width=True, hide_index=True)


def pagina_ventas():
    st.title("🧾 Ventas")

    productos = query_df("SELECT id, nombre, precio, stock FROM productos")
    clientes = query_df("SELECT id, nombre FROM clientes")

    if productos.empty:
        st.warning("Primero cargá al menos un producto en la sección **Productos**.")
        return

    with st.form("nueva_venta", clear_on_submit=True):
        st.subheader("Registrar venta")
        col1, col2, col3 = st.columns(3)
        with col1:
            prod_nombre = st.selectbox("Producto", productos["nombre"])
        with col2:
            cantidad = st.number_input("Cantidad", min_value=1, value=1, step=1)
        with col3:
            opciones_cliente = ["(sin cliente)"] + clientes["nombre"].tolist()
            cliente_nombre = st.selectbox("Cliente", opciones_cliente)
        fecha = st.date_input("Fecha", value=date.today())

        if st.form_submit_button("Guardar venta", type="primary"):
            prod = productos.loc[productos["nombre"] == prod_nombre].iloc[0]
            if cantidad > prod["stock"]:
                st.error(f"Stock insuficiente: quedan {int(prod['stock'])} unidades de {prod_nombre}.")
            else:
                cliente_id = None
                if cliente_nombre != "(sin cliente)":
                    cliente_id = int(clientes.loc[clientes["nombre"] == cliente_nombre, "id"].iloc[0])
                total = float(prod["precio"]) * cantidad
                with get_conn() as conn:
                    conn.execute(
                        "INSERT INTO ventas (fecha, producto_id, cliente_id, cantidad, total) VALUES (?, ?, ?, ?, ?)",
                        (fecha.isoformat(), int(prod["id"]), cliente_id, int(cantidad), total),
                    )
                    conn.execute(
                        "UPDATE productos SET stock = stock - ? WHERE id = ?",
                        (int(cantidad), int(prod["id"])),
                    )
                st.success(f"Venta registrada: {cantidad} × {prod_nombre} = ${total:,.2f}")
                st.rerun()

    st.divider()
    st.subheader("Historial de ventas")
    historial = query_df(
        """
        SELECT v.fecha AS Fecha, p.nombre AS Producto, v.cantidad AS Cantidad,
               COALESCE(c.nombre, '-') AS Cliente, v.total AS Total
        FROM ventas v
        JOIN productos p ON p.id = v.producto_id
        LEFT JOIN clientes c ON c.id = v.cliente_id
        ORDER BY v.fecha DESC, v.id DESC
        """
    )
    if historial.empty:
        st.info("Todavía no hay ventas registradas.")
    else:
        st.dataframe(historial, use_container_width=True, hide_index=True)


def pagina_productos():
    st.title("📦 Productos e inventario")

    with st.form("nuevo_producto", clear_on_submit=True):
        st.subheader("Agregar producto")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            nombre = st.text_input("Nombre")
        with col2:
            precio = st.number_input("Precio de venta", min_value=0.0, step=100.0)
        with col3:
            costo = st.number_input("Costo", min_value=0.0, step=100.0)
        with col4:
            stock = st.number_input("Stock inicial", min_value=0, step=1)

        if st.form_submit_button("Agregar", type="primary"):
            if not nombre.strip():
                st.error("El nombre del producto no puede estar vacío.")
            else:
                with get_conn() as conn:
                    conn.execute(
                        "INSERT INTO productos (nombre, precio, costo, stock) VALUES (?, ?, ?, ?)",
                        (nombre.strip(), precio, costo, stock),
                    )
                st.success(f"Producto «{nombre.strip()}» agregado.")
                st.rerun()

    st.divider()
    st.subheader("Inventario")
    productos = query_df(
        "SELECT id, nombre, precio, costo, stock FROM productos ORDER BY nombre"
    )
    if productos.empty:
        st.info("Todavía no hay productos cargados.")
        return

    editado = st.data_editor(
        productos,
        use_container_width=True,
        hide_index=True,
        disabled=["id"],
        column_config={
            "id": st.column_config.NumberColumn("ID"),
            "nombre": st.column_config.TextColumn("Nombre", required=True),
            "precio": st.column_config.NumberColumn("Precio", min_value=0.0, format="$%.2f"),
            "costo": st.column_config.NumberColumn("Costo", min_value=0.0, format="$%.2f"),
            "stock": st.column_config.NumberColumn("Stock", min_value=0, step=1),
        },
        key="editor_productos",
    )
    if st.button("Guardar cambios de inventario"):
        with get_conn() as conn:
            for _, fila in editado.iterrows():
                conn.execute(
                    "UPDATE productos SET nombre = ?, precio = ?, costo = ?, stock = ? WHERE id = ?",
                    (fila["nombre"], fila["precio"], fila["costo"], int(fila["stock"]), int(fila["id"])),
                )
        st.success("Inventario actualizado.")
        st.rerun()


def pagina_clientes():
    st.title("👥 Clientes")

    with st.form("nuevo_cliente", clear_on_submit=True):
        st.subheader("Agregar cliente")
        col1, col2, col3 = st.columns(3)
        with col1:
            nombre = st.text_input("Nombre")
        with col2:
            telefono = st.text_input("Teléfono")
        with col3:
            email = st.text_input("Email")
        notas = st.text_area("Notas", height=68)

        if st.form_submit_button("Agregar", type="primary"):
            if not nombre.strip():
                st.error("El nombre del cliente no puede estar vacío.")
            else:
                with get_conn() as conn:
                    conn.execute(
                        "INSERT INTO clientes (nombre, telefono, email, notas) VALUES (?, ?, ?, ?)",
                        (nombre.strip(), telefono, email, notas),
                    )
                st.success(f"Cliente «{nombre.strip()}» agregado.")
                st.rerun()

    st.divider()
    st.subheader("Lista de clientes")
    clientes = query_df(
        """
        SELECT c.nombre AS Nombre, c.telefono AS 'Teléfono', c.email AS Email,
               COUNT(v.id) AS Compras, COALESCE(SUM(v.total), 0) AS 'Total comprado'
        FROM clientes c
        LEFT JOIN ventas v ON v.cliente_id = c.id
        GROUP BY c.id
        ORDER BY c.nombre
        """
    )
    if clientes.empty:
        st.info("Todavía no hay clientes cargados.")
    else:
        st.dataframe(clientes, use_container_width=True, hide_index=True)


def pagina_gastos():
    st.title("💸 Gastos")

    with st.form("nuevo_gasto", clear_on_submit=True):
        st.subheader("Registrar gasto")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            descripcion = st.text_input("Descripción")
        with col2:
            categoria = st.selectbox(
                "Categoría",
                ["Mercadería", "Alquiler", "Servicios", "Sueldos", "Impuestos", "Otros"],
            )
        with col3:
            monto = st.number_input("Monto", min_value=0.0, step=100.0)
        with col4:
            fecha = st.date_input("Fecha", value=date.today())

        if st.form_submit_button("Guardar gasto", type="primary"):
            if not descripcion.strip():
                st.error("La descripción no puede estar vacía.")
            elif monto <= 0:
                st.error("El monto debe ser mayor a cero.")
            else:
                with get_conn() as conn:
                    conn.execute(
                        "INSERT INTO gastos (fecha, descripcion, categoria, monto) VALUES (?, ?, ?, ?)",
                        (fecha.isoformat(), descripcion.strip(), categoria, monto),
                    )
                st.success("Gasto registrado.")
                st.rerun()

    st.divider()
    st.subheader("Historial de gastos")
    gastos = query_df(
        """
        SELECT fecha AS Fecha, descripcion AS 'Descripción', categoria AS 'Categoría', monto AS Monto
        FROM gastos ORDER BY fecha DESC, id DESC
        """
    )
    if gastos.empty:
        st.info("Todavía no hay gastos registrados.")
    else:
        st.dataframe(gastos, use_container_width=True, hide_index=True)
        st.subheader("Gastos por categoría")
        st.bar_chart(gastos.groupby("Categoría")["Monto"].sum())


paginas = {
    "📊 Resumen": pagina_resumen,
    "🧾 Ventas": pagina_ventas,
    "📦 Productos": pagina_productos,
    "👥 Clientes": pagina_clientes,
    "💸 Gastos": pagina_gastos,
}

seleccion = st.sidebar.radio("Secciones", list(paginas.keys()))
paginas[seleccion]()

# 🏪 Mi Negocio — app de gestión para pequeños negocios

Una app hecha con [Streamlit](https://streamlit.io) para administrar un negocio pequeño:

- **📊 Resumen**: ventas totales, gastos, ganancia y productos con poco stock.
- **🧾 Ventas**: registrá ventas (descuenta stock automáticamente) y mirá el historial.
- **📦 Productos**: cargá productos con precio, costo y stock; editá el inventario en la tabla.
- **👥 Clientes**: agenda de clientes con historial de compras.
- **💸 Gastos**: registrá gastos por categoría y mirá en qué se va la plata.

Los datos se guardan en una base SQLite local (`negocio.db`).

### Cómo ejecutarla en tu máquina

1. Instalá las dependencias

   ```
   $ pip install -r requirements.txt
   ```

2. Ejecutá la app

   ```
   $ streamlit run streamlit_app.py
   ```

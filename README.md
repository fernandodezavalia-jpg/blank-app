# 🧾 Descuento de cheques

Agenda de vencimientos y calculadora del costo financiero real de descontar
cheques en financieras.

## Qué hace

- **Agenda**: qué vence, cuándo y por cuánto. Semáforo de vencidos / por vencer,
  calendario del mes e importe que vence por semana.
- **Carga de cheques**: número, banco, librador, importe, emisión, entrega,
  descuento y vencimiento, con la liquidación calculándose en vivo mientras cargás.
- **Cartera**: todos los cheques filtrables por estado, financiera y banco, con
  exportación a CSV.
- **Costo financiero**: cuánto te costó en total, desagregado por concepto, por mes,
  por financiera y por lote de operación.
- **Comparador**: mismo cheque contra varias ofertas, ordenado por TNA efectiva.
  También saca la tasa implícita de una liquidación que ya te hicieron.

## Cómo se calcula

**Plazo**: días corridos entre la fecha de descuento y el vencimiento, más los días
de gracia que cobre la financiera.

**Interés** — método directo, el que usan las financieras:

```
interés = valor nominal × TNA / 100 × días / base
```

Método racional (sobre el capital realmente entregado):

```
interés = valor nominal − valor nominal / (1 + TNA / 100 × días / base)
```

**Impuesto al cheque**: 2,5 % cuando el cheque se negocia fuera de la cuenta
corriente (financiera o cobro por ventanilla). Si en cambio se deposita y se debita
de la cuenta, el impuesto a los débitos y créditos es 1,2 % (0,6 % de débito + 0,6 %
de crédito). Aplicable sobre el valor nominal o sobre el neto, a elección.

**IVA**: 21 % sobre los intereses y sobre las comisiones.

**Neto que recibís** = valor nominal − interés − IVA − impuesto al cheque − sellos −
comisión − gastos.

**Costo financiero total**, medido sobre la plata que efectivamente entra:

```
TNA efectiva = costo / neto × base / días × 100
TEA          = ((nominal / neto) ^ (base / días) − 1) × 100
TEM          = ((nominal / neto) ^ (30 / días) − 1) × 100
```

Todas las alícuotas son editables desde **Configuración**, porque cambian según
jurisdicción, tipo de operación y lo que se negocie con cada financiera. Conviene
verificar contra la liquidación que entregue la financiera.

## Cómo correrlo

1. Instalar las dependencias:

   ```
   pip install -r requirements.txt
   ```

2. Levantar la app:

   ```
   streamlit run streamlit_app.py
   ```

Los datos se guardan en SQLite, en `datos/cheques.db`. Se puede cambiar esa ruta con
la variable de entorno `CHEQUES_DB`.

## Tests

```
pytest
```

## Estructura

| Archivo | Qué hay |
|---|---|
| `streamlit_app.py` | La interfaz: las seis pestañas |
| `cheques/calculos.py` | El motor de cálculo (funciones puras, sin UI ni base de datos) |
| `cheques/db.py` | Persistencia en SQLite |
| `cheques/referencias.py` | Bancos, etiquetas y paleta |
| `tests/` | Tests del cálculo, de la persistencia y smoke test de la app |

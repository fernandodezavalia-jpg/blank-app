# 🧭 Copensador Estratégico

Capa analítica + dashboard sobre las planillas de Google Sheets del negocio.
Tiene dos modos de uso:

1. **Con Claude (sesión de Claude Code)**: Claude lee las planillas directo de
   Google Drive, actualiza los datos, corre la capa analítica y ayuda a pensar
   decisiones estratégicas. El protocolo está en `CLAUDE.md`.
2. **Dashboard Streamlit**: visualización permanente de posición de caja,
   flujo semanal, costos por categoría, ingresos por cliente y alertas.

## Estructura

```
copensador/
  sources.yaml   # registro de planillas fuente (se agregan acá)
  config.py      # carga del registro
  parsers.py     # un parser por tipo de planilla
  analytics.py   # KPIs, series y alertas
  live.py        # lectura en vivo desde Google Sheets (service account)
data/raw/        # snapshots .xlsx de las planillas (los actualiza Claude)
streamlit_app.py # dashboard
```

## Correr el dashboard

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Sin configurar nada, la app usa los **snapshots commiteados** en `data/raw/`
(actualizados por Claude en cada sesión de trabajo).

### Modo en vivo (opcional)

Para que el dashboard lea las planillas de Google Sheets en tiempo real:

1. En Google Cloud Console creá un proyecto, habilitá la **Google Drive API**
   y creá una **service account** con una clave JSON.
2. Compartí cada planilla (o la carpeta) con el email de la service account
   (permiso de lectura).
3. En Streamlit (local: `.streamlit/secrets.toml`; en Streamlit Cloud:
   Settings → Secrets) cargá la clave:

```toml
[gcp_service_account]
type = "service_account"
project_id = "..."
private_key_id = "..."
private_key = "..."
client_email = "...@....iam.gserviceaccount.com"
# ... resto de campos del JSON
```

Con las credenciales presentes, la app exporta cada planilla al vuelo
(caché de 10 minutos) en lugar de usar los snapshots.

> ⚠️ `data/raw/` contiene datos financieros reales: mantené este repositorio
> **privado**.

"""Lectura en vivo desde Google Sheets (para la app Streamlit).

Usa una service account de Google (st.secrets["gcp_service_account"]) para
exportar la planilla como .xlsx y reutiliza los mismos parsers que los
snapshots. Si no hay credenciales, la app cae al snapshot commiteado en data/.
"""
import tempfile
from pathlib import Path

EXPORT_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


def fetch_snapshot(file_id: str, creds_info: dict) -> Path:
    """Exporta la planilla `file_id` a un .xlsx temporal y devuelve la ruta."""
    import requests
    from google.auth.transport.requests import Request
    from google.oauth2.service_account import Credentials

    creds = Credentials.from_service_account_info(creds_info, scopes=SCOPES)
    creds.refresh(Request())

    url = f"https://www.googleapis.com/drive/v3/files/{file_id}/export"
    resp = requests.get(
        url,
        params={"mimeType": EXPORT_MIME},
        headers={"Authorization": f"Bearer {creds.token}"},
        timeout=60,
    )
    resp.raise_for_status()

    tmp = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False)
    tmp.write(resp.content)
    tmp.close()
    return Path(tmp.name)

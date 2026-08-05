"""Login con cuenta de Google y lista de cuentas autorizadas.

Usa el login OIDC nativo de Streamlit (`st.login`). Si no hay una sección `[auth]`
configurada en los secrets — el caso típico cuando corrés la app en tu máquina —
el login se saltea y entrás directo.
"""

from __future__ import annotations

import streamlit as st


def _hay_seccion(nombre: str) -> bool:
    try:
        return nombre in st.secrets
    except (FileNotFoundError, AttributeError):
        return False


def login_configurado() -> bool:
    return _hay_seccion("auth")


def emails_autorizados() -> list[str]:
    """Cuentas de Google que pueden entrar. Vacío = cualquiera con cuenta de Google."""
    if not _hay_seccion("acceso"):
        return []
    crudo = st.secrets["acceso"].get("emails", [])
    if isinstance(crudo, str):
        crudo = [parte.strip() for parte in crudo.split(",")]
    return [str(e).strip().lower() for e in crudo if str(e).strip()]


def esta_autorizado(email: str | None, autorizados: list[str]) -> bool:
    """Decide si una cuenta puede entrar. Es el límite de seguridad de la app.

    Una lista vacía significa "cualquiera con cuenta de Google", que es el default
    cuando no se configuró `acceso.emails`. La comparación es en minúsculas y sin
    espacios, porque Google devuelve el mail tal como lo escribió el usuario.
    """
    if not autorizados:
        return True
    if not email:
        return False
    return email.strip().lower() in {a.strip().lower() for a in autorizados}


def usuario_actual() -> dict | None:
    """Devuelve los datos del usuario logueado, o `None` si no hay login configurado."""
    if not login_configurado():
        return None
    if not getattr(st.user, "is_logged_in", False):
        return None
    return {
        "email": (st.user.get("email") or "").lower(),
        "nombre": st.user.get("name") or st.user.get("email") or "",
        "foto": st.user.get("picture"),
    }


def exigir_acceso() -> dict | None:
    """Corta la ejecución de la app si el visitante no está autorizado.

    Devuelve el usuario logueado, o `None` cuando la app corre sin login (modo local).
    """
    if not login_configurado():
        return None

    if not getattr(st.user, "is_logged_in", False):
        _pantalla_de_login()
        st.stop()

    usuario = usuario_actual()
    if not esta_autorizado(usuario["email"], emails_autorizados()):
        _pantalla_de_rechazo(usuario)
        st.stop()

    return usuario


def _pantalla_de_login() -> None:
    st.title("🧾 Descuento de cheques")
    st.write("Entrá con tu cuenta de Google para ver tu cartera de cheques.")
    st.button("Entrar con Google", type="primary", on_click=st.login)
    st.caption("Sólo pueden entrar las cuentas autorizadas.")


def _pantalla_de_rechazo(usuario: dict) -> None:
    st.title("🧾 Descuento de cheques")
    st.error(
        f"La cuenta **{usuario['email']}** no está autorizada para ver esta cartera."
    )
    st.write(
        "Si es tu cuenta y deberías tener acceso, agregala a la lista `acceso.emails` "
        "en los secrets de la app."
    )
    st.button("Salir", on_click=st.logout)


def barra_de_sesion(usuario: dict | None) -> None:
    """Muestra quién está logueado y el botón de salir, arriba de todo."""
    if not usuario:
        return
    with st.sidebar:
        if usuario.get("foto"):
            st.image(usuario["foto"], width=64)
        st.write(f"**{usuario['nombre']}**")
        st.caption(usuario["email"])
        st.button("Cerrar sesión", on_click=st.logout, width="stretch")

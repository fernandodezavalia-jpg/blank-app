import pytest

from cheques import auth


class SecretsFalsos(dict):
    """Se parece lo suficiente a `st.secrets` para lo que usa el módulo."""


@pytest.fixture()
def secrets(monkeypatch):
    def poner(valores):
        monkeypatch.setattr(auth.st, "secrets", SecretsFalsos(valores))

    return poner


# --- La allowlist: el límite de seguridad ------------------------------------


@pytest.mark.parametrize(
    "email, autorizados, esperado",
    [
        ("fernando@gmail.com", ["fernando@gmail.com"], True),
        ("Fernando@Gmail.com", ["fernando@gmail.com"], True),
        ("  fernando@gmail.com  ", ["fernando@gmail.com"], True),
        ("fernando@gmail.com", ["FERNANDO@GMAIL.COM"], True),
        ("fernando@gmail.com", ["contador@estudio.com", "fernando@gmail.com"], True),
        ("intruso@gmail.com", ["fernando@gmail.com"], False),
        ("", ["fernando@gmail.com"], False),
        (None, ["fernando@gmail.com"], False),
        # Sin lista configurada, cualquier cuenta de Google entra.
        ("cualquiera@gmail.com", [], True),
    ],
)
def test_esta_autorizado(email, autorizados, esperado):
    assert auth.esta_autorizado(email, autorizados) is esperado


def test_un_prefijo_del_mail_autorizado_no_alcanza():
    assert auth.esta_autorizado("fernando@gmail.com.ar", ["fernando@gmail.com"]) is False
    assert auth.esta_autorizado("otrofernando@gmail.com", ["fernando@gmail.com"]) is False


# --- Lectura de la configuración ---------------------------------------------


def test_sin_secrets_no_hay_login(secrets):
    secrets({})
    assert auth.login_configurado() is False
    assert auth.exigir_acceso() is None


def test_con_seccion_auth_hay_login(secrets):
    secrets({"auth": {"redirect_uri": "http://localhost:8501/oauth2callback"}})
    assert auth.login_configurado() is True


def test_emails_como_lista(secrets):
    secrets({"acceso": {"emails": ["Uno@Gmail.com", " dos@gmail.com "]}})
    assert auth.emails_autorizados() == ["uno@gmail.com", "dos@gmail.com"]


def test_emails_como_texto_separado_por_comas(secrets):
    secrets({"acceso": {"emails": "uno@gmail.com, dos@gmail.com"}})
    assert auth.emails_autorizados() == ["uno@gmail.com", "dos@gmail.com"]


def test_emails_sin_configurar(secrets):
    secrets({})
    assert auth.emails_autorizados() == []


def test_secrets_inexistentes_no_rompen(monkeypatch):
    """Correr sin secrets.toml es el caso normal en local: no debe explotar."""

    class SecretsRotos:
        def __contains__(self, clave):
            raise FileNotFoundError("no hay secrets.toml")

    monkeypatch.setattr(auth.st, "secrets", SecretsRotos())
    assert auth.login_configurado() is False
    assert auth.emails_autorizados() == []

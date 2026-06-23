import os

from dotenv import load_dotenv


load_dotenv()


def _emails_configurados(nome_variavel):
    valor = os.environ.get(nome_variavel, "")
    return {
        email.strip().lower()
        for email in valor.split(",")
        if email.strip()
    }


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "chave-insegura-apenas-desenvolvimento")
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
    GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI")
    PREFERRED_URL_SCHEME = os.environ.get("PREFERRED_URL_SCHEME", "https")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").strip().lower() == "true"

    ADMIN_EMAILS = _emails_configurados("ADMIN_EMAILS")
    ORGANIZADOR_EMAILS = _emails_configurados("ORGANIZADOR_EMAILS")
    ARBITRO_EMAILS = _emails_configurados("ARBITRO_EMAILS")

    # Notificações por e-mail (SMTP). Se não configurado, o envio vira no-op.
    SMTP_HOST = os.environ.get("SMTP_HOST")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")
    SMTP_FROM = os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").strip().lower() != "false"

    # Assinatura Pro via Stripe Checkout. Se não configurado, vira no-op.
    STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY")
    STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY")
    STRIPE_PRICE_ID_PRO = os.environ.get("STRIPE_PRICE_ID_PRO")

"""Envio de notificações por e-mail (SMTP).

Tudo é tolerante a falha: se o SMTP não estiver configurado ou o envio
falhar, a função apenas registra um log e segue — nunca derruba o fluxo
principal do torneio.
"""
import smtplib
from email.message import EmailMessage

from flask import current_app

from app.utils.database import conectar


def smtp_configurado():
    cfg = current_app.config
    return bool(cfg.get("SMTP_HOST") and cfg.get("SMTP_FROM"))


def enviar_email(destinatario, assunto, corpo):
    if not destinatario:
        return False

    if not smtp_configurado():
        current_app.logger.info(
            "SMTP não configurado; e-mail para %s ignorado (%s)", destinatario, assunto
        )
        return False

    cfg = current_app.config
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = cfg["SMTP_FROM"]
    msg["To"] = destinatario
    msg.set_content(corpo)

    try:
        with smtplib.SMTP(cfg["SMTP_HOST"], cfg.get("SMTP_PORT", 587), timeout=10) as servidor:
            if cfg.get("SMTP_USE_TLS", True):
                servidor.starttls()
            if cfg.get("SMTP_USER"):
                servidor.login(cfg["SMTP_USER"], cfg.get("SMTP_PASSWORD") or "")
            servidor.send_message(msg)
        return True
    except Exception as e:
        current_app.logger.error("Falha ao enviar e-mail para %s: %s", destinatario, e)
        return False


def _jogadores_com_email(torneio_id):
    conn = conectar()
    linhas = conn.execute(
        """
        SELECT nome, email FROM jogadores
        WHERE torneio_id = ? AND status != 'bye'
              AND email IS NOT NULL AND TRIM(email) != ''
        """,
        (torneio_id,),
    ).fetchall()
    conn.close()
    return linhas


def notificar_jogadores_inscricao(torneio_id, nome_torneio):
    """Avisa cada participante (com e-mail) que foi inscrito no torneio."""
    enviados = 0
    for linha in _jogadores_com_email(torneio_id):
        assunto = f"Você está inscrito no torneio {nome_torneio}"
        corpo = (
            f"Olá, {linha['nome']}!\n\n"
            f'Você foi inscrito no torneio "{nome_torneio}" na Olympus Arena.\n'
            "Acompanhe as partidas e a classificação em tempo real pela plataforma.\n\n"
            "— Olympus Arena"
        )
        if enviar_email(linha["email"], assunto, corpo):
            enviados += 1
    return enviados


def notificar_campeao(torneio_id, nome_torneio, nome_campeao):
    """Avisa os participantes (com e-mail) sobre o encerramento e o campeão."""
    enviados = 0
    assunto = f"Resultado final — {nome_torneio}"
    for linha in _jogadores_com_email(torneio_id):
        corpo = (
            f"Olá, {linha['nome']}!\n\n"
            f'O torneio "{nome_torneio}" foi encerrado.\n'
            f"🏆 Campeão: {nome_campeao}\n\n"
            "Obrigado por participar!\n\n"
            "— Olympus Arena"
        )
        if enviar_email(linha["email"], assunto, corpo):
            enviados += 1
    return enviados

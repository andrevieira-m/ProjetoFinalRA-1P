from flask import current_app

from app.utils.database import conectar


LIMITE_JOGADORES_FREE = 8
LIMITE_JOGADORES_PRO = 50
PRECO_PRO_CENTAVOS = 4900  # R$ 49,00/mês


def stripe_configurado():
    return bool(current_app.config.get("STRIPE_SECRET_KEY"))


def obter_plano(usuario_id):
    if usuario_id is None:
        return "free"

    conn = conectar()
    try:
        linha = conn.execute(
            "SELECT plano FROM assinaturas WHERE usuario_id = ? AND status = 'ativo'",
            (usuario_id,),
        ).fetchone()
    except Exception:
        linha = None
    finally:
        conn.close()
    return linha["plano"] if linha else "free"


def eh_pro(usuario_id):
    return obter_plano(usuario_id) == "pro"


def limite_jogadores(usuario_id):
    return LIMITE_JOGADORES_PRO if eh_pro(usuario_id) else LIMITE_JOGADORES_FREE


def dentro_do_limite(usuario_id, quantidade):
    """True se a quantidade de jogadores cabe no plano do usuário."""
    return quantidade <= limite_jogadores(usuario_id)


def torneio_eh_pro(torneio_id):
    conn = conectar()
    linha = conn.execute(
        "SELECT criador_id FROM torneios WHERE id = ?", (torneio_id,)
    ).fetchone()
    conn.close()
    if not linha or linha["criador_id"] is None:
        return False
    return eh_pro(linha["criador_id"])


def ativar_assinatura_pro(usuario_id, stripe_customer_id=None, stripe_subscription_id=None, stripe_session_id=None):
    conn = conectar()
    existente = conn.execute(
        "SELECT id FROM assinaturas WHERE usuario_id = ?", (usuario_id,)
    ).fetchone()

    if existente:
        conn.execute(
            """
            UPDATE assinaturas
            SET plano = 'pro', status = 'ativo',
                stripe_customer_id = ?, stripe_subscription_id = ?, stripe_session_id = ?,
                data_atualizacao = CURRENT_TIMESTAMP
            WHERE usuario_id = ?
            """,
            (stripe_customer_id, stripe_subscription_id, stripe_session_id, usuario_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO assinaturas
                (usuario_id, plano, status, stripe_customer_id, stripe_subscription_id, stripe_session_id)
            VALUES (?, 'pro', 'ativo', ?, ?, ?)
            """,
            (usuario_id, stripe_customer_id, stripe_subscription_id, stripe_session_id),
        )

    conn.commit()
    conn.close()


def cancelar_assinatura(usuario_id):
    conn = conectar()
    conn.execute(
        """
        UPDATE assinaturas
        SET plano = 'free', status = 'cancelado', data_atualizacao = CURRENT_TIMESTAMP
        WHERE usuario_id = ?
        """,
        (usuario_id,),
    )
    conn.commit()
    conn.close()


def buscar_usuario_id_por_stripe_customer(stripe_customer_id):
    conn = conectar()
    linha = conn.execute(
        "SELECT usuario_id FROM assinaturas WHERE stripe_customer_id = ?",
        (stripe_customer_id,),
    ).fetchone()
    conn.close()
    return linha["usuario_id"] if linha else None

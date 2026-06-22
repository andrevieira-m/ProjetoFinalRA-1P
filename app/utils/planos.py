import stripe
from flask import current_app

from app.utils.database import conectar


LIMITE_JOGADORES_FREE = 8
LIMITE_JOGADORES_PRO = 50
PRECO_PRO_CENTAVOS = 4900  # R$ 49,00/mês


def stripe_configurado():
    return bool(
        current_app.config.get("STRIPE_SECRET_KEY")
        and current_app.config.get("STRIPE_PRICE_ID_PRO")
    )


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


def obter_assinatura(usuario_id):
    """Retorna o registro completo de assinatura do usuário, se existir."""
    conn = conectar()
    linha = conn.execute(
        """
        SELECT plano, status, stripe_customer_id, stripe_subscription_id,
               data_criacao, data_atualizacao
        FROM assinaturas WHERE usuario_id = ?
        """,
        (usuario_id,),
    ).fetchone()
    conn.close()
    return dict(linha) if linha else None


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


def criar_sessao_checkout(usuario_id, email, success_url, cancel_url):
    """Cria uma sessão do Stripe Checkout para assinar o plano Pro."""
    stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
    return stripe.checkout.Session.create(
        mode="subscription",
        payment_method_types=["card"],
        line_items=[{"price": current_app.config["STRIPE_PRICE_ID_PRO"], "quantity": 1}],
        customer_email=email,
        client_reference_id=str(usuario_id),
        success_url=success_url,
        cancel_url=cancel_url,
    )


def confirmar_checkout(session_id, usuario_id):
    """Confirma uma sessão de checkout concluída e ativa o plano Pro."""
    stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
    sessao = stripe.checkout.Session.retrieve(session_id)

    if sessao.client_reference_id != str(usuario_id) or sessao.payment_status != "paid":
        return False

    ativar_assinatura_pro(
        usuario_id,
        stripe_customer_id=sessao.customer,
        stripe_subscription_id=sessao.subscription,
        stripe_session_id=sessao.id,
    )
    return True


def cancelar_assinatura_stripe(usuario_id):
    """Cancela a assinatura no Stripe (se houver) e sempre reflete localmente."""
    assinatura = obter_assinatura(usuario_id)
    if assinatura and assinatura["stripe_subscription_id"] and stripe_configurado():
        try:
            stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
            stripe.Subscription.delete(assinatura["stripe_subscription_id"])
        except Exception as e:
            current_app.logger.error("Falha ao cancelar assinatura no Stripe: %s", e)

    cancelar_assinatura(usuario_id)
